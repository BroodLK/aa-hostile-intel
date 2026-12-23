"""
Tests for how Hostile Intel uses ESI and the Static Data Export
"""

# Standard Library
from unittest.mock import MagicMock, patch

# Third Party
from celery.exceptions import Retry
from eve_sde.models import (
    Constellation,
    ItemCategory,
    ItemGroup,
    ItemType,
    Region,
    SolarSystem,
    Stargate,
)

# Django
from django.core.cache import cache
from django.test import TestCase

# Alliance Auth
from esi.exceptions import (
    ESIBucketLimitException,
    ESIErrorLimitException,
    HTTPClientError,
    HTTPServerError,
)
from esi.rate_limiting import ESIRateLimitBucket

# AA Hostile Intel
from hostile import __esi_compatibility_date__
from hostile.forms import StructureTypeChoiceField
from hostile.models import HostileAlliance, HostileCorporation
from hostile.sde import find_item_type
from hostile.services.circuit_breaker import esi_circuit_breaker
from hostile.services.esi_client import HostileESIClientProvider
from hostile.services.map_routing import MapRoutingService
from hostile.services.sov_engine import SovAnalysisEngine
from hostile.services.timer_sync import TimerSyncService
from hostile.tasks import sync_alliance_zkill_stats, update_sovereignty_campaigns


def _operation(side_effect, bucket=None):
    operation = MagicMock(side_effect=side_effect)
    operation.operation.operationId = "TestOperation"
    operation.bucket = bucket
    return operation


class ESIClientTests(TestCase):
    def setUp(self):
        cache.clear()
        esi_circuit_breaker.reset()
        self.addCleanup(cache.clear)
        self.provider = HostileESIClientProvider()

    def test_compatibility_date_is_pinned_by_the_app(self):
        self.assertEqual(self.provider._compatibility_date, __esi_compatibility_date__)

    def test_error_limit_is_raised_once_and_blocks_later_calls(self):
        operation = _operation(ESIErrorLimitException(reset=None))
        with self.assertRaises(ESIErrorLimitException) as caught:
            self.provider.fetch_safely(operation)
        self.assertEqual(caught.exception.reset, 60)
        self.assertEqual(operation.call_count, 1)
        self.assertEqual(cache.get("esi_error_limit_reset"), 60)

    def test_error_limit_keeps_known_reset(self):
        operation = _operation(ESIErrorLimitException(reset=17))
        with self.assertRaises(ESIErrorLimitException) as caught:
            self.provider.fetch_safely(operation)
        self.assertEqual(caught.exception.reset, 17)

    def test_429_honors_retry_after(self):
        bucket = ESIRateLimitBucket("routes", 3600, 900)
        operation = _operation(
            HTTPClientError(status_code=429, headers={"Retry-After": "42"}, data=None),
            bucket=bucket,
        )
        with self.assertRaises(ESIBucketLimitException) as caught:
            self.provider.fetch_safely(operation)
        self.assertEqual(caught.exception.reset, 42)
        self.assertEqual(operation.call_count, 1)
        self.assertEqual(cache.get("esi:bucket:routes"), 0)

    def test_server_error_is_not_retried(self):
        operation = _operation(HTTPServerError(status_code=503, headers={}, data=None))
        self.assertIsNone(self.provider.fetch_safely(operation))
        self.assertEqual(operation.call_count, 1)

    def test_bulk_requests_are_split_to_the_spec_limits(self):
        with patch.object(self.provider, "_fetch", return_value=[]) as fetch:
            self.provider.post_universe_names(list(range(1, 2502)))
            self.provider.post_characters_affiliation(list(range(1, 1002)))
        sizes = [len(call.kwargs["body"]) for call in fetch.call_args_list]
        self.assertEqual(sizes, [1000, 1000, 501, 1000, 1])

    def test_universe_ids_merges_batches_and_skips_invalid_names(self):
        names = [f"Pilot {i:04d}" for i in range(501)] + ["", "x" * 101]

        def fetch(tag, operation, body):
            return [
                {"characters": [{"id": len(body), "name": body[0]}], "agents": None}
            ]

        with patch.object(self.provider, "_fetch", side_effect=fetch):
            result = self.provider.post_universe_ids(names)
        self.assertEqual([c["id"] for c in result["characters"]], [500, 1])


class ESILimitTaskTests(TestCase):
    def setUp(self):
        self.alliance = HostileAlliance.objects.create(
            alliance_id=99000001, alliance_name="Limited", ticker="LIM"
        )
        self.corporation = HostileCorporation.objects.create(
            corporation_id=98000001,
            corporation_name="Known Corp",
            ticker="KNOWN",
            alliance=self.alliance,
            member_count=120,
        )

    def test_campaign_task_retries_after_reset(self):
        with (
            patch(
                "hostile.tasks.esi_client.get_sovereignty_campaigns",
                side_effect=ESIErrorLimitException(reset=33),
            ),
            patch.object(
                update_sovereignty_campaigns, "retry", side_effect=Retry()
            ) as retry,
        ):
            with self.assertRaises(Retry):
                update_sovereignty_campaigns()
        retry.assert_called_once_with(countdown=33)

    def test_alliance_sync_defers_only_the_esi_part(self):
        with (
            patch("hostile.tasks.zkill_client") as zkill,
            patch(
                "hostile.tasks.SovAnalysisEngine.sync_alliance_members_and_corps",
                side_effect=ESIErrorLimitException(reset=10),
            ),
            patch("hostile.tasks.sync_alliance_membership.apply_async") as deferred,
        ):
            sync_alliance_zkill_stats(self.alliance.alliance_id)
        deferred.assert_called_once_with(args=[self.alliance.alliance_id], countdown=11)
        zkill.update_alliance_stats.assert_called_once()
        zkill.update_corporation_stats.assert_called_once()

    def test_failed_member_list_keeps_corporations(self):
        with patch("hostile.services.sov_engine.esi_client._fetch", return_value=None):
            result = SovAnalysisEngine.sync_alliance_members_and_corps(self.alliance)
        self.assertFalse(result["success"])
        self.corporation.refresh_from_db()
        self.assertEqual(self.corporation.alliance, self.alliance)

    def test_failed_corporation_lookup_keeps_known_details(self):
        with patch("hostile.services.sov_engine.esi_client") as client:
            client.get_alliance_corporations.return_value = [98000001]
            client.get_corporation_info.return_value = None
            client.get_alliance_info.return_value = None
            result = SovAnalysisEngine.sync_alliance_members_and_corps(self.alliance)
        self.assertEqual(result["member_count"], 120)
        self.corporation.refresh_from_db()
        self.assertEqual(self.corporation.corporation_name, "Known Corp")
        self.assertEqual(self.corporation.member_count, 120)

    def test_sovereignty_view_data_survives_a_rate_limit(self):
        with patch(
            "hostile.services.sov_engine.esi_client.get_sovereignty_systems",
            side_effect=ESIErrorLimitException(reset=10),
        ):
            intel = SovAnalysisEngine.get_alliance_sovereignty_intel(self.alliance)
        self.assertEqual(intel["total_systems_count"], 0)


class StaticDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.region = Region.objects.create(id=10000001, name="Region")
        cls.constellation = Constellation.objects.create(
            id=20000001, name="Constellation", region=cls.region
        )
        cls.systems = [
            SolarSystem.objects.create(
                id=30000001 + i,
                name=f"System {i}",
                constellation=cls.constellation,
                security_status=-0.5,
                x=i * 9.46e15,
                y=0,
                z=0,
            )
            for i in range(4)
        ]
        cls.category = ItemCategory.objects.create(
            id=65, name="Structure", published=True
        )
        cls.group = ItemGroup.objects.create(
            id=365, name="Control Tower", category=cls.category, published=True
        )

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def _connect(self, source, destination, gate_id):
        Stargate.objects.create(
            id=gate_id,
            name=f"Gate {gate_id}",
            solar_system=source,
            destination=destination,
        )
        Stargate.objects.create(
            id=gate_id + 1,
            name=f"Gate {gate_id + 1}",
            solar_system=destination,
            destination=source,
        )

    def test_shortest_jumps_come_from_the_sde(self):
        a, b, c, isolated = self.systems
        self._connect(a, b, 50000001)
        self._connect(b, c, 50000011)
        with patch("hostile.services.map_routing.esi_client.get_route") as get_route:
            batch = MapRoutingService.get_batch_routes_summary(
                a.id, [a.id, b.id, c.id, isolated.id]
            )
        self.assertEqual([batch[s.id]["jumps"] for s in self.systems], [0, 1, 2, None])
        get_route.assert_not_called()

    def test_secure_route_still_uses_esi(self):
        a, b, c, _ = self.systems
        self._connect(a, b, 50000001)
        with patch(
            "hostile.services.map_routing.esi_client.get_route",
            return_value=[a.id, c.id, b.id],
        ):
            jumps = MapRoutingService.calculate_stargate_jumps(a, b, flag="secure")
        self.assertEqual(jumps, 2)

    def test_light_year_uses_the_game_constant(self):
        self.assertEqual(MapRoutingService.METERS_PER_LY, 9.46e15)
        self.assertEqual(
            MapRoutingService.calculate_ly_distance(self.systems[0], self.systems[3]),
            3.0,
        )

    def test_published_type_wins_a_shared_name(self):
        ItemType.objects.create(id=3591, name="Angel Control Tower", published=False)
        published = ItemType.objects.create(
            id=27539, name="Angel Control Tower", group=self.group, published=True
        )
        self.assertEqual(find_item_type("angel control tower"), published)
        self.assertEqual(find_item_type("Angel Control", partial=True), published)

    def test_structure_choices_hide_unpublished_types_except_customs_office(self):
        ItemType.objects.create(
            id=16286, name="QA Control Tower", group=self.group, published=False
        )
        customs_office = ItemType.objects.create(
            id=2233, name="Customs Office", published=False
        )
        self.assertEqual(list(StructureTypeChoiceField().queryset), [customs_office])

    def test_eveuniverse_rows_are_created_from_the_sde(self):
        item_type = ItemType.objects.create(
            id=16213, name="Caldari Control Tower", group=self.group, published=True
        )
        with (
            patch("eveuniverse.models.EveType.objects.get_or_create_esi") as type_esi,
            patch(
                "eveuniverse.models.EveSolarSystem.objects.get_or_create_esi"
            ) as system_esi,
        ):
            eve_type = TimerSyncService.get_or_create_eveuniverse_type(item_type)
            eve_system = TimerSyncService.get_or_create_eveuniverse_solar_system(
                self.systems[1]
            )
        type_esi.assert_not_called()
        system_esi.assert_not_called()
        self.assertEqual(eve_type.eve_group.eve_category_id, 65)
        self.assertEqual(eve_system.eve_constellation.eve_region_id, 10000001)
        self.assertEqual(eve_system.position_x, 9.46e15)
