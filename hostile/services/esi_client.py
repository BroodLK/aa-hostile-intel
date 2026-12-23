"""
ESI Client Provider and error handling wrapper modeled after Corptools
"""

# Standard Library
import hashlib
import json
import re
from collections.abc import Callable
from typing import Any

# Django
from django.core.cache import cache

# Alliance Auth
from allianceauth.services.hooks import get_extension_logger
from esi.exceptions import (
    ESIBucketLimitException,
    ESIErrorLimitException,
    HTTPClientError,
    HTTPNotModified,
    HTTPServerError,
)
from esi.openapi_clients import ESIClientProvider
from esi.rate_limiting import ESIRateLimitBucket, ESIRateLimits

# AA Hostile Intel
from hostile import (
    __appname__,
    __esi_compatibility_date__,
    __url__,
    __version__,
)
from hostile.services.circuit_breaker import esi_circuit_breaker

logger = get_extension_logger(__name__)

# Raised by every client method when ESI asks us to back off. Celery tasks let these
# reach ``esi.decorators.rate_limit_retry_task``; views degrade to cached/empty data.
ESI_LIMIT_EXCEPTIONS = (ESIErrorLimitException, ESIBucketLimitException)

# Length of ESI's error limit window, for responses that do not say when it resets.
ESI_ERROR_LIMIT_WINDOW = 60

# Request body limits from the ESI spec
MAX_UNIVERSE_NAMES_IDS = 1000
MAX_UNIVERSE_IDS_NAMES = 500
MAX_UNIVERSE_IDS_NAME_LENGTH = 100
MAX_AFFILIATION_IDS = 1000


def _normalize_esi_data(data: Any) -> Any:
    """Recursively converts Pydantic models, Bravado objects, dataclasses, and iterables to standard Python dicts/lists/primitives."""
    if data is None:
        return None
    if isinstance(data, (int, float, str, bool, bytes)):
        return data
    if isinstance(data, dict):
        return {k: _normalize_esi_data(v) for k, v in data.items()}
    if isinstance(data, (list, tuple, set)):
        return [_normalize_esi_data(item) for item in data]
    # Pydantic v2
    if hasattr(data, "model_dump") and callable(getattr(data, "model_dump", None)):
        try:
            return _normalize_esi_data(data.model_dump())
        except Exception:
            pass
    # Pydantic v1
    if hasattr(data, "dict") and callable(getattr(data, "dict", None)):
        try:
            return _normalize_esi_data(data.dict())
        except Exception:
            pass
    # Object with __dict__
    if hasattr(data, "__dict__"):
        try:
            return _normalize_esi_data(vars(data))
        except Exception:
            pass
    return data


def _get_esi_op_identifier(op_func: Any) -> str:
    """Extracts a stable deterministic string identifier for an ESI operation function or object."""
    if op_func is None:
        return "none"
    op_obj = getattr(op_func, "operation", None)
    if op_obj:
        op_id = getattr(op_obj, "operationId", None) or getattr(
            op_obj, "operation_id", None
        )
        if op_id:
            return str(op_id)
        path = getattr(op_obj, "path", None)
        if path:
            return str(path)
    op_id = getattr(op_func, "operation_id", None) or getattr(
        op_func, "operationId", None
    )
    if op_id:
        return str(op_id)
    url = getattr(op_func, "url", None)
    if url:
        return str(url)
    if hasattr(op_func, "__qualname__") and op_func.__qualname__:
        return op_func.__qualname__
    if hasattr(op_func, "__name__") and op_func.__name__:
        return op_func.__name__
    if hasattr(op_func, "__self__") and hasattr(op_func, "__func__"):
        self_cls = op_func.__self__.__class__.__name__
        func_name = getattr(op_func.__func__, "__name__", str(op_func.__func__))
        return f"{self_cls}.{func_name}"
    raw_str = str(op_func)
    cleaned = re.sub(r"\s+at\s+0x[0-9a-fA-F]+", "", raw_str)
    return cleaned


def _get_esi_cache_key(op_func: Callable, args: tuple, kwargs: dict) -> str:
    """Generates a unique deterministic cache key for an ESI operation and arguments"""
    func_name = _get_esi_op_identifier(op_func)
    try:
        clean_kwargs = {
            str(k): str(v) for k, v in sorted(kwargs.items(), key=lambda x: str(x[0]))
        }
        clean_args = [str(a) for a in args]
        serialized = json.dumps(
            {"f": func_name, "a": clean_args, "k": clean_kwargs}, sort_keys=True
        )
    except Exception:
        serialized = f"{func_name}:{args}:{kwargs}"
    h = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:24]
    return f"hostile_esi_res_{h}"


def _chunks(items: list, size: int):
    """Yields consecutive slices of at most ``size`` items"""
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _first(result: Any) -> Any:
    """Unwraps the single object that ``results()`` returns inside a list"""
    if isinstance(result, list):
        return result[0] if result else None
    return result


def _flat(result: list) -> list:
    """Unwraps a list payload that arrives nested inside another list"""
    if result and isinstance(result[0], list):
        return result[0]
    return result


class HostileESIClientProvider(ESIClientProvider):
    """ESI Client Provider for Hostile Intel with error resilience and 304 cache activation"""

    def __init__(self, **kwargs):
        kwargs.setdefault("compatibility_date", __esi_compatibility_date__)
        kwargs.setdefault("ua_appname", __appname__)
        kwargs.setdefault("ua_version", __version__)
        kwargs.setdefault("ua_url", __url__)
        kwargs.setdefault(
            "operations",
            [
                "PostRoute",
                "GetSovereigntySystems",
                "GetSovereigntyCampaigns",
                "PostUniverseNames",
                "PostUniverseIds",
                "PostCharactersAffiliation",
                "GetAlliancesAllianceId",
                "GetAlliancesAllianceIdCorporations",
                "GetCorporationsCorporationId",
            ],
        )
        super().__init__(**kwargs)

    @staticmethod
    def _cached_payload(cache_key: str) -> Any | None:
        try:
            return cache.get(cache_key)
        except Exception:
            return None

    @staticmethod
    def _store_payload(cache_key: str, result: Any) -> Any | None:
        normalized = _normalize_esi_data(result)
        if normalized is not None:
            try:
                cache.set(cache_key, normalized, timeout=86400)
            except Exception as exc:
                logger.debug(
                    "Failed to store ESI payload in cache (%s): %s", cache_key, exc
                )
        esi_circuit_breaker.record_success()
        return normalized

    @staticmethod
    def _raise_error_limit(exc: Exception) -> None:
        """Re-raises an error limit with a usable reset time, holding back later calls until then"""
        reset = getattr(exc, "reset", None)
        if not reset:
            # django-esi only learns the reset time from a header ESI does not send
            # with its 420s, so block a full window under the key it checks itself.
            reset = ESI_ERROR_LIMIT_WINDOW
            cache.set("esi_error_limit_reset", reset, timeout=reset)
        raise ESIErrorLimitException(reset=reset) from exc

    @staticmethod
    def _raise_bucket_limit(op_func: Any, exc: HTTPClientError) -> None:
        """Converts a 429 into django-esi's bucket exception, honoring Retry-After"""
        bucket = getattr(op_func, "bucket", None)
        if not isinstance(bucket, ESIRateLimitBucket):
            bucket = None
        headers = {str(k).lower(): v for k, v in dict(exc.headers or {}).items()}
        try:
            reset = max(1, int(headers.get("retry-after")))
        except (TypeError, ValueError):
            reset = bucket.window if bucket else ESI_ERROR_LIMIT_WINDOW
        if bucket:
            # Mark the bucket empty until then so other callers wait as well
            ESIRateLimits.set_bucket(
                ESIRateLimitBucket(bucket.slug, bucket.limit, reset), 0
            )
        raise ESIBucketLimitException(
            bucket or _get_esi_op_identifier(op_func), reset
        ) from exc

    def fetch_safely(self, op_func: Callable, *args, **kwargs) -> Any | None:
        """
        Executes an ESI operation behind the circuit breaker, serving the stored payload on 304.

        Returns None when ESI rejects the request or is unavailable. Rate and error limits
        raise one of ``ESI_LIMIT_EXCEPTIONS``: django-esi tracks those limits and already
        retries transient connection errors, so there is no sleeping or retrying here.
        """
        cache_key = _get_esi_cache_key(op_func, args, kwargs)
        if not esi_circuit_breaker.can_execute():
            logger.warning(
                "ESI circuit breaker is OPEN. Attempting cache fallback for %s",
                cache_key,
            )
            return self._cached_payload(cache_key)

        try:
            try:
                response = op_func(*args, **kwargs)
                if hasattr(response, "results"):
                    response = response.results()
                return self._store_payload(cache_key, response)
            except HTTPNotModified:
                cached = self._cached_payload(cache_key)
                if cached is not None:
                    esi_circuit_breaker.record_success()
                    return cached
                logger.info(
                    "Cache miss on 304 for %s, requesting force refresh from ESI...",
                    cache_key,
                )
                return self._store_payload(
                    cache_key, op_func.results(*args, force_refresh=True, **kwargs)
                )
        except ESIErrorLimitException as exc:
            logger.warning("ESI error limit hit: %s", exc)
            self._raise_error_limit(exc)
        except ESIBucketLimitException as exc:
            logger.warning("ESI rate limit hit: %s", exc)
            raise
        except HTTPClientError as exc:
            if exc.status_code == 420:
                self._raise_error_limit(exc)
            if exc.status_code == 429:
                logger.warning("ESI rate limit hit: %s", exc)
                self._raise_bucket_limit(op_func, exc)
            logger.warning("ESI 4xx Client Error: %s", exc)
            return None
        except HTTPServerError as exc:
            esi_circuit_breaker.record_failure(exc)
            logger.warning("ESI server error: %s", exc)
            return None
        except Exception as exc:
            esi_circuit_breaker.record_failure(exc)
            raise

    def _fetch(self, tag: str, operation: str, **kwargs) -> Any | None:
        """Runs an operation, returning None on any failure except rate and error limits"""
        try:
            return self.fetch_safely(
                getattr(getattr(self.client, tag), operation), **kwargs
            )
        except ESI_LIMIT_EXCEPTIONS:
            raise
        except Exception as exc:
            logger.error("ESI operation %s failed: %s", operation, exc)
            return None

    def get_sovereignty_systems(self) -> list[dict[str, Any]]:
        """Fetches public sovereignty systems data (Equinox ESI)"""
        raw = self._fetch("Sovereignty", "GetSovereigntySystems")
        if isinstance(raw, list) and raw and isinstance(raw[0], dict):
            if "solar_systems" not in raw[0]:
                return raw
            raw = raw[0]
        if isinstance(raw, dict):
            return raw.get("solar_systems") or []
        return []

    def get_sovereignty_map(self) -> list[dict[str, Any]]:
        """Lists the owner of every claimed system, derived from the sovereignty systems data"""
        map_data = []
        for s in self.get_sovereignty_systems():
            if not isinstance(s, dict):
                continue
            claim = s.get("claim") or {}
            alliance_data = claim.get("alliance") or {}
            faction_data = claim.get("faction") or {}
            alliance_id = alliance_data.get("alliance_id")
            corporation_id = alliance_data.get("corporation_id")
            faction_id = faction_data.get("faction_id")
            if alliance_id or corporation_id or faction_id:
                map_data.append(
                    {
                        "solar_system_id": s.get("solar_system_id"),
                        "alliance_id": alliance_id,
                        "corporation_id": corporation_id,
                        "faction_id": faction_id,
                        "is_capital_system": alliance_data.get(
                            "is_capital_system", False
                        ),
                    }
                )
        return map_data

    def get_sovereignty_structures(self) -> list[dict[str, Any]]:
        """Lists sovereignty hubs and their vulnerability windows, derived from the sovereignty systems data"""
        structures_data = []
        for s in self.get_sovereignty_systems():
            if not isinstance(s, dict):
                continue
            alliance_data = (s.get("claim") or {}).get("alliance") or {}
            alliance_id = alliance_data.get("alliance_id")
            hub = alliance_data.get("sovereignty_hub") or {}
            vuln = hub.get("vulnerability_window") or {}
            dev = alliance_data.get("development") or {}
            if alliance_id and (vuln.get("start") or hub.get("id")):
                structures_data.append(
                    {
                        "solar_system_id": s.get("solar_system_id"),
                        "alliance_id": alliance_id,
                        "structure_id": hub.get("id"),
                        "vulnerable_start_time": vuln.get("start"),
                        "vulnerable_end_time": vuln.get("end"),
                        "vulnerability_occupancy_level": dev.get(
                            "activity_defense_multiplier"
                        ),
                        "structure_type_id": 32226,
                    }
                )
        return structures_data

    def get_sovereignty_campaigns(self) -> list[dict[str, Any]]:
        """Fetches active sovereignty contest campaigns"""
        return self._fetch("Sovereignty", "GetSovereigntyCampaigns") or []

    def post_universe_names(self, ids: list[int]) -> list[dict[str, Any]]:
        """Resolves entity IDs (Alliances, Corporations, Characters) to names and categories"""
        results = []
        for chunk in _chunks(sorted(set(ids or []), key=str), MAX_UNIVERSE_NAMES_IDS):
            results.extend(
                self._fetch("Universe", "PostUniverseNames", body=chunk) or []
            )
        return results

    def post_universe_ids(self, names: list[str]) -> dict[str, Any]:
        """Resolves entity names (Alliances, Corporations, Characters) to IDs and categories"""
        # A single name of invalid length makes ESI reject the whole request
        valid_names = sorted(
            {n for n in names or [] if n and len(n) <= MAX_UNIVERSE_IDS_NAME_LENGTH}
        )
        results: dict[str, Any] = {}
        for chunk in _chunks(valid_names, MAX_UNIVERSE_IDS_NAMES):
            found = _first(self._fetch("Universe", "PostUniverseIds", body=chunk))
            if isinstance(found, dict):
                for category, entries in found.items():
                    results.setdefault(category, []).extend(entries or [])
        return results

    def post_characters_affiliation(
        self, character_ids: list[int]
    ) -> list[dict[str, Any]]:
        """Fetches character affiliations (corporation_id, alliance_id)"""
        results = []
        for chunk in _chunks(
            sorted(set(character_ids or []), key=str), MAX_AFFILIATION_IDS
        ):
            results.extend(
                _flat(
                    self._fetch("Character", "PostCharactersAffiliation", body=chunk)
                    or []
                )
            )
        return results

    def get_alliance_corporations(self, alliance_id: int) -> list[int] | None:
        """Fetches public member corporation IDs for an alliance, or None if ESI could not say"""
        if not alliance_id:
            return []
        res = self._fetch(
            "Alliance",
            "GetAlliancesAllianceIdCorporations",
            alliance_id=int(alliance_id),
        )
        return None if res is None else _flat(res)

    def get_corporation_info(self, corporation_id: int) -> dict[str, Any] | None:
        """Fetches public corporation information including member_count, ticker, ceo_id, and name"""
        if not corporation_id:
            return None
        return _first(
            self._fetch(
                "Corporation",
                "GetCorporationsCorporationId",
                corporation_id=int(corporation_id),
            )
        )

    def get_alliance_info(self, alliance_id: int) -> dict[str, Any] | None:
        """Fetches public alliance information"""
        if not alliance_id:
            return None
        return _first(
            self._fetch(
                "Alliance", "GetAlliancesAllianceId", alliance_id=int(alliance_id)
            )
        )

    def get_route(
        self,
        origin_system_id: int,
        destination_system_id: int,
        flag: str = "shortest",
        avoid: list[int] | None = None,
        connections: list[dict[str, int]] | None = None,
    ) -> list[int] | None:
        """
        Fetches the solar system route from origin to destination via ESI PostRoute.
        Flag options: 'shortest' / 'short' (Shorter), 'secure' / 'safest' (Safer), 'insecure' (LessSecure).
        Connections are extra one-way links given as {"from": system_id, "to": system_id}.
        Returns list of solar system IDs representing the route path, or None if unreachable.
        """
        if not origin_system_id or not destination_system_id:
            return None
        orig_id = int(origin_system_id)
        dest_id = int(destination_system_id)
        if orig_id == dest_id:
            return [orig_id]

        flag_lower = str(flag).lower().strip()
        if flag_lower in ("secure", "safest", "safe", "safer"):
            preference = "Safer"
        elif flag_lower in ("insecure", "unsafe", "lesssecure"):
            preference = "LessSecure"
        else:
            preference = "Shorter"

        body: dict[str, Any] = {"preference": preference}
        if avoid:
            body["avoid_systems"] = [int(x) for x in avoid]
        if connections:
            body["connections"] = connections

        raw = _first(
            self._fetch(
                "Routes",
                "PostRoute",
                origin_system_id=orig_id,
                destination_system_id=dest_id,
                body=body,
            )
        )
        if isinstance(raw, dict) and raw.get("route"):
            return [int(x) for x in raw["route"]]
        return None


esi_client = HostileESIClientProvider()
