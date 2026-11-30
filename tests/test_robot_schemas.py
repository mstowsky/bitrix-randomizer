"""Tests for Bitrix24 CRM robot schemas."""

import pytest
from pydantic import ValidationError

from app.integrations.bitrix24.robot_payload import parse_robot_form_payload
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


def test_robot_request_parses_form_payload() -> None:
    """A URL-encoded robot request is parsed into the expected schema."""
    body = (
        b"workflow_id=workflow123"
        b"&code=test_robot"
        b"&document_id[0]=crm"
        b"&document_id[1]=CCrmDocumentDeal"
        b"&document_id[2]=DEAL_123"
        b"&document_type[0]=crm"
        b"&document_type[1]=CCrmDocumentDeal"
        b"&document_type[2]=DEAL"
        b"&event_token=token123"
        b"&properties[message]=Hello"
        b"&use_subscription=Y"
        b"&timeout_duration=30"
        b"&ts=1790295294"
        b"&auth[domain]=example.bitrix24.com"
        b"&auth[member_id]=member123"
        b"&auth[access_token]=access123"
        b"&auth[application_token]=application123"
    )

    payload = parse_robot_form_payload(body)
    robot_request = Bitrix24RobotRequest.model_validate(payload)

    assert robot_request.workflow_id == "workflow123"
    assert robot_request.code == "test_robot"
    assert robot_request.document_id == [
        "crm",
        "CCrmDocumentDeal",
        "DEAL_123",
    ]
    assert robot_request.document_type == [
        "crm",
        "CCrmDocumentDeal",
        "DEAL",
    ]
    assert robot_request.event_token == "token123"
    assert robot_request.properties == {"message": "Hello"}
    assert robot_request.use_subscription == "Y"
    assert robot_request.timeout_duration == 30
    assert robot_request.ts == 1790295294
    assert robot_request.auth is not None
    assert robot_request.auth.domain == "example.bitrix24.com"
    assert robot_request.auth.member_id == "member123"
    assert robot_request.auth.access_token == "access123"
    assert robot_request.auth.application_token == "application123"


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
