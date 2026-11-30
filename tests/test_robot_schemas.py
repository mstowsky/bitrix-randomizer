"""Tests for Bitrix24 CRM robot schemas."""

import pytest
from pydantic import ValidationError

from app.schemas.robots import Bitrix24RobotRequest


def test_robot_request_parses_payload() -> None:
    """A valid CRM robot request is parsed correctly."""
    payload = {
        "workflow_id": "workflow-123",
        "code": "bitrix_randomizer",
        "document_id": ["crm", "CCrmDocumentDeal", "DEAL_17"],
        "document_type": ["crm", "CCrmDocumentDeal", "DEAL"],
        "event_token": "event-token-123",
        "properties": {
            "TEXT": "Test value",
            "COUNT": "42",
        },
        "use_subscription": "Y",
        "timeout_duration": "30",
        "ts": "1696527000",
        "auth": {
            "domain": "example.bitrix24.ru",
            "member_id": "member-123",
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "application_token": "application-token",
            "client_endpoint": "https://example.bitrix24.ru/rest/",
            "server_endpoint": "https://oauth.bitrix24.tech/rest/",
        },
    }

    robot_request = Bitrix24RobotRequest.model_validate(payload)

    assert robot_request.workflow_id == "workflow-123"
    assert robot_request.code == "bitrix_randomizer"
    assert robot_request.document_id == [
        "crm",
        "CCrmDocumentDeal",
        "DEAL_17",
    ]
    assert robot_request.document_type == [
        "crm",
        "CCrmDocumentDeal",
        "DEAL",
    ]
    assert robot_request.event_token == "event-token-123"
    assert robot_request.properties["TEXT"] == "Test value"
    assert robot_request.auth is not None
    assert robot_request.auth.member_id == "member-123"
    assert robot_request.timeout_duration == 30
    assert robot_request.ts == 1696527000


def test_robot_request_accepts_missing_optional_fields() -> None:
    """Optional fields may be omitted from a robot request."""
    payload = {
        "workflow_id": "workflow-123",
        "code": "bitrix_randomizer",
        "document_id": ["crm", "CCrmDocumentDeal", "DEAL_17"],
        "document_type": ["crm", "CCrmDocumentDeal", "DEAL"],
        "event_token": "event-token-123",
    }

    robot_request = Bitrix24RobotRequest.model_validate(payload)

    assert robot_request.properties == {}
    assert robot_request.auth is None
    assert robot_request.use_subscription is None
    assert robot_request.timeout_duration is None
    assert robot_request.ts is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("document_id", ["crm", "CCrmDocumentDeal"]),
        ("document_id", ["crm", "CCrmDocumentDeal", "DEAL_17", "extra"]),
        ("document_type", ["crm", "CCrmDocumentDeal"]),
        ("document_type", ["crm", "CCrmDocumentDeal", "DEAL", "extra"]),
    ],
)
def test_robot_request_rejects_invalid_document_identifiers(
    field: str,
    value: list[str],
) -> None:
    """Document identifiers must contain exactly three elements."""
    payload = {
        "workflow_id": "workflow-123",
        "code": "bitrix_randomizer",
        "document_id": ["crm", "CCrmDocumentDeal", "DEAL_17"],
        "document_type": ["crm", "CCrmDocumentDeal", "DEAL"],
        "event_token": "event-token-123",
    }
    payload[field] = value

    with pytest.raises(ValidationError):
        Bitrix24RobotRequest.model_validate(payload)


@pytest.mark.parametrize(
    "field",
    [
        "workflow_id",
        "code",
        "document_id",
        "document_type",
        "event_token",
    ],
)
def test_robot_request_rejects_missing_required_fields(field: str) -> None:
    """A request without a required field is rejected."""
    payload = {
        "workflow_id": "workflow-123",
        "code": "bitrix_randomizer",
        "document_id": ["crm", "CCrmDocumentDeal", "DEAL_17"],
        "document_type": ["crm", "CCrmDocumentDeal", "DEAL"],
        "event_token": "event-token-123",
    }
    del payload[field]

    with pytest.raises(ValidationError):
        Bitrix24RobotRequest.model_validate(payload)
