"""Tests for Bitrix24 CRM robot service."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.security import encrypt_token
from app.schemas.robots import Bitrix24RobotRequest
from app.services.robot_service import (
    Bitrix24RobotService,
    InvalidRobotApplicationToken,
    InvalidRobotContext,
)


@pytest.fixture
def robot_request() -> Bitrix24RobotRequest:
    """Provide a valid CRM robot request."""
    return Bitrix24RobotRequest.model_validate(
        {
            "workflow_id": "workflow-123",
            "code": "bitrix_randomizer",
            "document_id": ["crm", "CCrmDocumentDeal", "DEAL_17"],
            "document_type": ["crm", "CCrmDocumentDeal", "DEAL"],
            "event_token": "event-token-123",
            "auth": {
                "domain": "example.bitrix24.ru",
                "member_id": "member-123",
                "application_token": "application-token",
            },
        }
    )


@pytest.fixture
def robot_service() -> Bitrix24RobotService:
    """Provide a robot service with a mocked portal service."""
    with patch("app.services.robot_service.PortalService") as portal_service_class:
        service = Bitrix24RobotService(MagicMock())
        service.portal_service = portal_service_class.return_value

    return service


def test_validate_request_accepts_valid_token(
    robot_service: Bitrix24RobotService,
    robot_request: Bitrix24RobotRequest,
) -> None:
    """A valid application token is accepted."""
    portal = MagicMock()
    portal.is_active = True
    portal.installation_ready = True
    portal.application_token_encrypted = encrypt_token("application-token")

    robot_service.portal_service.get_by_member_id.return_value = portal

    result = robot_service.validate_request(robot_request)

    assert result is portal
    robot_service.portal_service.get_by_member_id.assert_called_once_with("member-123")


def test_validate_request_rejects_unknown_portal(
    robot_service: Bitrix24RobotService,
    robot_request: Bitrix24RobotRequest,
) -> None:
    """A request from an unknown portal is rejected."""
    robot_service.portal_service.get_by_member_id.return_value = None

    with pytest.raises(InvalidRobotApplicationToken):
        robot_service.validate_request(robot_request)


def test_validate_request_rejects_invalid_token(
    robot_service: Bitrix24RobotService,
    robot_request: Bitrix24RobotRequest,
) -> None:
    """A request with an incorrect application token is rejected."""
    portal = MagicMock()
    portal.is_active = True
    portal.installation_ready = True
    portal.application_token_encrypted = encrypt_token("another-token")

    robot_service.portal_service.get_by_member_id.return_value = portal

    with pytest.raises(InvalidRobotApplicationToken):
        robot_service.validate_request(robot_request)


@pytest.mark.parametrize(
    ("is_active", "installation_ready", "encrypted_token"),
    [
        (False, True, "encrypted-token"),
        (True, False, "encrypted-token"),
        (True, True, None),
    ],
)
def test_validate_request_rejects_unavailable_portal(
    robot_service: Bitrix24RobotService,
    robot_request: Bitrix24RobotRequest,
    is_active: bool,
    installation_ready: bool,
    encrypted_token: str | None,
) -> None:
    """Inactive or incompletely installed portals are rejected."""
    portal = MagicMock()
    portal.is_active = is_active
    portal.installation_ready = installation_ready
    portal.application_token_encrypted = encrypted_token

    robot_service.portal_service.get_by_member_id.return_value = portal

    with pytest.raises(InvalidRobotApplicationToken):
        robot_service.validate_request(robot_request)


@pytest.mark.parametrize(
    "auth",
    [
        None,
        {},
        {"member_id": "member-123"},
        {"application_token": "application-token"},
    ],
)
def test_validate_request_rejects_missing_auth_data(
    robot_service: Bitrix24RobotService,
    auth: dict | None,
) -> None:
    """Requests without required authorization data are rejected."""
    payload = {
        "workflow_id": "workflow-123",
        "code": "bitrix_randomizer",
        "document_id": ["crm", "CCrmDocumentDeal", "DEAL_17"],
        "document_type": ["crm", "CCrmDocumentDeal", "DEAL"],
        "event_token": "event-token-123",
        "auth": auth,
    }
    request = Bitrix24RobotRequest.model_validate(payload)

    with pytest.raises(InvalidRobotApplicationToken):
        robot_service.validate_request(request)

    robot_service.portal_service.get_by_member_id.assert_not_called()


@pytest.mark.parametrize(
    ("document_id", "expected_deal_id"),
    [
        (["crm", "CCrmDocumentDeal", "DEAL_17"], 17),
        (["crm", "CCrmDocumentDeal", "DEAL_1"], 1),
        (["crm", "CCrmDocumentDeal", "DEAL_123456"], 123456),
    ],
)
def test_extract_deal_id_accepts_valid_context(
    robot_service: Bitrix24RobotService,
    robot_request: Bitrix24RobotRequest,
    document_id: list[str],
    expected_deal_id: int,
) -> None:
    """A valid deal document context returns its numeric ID."""
    request = robot_request.model_copy(update={"document_id": document_id})

    assert robot_service.extract_deal_id(request) == expected_deal_id


@pytest.mark.parametrize(
    "document_id",
    [
        ["crm", "CCrmDocumentDeal", "LEAD_17"],
        ["crm", "CCrmDocumentDeal", "CONTACT_17"],
        ["crm", "CCrmDocumentDeal", ""],
        ["crm", "CCrmDocumentDeal", "DEAL_0"],
        ["crm", "CCrmDocumentDeal", "DEAL_-17"],
        ["crm", "CCrmDocumentDeal", "DEAL_abc"],
        ["crm", "CCrmDocumentDeal", "DEAL_17_extra"],
        ["crm", "WrongDocumentType", "DEAL_17"],
        ["wrong", "CCrmDocumentDeal", "DEAL_17"],
        [],
        ["crm", "CCrmDocumentDeal"],
        ["crm", "CCrmDocumentDeal", "DEAL_17", "extra"],
    ],
)
def test_extract_deal_id_rejects_invalid_context(
    robot_service: Bitrix24RobotService,
    robot_request: Bitrix24RobotRequest,
    document_id: list[str],
) -> None:
    """An invalid deal document context is rejected."""
    request = robot_request.model_copy(update={"document_id": document_id})

    with pytest.raises(InvalidRobotContext):
        robot_service.extract_deal_id(request)


@pytest.mark.asyncio
async def test_get_deal_uses_portal_credentials(
    robot_service: Bitrix24RobotService,
) -> None:
    """A deal is retrieved using the portal's stored OAuth credentials."""
    portal = MagicMock()
    portal.id = "portal-id"
    portal.client_endpoint = "https://example.bitrix24.com/rest/"

    robot_service.portal_service.get_valid_access_token = AsyncMock(
        return_value="stored-access-token",
    )
    robot_service.crm_client.get_deal = AsyncMock(
        return_value={
            "id": 17,
            "title": "Test deal",
            "stageId": "NEW",
        },
    )

    result = await robot_service.get_deal(
        portal=portal,
        deal_id=17,
        select=["id", "title", "stageId"],
    )

    assert result == {
        "id": 17,
        "title": "Test deal",
        "stageId": "NEW",
    }

    robot_service.portal_service.get_valid_access_token.assert_awaited_once_with(
        "portal-id",
    )
    robot_service.crm_client.get_deal.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="stored-access-token",
        deal_id=17,
        select=["id", "title", "stageId"],
    )


@pytest.mark.asyncio
async def test_get_deal_rejects_missing_client_endpoint(
    robot_service: Bitrix24RobotService,
) -> None:
    """A portal without a REST endpoint cannot be used to retrieve a deal."""
    portal = MagicMock()
    portal.id = "portal-id"
    portal.client_endpoint = None

    robot_service.crm_client.get_deal = AsyncMock()

    with pytest.raises(ValueError, match="REST endpoint"):
        await robot_service.get_deal(
            portal=portal,
            deal_id=17,
            select=["id"],
        )

    robot_service.portal_service.get_valid_access_token.assert_not_called()
    robot_service.crm_client.get_deal.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_deal_propagates_token_refresh_error(
    robot_service: Bitrix24RobotService,
) -> None:
    """An OAuth token error is propagated without calling the CRM client."""
    portal = MagicMock()
    portal.id = "portal-id"
    portal.client_endpoint = "https://example.bitrix24.com/rest/"

    robot_service.portal_service.get_valid_access_token = AsyncMock(
        side_effect=RuntimeError("Token refresh failed"),
    )
    robot_service.crm_client.get_deal = AsyncMock()

    with pytest.raises(RuntimeError, match="Token refresh failed"):
        await robot_service.get_deal(
            portal=portal,
            deal_id=17,
            select=["id"],
        )

    robot_service.crm_client.get_deal.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_deal_custom_fields_uses_portal_credentials(
    robot_service: Bitrix24RobotService,
) -> None:
    """Custom deal fields are retrieved using the portal's OAuth credentials."""
    portal = MagicMock()
    portal.id = "portal-id"
    portal.client_endpoint = "https://example.bitrix24.com/rest/"

    fields = [
        {
            "id": 101,
            "name": "UF_CRM_1234567890",
            "userTypeId": "integer",
            "editFormLabel": "Целое число",
        },
    ]

    robot_service.portal_service.get_valid_access_token = AsyncMock(
        return_value="stored-access-token",
    )
    robot_service.crm_client.list_deal_custom_fields = AsyncMock(
        return_value=fields,
    )

    result = await robot_service.list_deal_custom_fields(portal=portal)

    assert result == fields

    robot_service.portal_service.get_valid_access_token.assert_awaited_once_with(
        "portal-id",
    )
    robot_service.crm_client.list_deal_custom_fields.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="stored-access-token",
    )


@pytest.mark.asyncio
async def test_list_deal_custom_fields_rejects_missing_client_endpoint(
    robot_service: Bitrix24RobotService,
) -> None:
    """A portal without a REST endpoint cannot list custom deal fields."""
    portal = MagicMock()
    portal.id = "portal-id"
    portal.client_endpoint = None

    robot_service.crm_client.list_deal_custom_fields = AsyncMock()

    with pytest.raises(ValueError, match="REST endpoint"):
        await robot_service.list_deal_custom_fields(portal=portal)

    robot_service.portal_service.get_valid_access_token.assert_not_called()
    robot_service.crm_client.list_deal_custom_fields.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_deal_fields_uses_portal_credentials(
    robot_service: Bitrix24RobotService,
) -> None:
    """Standard deal fields are retrieved using the portal's OAuth credentials."""
    portal = MagicMock()
    portal.id = "portal-id"
    portal.client_endpoint = "https://example.bitrix24.com/rest/"

    fields = [
        {
            "name": "title",
            "title": "Название",
            "type": "string",
            "editable": True,
        },
    ]

    robot_service.portal_service.get_valid_access_token = AsyncMock(
        return_value="stored-access-token",
    )
    robot_service.crm_client.list_deal_fields = AsyncMock(
        return_value=fields,
    )

    result = await robot_service.list_deal_fields(portal=portal)

    assert result == fields

    robot_service.portal_service.get_valid_access_token.assert_awaited_once_with(
        "portal-id",
    )
    robot_service.crm_client.list_deal_fields.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="stored-access-token",
    )


@pytest.mark.asyncio
async def test_list_deal_fields_rejects_missing_client_endpoint(
    robot_service: Bitrix24RobotService,
) -> None:
    """A portal without a REST endpoint cannot list standard deal fields."""
    portal = MagicMock()
    portal.id = "portal-id"
    portal.client_endpoint = None

    robot_service.crm_client.list_deal_fields = AsyncMock()

    with pytest.raises(ValueError, match="REST endpoint"):
        await robot_service.list_deal_fields(portal=portal)

    robot_service.portal_service.get_valid_access_token.assert_not_called()
    robot_service.crm_client.list_deal_fields.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_deal_uses_portal_credentials(
    robot_service: Bitrix24RobotService,
) -> None:
    """A deal is updated using the portal's stored OAuth credentials."""
    portal = MagicMock()
    portal.id = "portal-id"
    portal.client_endpoint = "https://example.bitrix24.com/rest/"

    fields = {
        "UF_CRM_1795431961": 42,
    }

    robot_service.portal_service.get_valid_access_token = AsyncMock(
        return_value="stored-access-token",
    )
    robot_service.crm_client.update_deal = AsyncMock(
        return_value=True,
    )

    result = await robot_service.update_deal(
        portal=portal,
        deal_id=17,
        fields=fields,
    )

    assert result is True

    robot_service.portal_service.get_valid_access_token.assert_awaited_once_with(
        "portal-id",
    )
    robot_service.crm_client.update_deal.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="stored-access-token",
        deal_id=17,
        fields=fields,
    )


@pytest.mark.asyncio
async def test_update_deal_rejects_missing_client_endpoint(
    robot_service: Bitrix24RobotService,
) -> None:
    """A portal without a REST endpoint cannot update a deal."""
    portal = MagicMock()
    portal.id = "portal-id"
    portal.client_endpoint = None

    robot_service.crm_client.update_deal = AsyncMock()

    with pytest.raises(ValueError, match="REST endpoint"):
        await robot_service.update_deal(
            portal=portal,
            deal_id=17,
            fields={"UF_CRM_1795431961": 42},
        )

    robot_service.portal_service.get_valid_access_token.assert_not_called()
    robot_service.crm_client.update_deal.assert_not_awaited()
