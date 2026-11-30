"""Tests for Bitrix24 CRM robot service."""

from unittest.mock import MagicMock, patch

import pytest

from app.core.security import encrypt_token
from app.schemas.robots import Bitrix24RobotRequest
from app.services.robot_service import (
    Bitrix24RobotService,
    InvalidRobotApplicationToken,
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

    robot_service.validate_request(robot_request)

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
