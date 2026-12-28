"""Unit tests must not consult live HTTP services or inherited model credentials."""

import pytest
import requests


@pytest.fixture(autouse=True)
def _isolate_external_http(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail on an unmocked HTTP call rather than hiding a network dependency."""
    monkeypatch.delenv("TOKEN_PLACE_API_KEY", raising=False)
    monkeypatch.delenv("AXEL_TOKEN_PLACE_URL", raising=False)

    def unexpected_request(*args: object, **kwargs: object) -> None:
        raise AssertionError("Unit tests must mock HTTP requests")

    monkeypatch.setattr(requests.sessions.Session, "request", unexpected_request)
