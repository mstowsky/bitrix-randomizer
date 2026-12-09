"""Tests for shared API authentication dependencies."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import get_current_portal
from app.database.database import get_db
from app.database.models import Portal
from app.integrations.bitrix24.oauth import (
    Bitrix24InstallationValidationError,
    Bitrix24OAuthError,
)

CURRENT_PORTAL_DEPENDENCY = Depends(get_current_portal)


@pytest.fixture
def api_client(monkeypatch):
    """Create an isolated test application with mocked dependencies."""
    test_app = FastAPI()

    @test_app.get("/protected")
    async def protected_endpoint(
        portal: Portal = CURRENT_PORTAL_DEPENDENCY,
    ):
        return {"portal_id": str(portal.id)}

    test_app.dependency_overrides[get_db] = lambda: None

    with TestClient(test_app) as client:
        yield client

    test_app.dependency_overrides.clear()


@pytest.fixture
def auth_setup(monkeypatch):
    """Configure mocked OAuth validation and portal lookup."""
    portal = SimpleNamespace(
        id=uuid4(),
        member_id="member-123",
        is_active=True,
        installation_ready=True,
    )

    oauth_validate = AsyncMock()
    portal_service = Mock()
    portal_service.get_by_member_id.return_value = portal

    monkeypatch.setattr(
        "app.api.dependencies.Bitrix24OAuthClient",
        lambda: SimpleNamespace(validate_installation=oauth_validate),
    )
    monkeypatch.setattr(
        "app.api.dependencies.PortalService",
        lambda db: portal_service,
    )

    return portal, oauth_validate, portal_service


def make_headers() -> dict[str, str]:
    """Build valid API authentication headers."""
    return {
        "Authorization": "Bearer valid-access-token",
        "X-Bitrix24-Member-Id": "member-123",
    }


def test_authenticated_request_returns_current_portal(
    api_client,
    auth_setup,
):
    """A valid token and registered portal grant access."""
    portal, oauth_validate, portal_service = auth_setup

    response = api_client.get("/protected", headers=make_headers())

    assert response.status_code == 200
    assert response.json() == {"portal_id": str(portal.id)}

    oauth_validate.assert_awaited_once_with(
        access_token="valid-access-token",
        member_id="member-123",
    )
    portal_service.get_by_member_id.assert_called_once_with("member-123")


def test_missing_bearer_token_returns_401(api_client, auth_setup):
    """A request without a Bearer token is rejected."""
    _, oauth_validate, portal_service = auth_setup

    response = api_client.get(
        "/protected",
        headers={"X-Bitrix24-Member-Id": "member-123"},
    )

    assert response.status_code == 401
    oauth_validate.assert_not_awaited()
    portal_service.get_by_member_id.assert_not_called()


def test_missing_member_id_returns_401(api_client, auth_setup):
    """A request without a portal identifier is rejected."""
    _, oauth_validate, portal_service = auth_setup

    response = api_client.get(
        "/protected",
        headers={"Authorization": "Bearer valid-access-token"},
    )

    assert response.status_code == 401
    oauth_validate.assert_not_awaited()
    portal_service.get_by_member_id.assert_not_called()


def test_invalid_installation_token_returns_401(
    api_client,
    auth_setup,
):
    """An OAuth token that belongs to another installation is rejected."""
    _, oauth_validate, portal_service = auth_setup
    oauth_validate.side_effect = Bitrix24InstallationValidationError(
        "Portal mismatch",
    )

    response = api_client.get("/protected", headers=make_headers())

    assert response.status_code == 401
    portal_service.get_by_member_id.assert_not_called()


def test_invalid_oauth_token_returns_401(api_client, auth_setup):
    """An invalid token returned by the OAuth server is rejected."""
    _, oauth_validate, portal_service = auth_setup
    oauth_validate.side_effect = Bitrix24OAuthError(
        "invalid_token",
        "Invalid access token",
    )

    response = api_client.get("/protected", headers=make_headers())

    assert response.status_code == 401
    portal_service.get_by_member_id.assert_not_called()


def test_oauth_network_error_returns_502(api_client, auth_setup):
    """An unavailable OAuth service does not grant access."""
    _, oauth_validate, portal_service = auth_setup
    oauth_validate.side_effect = httpx.ConnectError("Connection failed")

    response = api_client.get("/protected", headers=make_headers())

    assert response.status_code == 502
    portal_service.get_by_member_id.assert_not_called()


def test_unregistered_portal_returns_403(
    api_client,
    auth_setup,
):
    """A valid token without a local portal record is rejected."""
    _, _, portal_service = auth_setup
    portal_service.get_by_member_id.return_value = None

    response = api_client.get("/protected", headers=make_headers())

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("portal_updates", "expected_detail"),
    [
        ({"is_active": False}, "connection is inactive"),
        ({"installation_ready": False}, "installation is not complete"),
    ],
)
def test_unavailable_portal_returns_403(
    api_client,
    auth_setup,
    portal_updates,
    expected_detail,
):
    """Inactive portals and unfinished installations are rejected."""
    portal, _, _ = auth_setup

    for attribute, value in portal_updates.items():
        setattr(portal, attribute, value)

    response = api_client.get("/protected", headers=make_headers())

    assert response.status_code == 403
    assert expected_detail in response.json()["detail"]
