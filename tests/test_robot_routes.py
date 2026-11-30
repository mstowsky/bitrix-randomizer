"""Tests for Bitrix24 CRM robot endpoints."""

from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from app.api.routes.robots import get_db
from app.integrations.bitrix24.client import Bitrix24APIError
from app.main import app


@pytest.fixture
def client():
    """Create a test client without a real database connection."""
    app.dependency_overrides[get_db] = lambda: None

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def robot_service_mock(monkeypatch):
    """Mock the CRM robot service."""
    service = Mock()

    monkeypatch.setattr(
        "app.api.routes.robots.Bitrix24RobotService",
        lambda db: service,
    )

    return service


def make_robot_payload() -> dict[str, str]:
    """Build a valid Bitrix24 CRM robot payload."""
    return {
        "workflow_id": "6ab5bcfde8e8b0.39728274",
        "code": "bitrix_randomizer",
        "document_id[0]": "crm",
        "document_id[1]": "CCrmDocumentDeal",
        "document_id[2]": "DEAL_17",
        "document_type[0]": "crm",
        "document_type[1]": "CCrmDocumentDeal",
        "document_type[2]": "DEAL",
        "event_token": "test-event-token",
        "properties[text]": "Test value",
        "use_subscription": "N",
        "timeout_duration": "0",
        "ts": "1790295294",
        "auth[access_token]": "test-access-token",
        "auth[refresh_token]": "test-refresh-token",
        "auth[domain]": "test.bitrix24.ru",
        "auth[client_endpoint]": "https://test.bitrix24.ru/rest/",
        "auth[member_id]": "test-member-id",
        "auth[application_token]": "test-application-token",
    }


def test_robot_request_is_validated_and_returns_501(
    client,
    robot_service_mock,
):
    """A valid request passes authorization and reaches execution placeholder."""
    portal = Mock()
    portal.id = "test-portal-id"

    robot_service_mock.validate_request.return_value = portal
    robot_service_mock.extract_deal_id.return_value = 17
    robot_service_mock.get_deal = AsyncMock(
        return_value={
            "id": 17,
            "title": "Test deal",
            "stageId": "NEW",
        },
    )
    robot_service_mock.list_deal_custom_fields = AsyncMock(
        return_value=[
            {
                "id": 101,
                "name": "UF_CRM_1234567890",
                "userTypeId": "integer",
                "editFormLabel": "Целое число",
            },
            {
                "id": 102,
                "name": "UF_CRM_1234567891",
                "userTypeId": "string",
                "editFormLabel": "Строка",
            },
        ],
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 501
    assert response.json() == {
        "detail": "Robot execution is not implemented yet.",
    }

    robot_service_mock.validate_request.assert_called_once()

    robot_request = robot_service_mock.validate_request.call_args.args[0]

    assert robot_request.workflow_id == "6ab5bcfde8e8b0.39728274"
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
    assert robot_request.event_token == "test-event-token"
    assert robot_request.properties == {"text": "Test value"}
    assert robot_request.auth is not None
    assert robot_request.auth.member_id == "test-member-id"

    robot_service_mock.extract_deal_id.assert_called_once_with(robot_request)
    robot_service_mock.get_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=17,
        select=["id", "title", "stageId"],
    )


def test_robot_request_with_invalid_application_token_returns_403(
    client,
    robot_service_mock,
):
    """A request with an invalid application token is rejected."""
    from app.services.robot_service import InvalidRobotApplicationToken

    robot_service_mock.validate_request.side_effect = InvalidRobotApplicationToken()

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "Forbidden"}

    robot_service_mock.validate_request.assert_called_once()


def test_robot_request_with_unknown_code_returns_404(
    client,
    robot_service_mock,
):
    """A request for an unknown robot is rejected."""
    payload = make_robot_payload()
    payload["code"] = "unknown_robot"

    response = client.post(
        "/robots/bitrix24",
        data=payload,
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Unknown robot."}

    robot_service_mock.validate_request.assert_not_called()


def test_robot_request_with_unsupported_document_type_returns_422(
    client,
    robot_service_mock,
):
    """A request for an unsupported document type is rejected."""
    payload = make_robot_payload()
    payload["document_type[2]"] = "LEAD"

    response = client.post(
        "/robots/bitrix24",
        data=payload,
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Unsupported CRM document type.",
    }

    robot_service_mock.validate_request.assert_not_called()


def test_robot_request_with_json_content_type_returns_415(
    client,
    robot_service_mock,
):
    """JSON requests are rejected because Bitrix24 sends form data."""
    response = client.post(
        "/robots/bitrix24",
        json={
            "workflow_id": "test-workflow",
            "code": "bitrix_randomizer",
        },
    )

    assert response.status_code == 415
    assert response.json() == {
        "detail": "Unsupported robot request content type.",
    }

    robot_service_mock.validate_request.assert_not_called()


def test_robot_request_with_invalid_body_returns_400(
    client,
    robot_service_mock,
):
    """Malformed URL-encoded field names are rejected."""
    response = client.post(
        "/robots/bitrix24",
        content=b"auth[member_id]invalid=value",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )

    assert response.status_code == 400
    assert response.json() == {
        "detail": "Invalid robot request body.",
    }

    robot_service_mock.validate_request.assert_not_called()


def test_robot_request_with_crm_api_error_returns_502(
    client,
    robot_service_mock,
):
    """A Bitrix24 CRM API error is returned as a gateway error."""
    portal = Mock()
    portal.id = "test-portal-id"

    robot_service_mock.validate_request.return_value = portal
    robot_service_mock.extract_deal_id.return_value = 17
    robot_service_mock.get_deal = AsyncMock(
        side_effect=Bitrix24APIError(
            method="crm.deal.get",
            error_code="ACCESS_DENIED",
            description="Access denied",
            status_code=403,
        ),
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Failed to retrieve CRM deal.",
    }

    robot_service_mock.get_deal.assert_awaited_once()
