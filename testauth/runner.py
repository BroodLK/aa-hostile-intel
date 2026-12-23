"""
Test runner that answers external API calls locally
"""

# Standard Library
from unittest.mock import patch

# Third Party
import requests

# Django
from django.test.runner import DiscoverRunner

# Alliance Auth
from esi.exceptions import HTTPClientError


def _esi_not_found(self, *args, **kwargs):
    raise HTTPClientError(status_code=404, headers={}, data=None)


def _http_not_found(self, request, **kwargs):
    response = requests.Response()
    response.status_code = 404
    response.url = request.url
    response.request = request
    response._content = b"{}"
    return response


class OfflineAPITestRunner(DiscoverRunner):
    """
    Answers every unmocked ESI operation and ``requests`` call with a 404.

    Otherwise each run sends made-up IDs to live services, and the resulting errors count
    against the shared ESI error limit. Loading the ESI spec still needs network access.
    """

    def run_tests(self, *args, **kwargs):
        with (
            patch("esi.openapi_clients.EsiOperation._make_request", _esi_not_found),
            patch("requests.Session.send", _http_not_found),
        ):
            return super().run_tests(*args, **kwargs)
