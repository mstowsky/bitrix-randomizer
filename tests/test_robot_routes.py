"""Tests for Bitrix24 CRM robot endpoints."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.api.routes.robots import get_db
from app.integrations.bitrix24.client import Bitrix24APIError
from app.main import app
from app.services.result_delivery_service import ResultUpdateError

TEST_DEAL_ID = 17
TEST_GENERATED_NUMBER = 42
TEST_NUMBER_FIELD = "UF_CRM_1795431961"
TEST_GENERATED_TEXT = "Ab12Cd34Ef56"
TEST_TEXT_FIELD = "UF_CRM_1795431973"

TEST_GENERATOR_ID = UUID("12345678-1234-5678-1234-567812345678")

NUMBER_ROBOT_CODE = "randomizer_number"
TEXT_ROBOT_CODE = "randomizer_text"


@pytest.fixture
def client():
    """Create a test client without a real database connection."""
    app.dependency_overrides[get_db] = lambda: None

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def robot_service_mock(monkeypatch):
    """Mock the CRM robot service and typed robot generators."""
    service = Mock()
    service.send_event = AsyncMock(return_value=True)

    monkeypatch.setattr(
        "app.api.routes.robots.Bitrix24RobotService",
        lambda db: service,
    )

    monkeypatch.setattr(
        "app.robots.number.NumberRobotHandler.generate",
        lambda self, config: TEST_GENERATED_NUMBER,
    )

    monkeypatch.setattr(
        "app.robots.text.TextRobotHandler.generate",
        lambda self, config: TEST_GENERATED_TEXT,
    )

    return service


def make_robot_payload(
    code: str = NUMBER_ROBOT_CODE,
    *,
    generator_id: str | None = None,
    target_field: str | None = None,
    multiple_field_mode: str = "overwrite",
) -> dict[str, str]:
    """Build a valid Bitrix24 CRM robot payload."""
    if generator_id is None:
        generator_id = str(TEST_GENERATOR_ID)

    if target_field is None:
        target_field = TEST_TEXT_FIELD if code == TEXT_ROBOT_CODE else TEST_NUMBER_FIELD

    return {
        "workflow_id": "6ab5bcfde8e8b0.39728274",
        "code": code,
        "document_id[0]": "crm",
        "document_id[1]": "CCrmDocumentDeal",
        "document_id[2]": "DEAL_17",
        "document_type[0]": "crm",
        "document_type[1]": "CCrmDocumentDeal",
        "document_type[2]": "DEAL",
        "event_token": "test-event-token",
        "properties[generator_id]": generator_id,
        "properties[target_field]": target_field,
        "properties[multiple_field_mode]": multiple_field_mode,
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


def make_generator(
    generator_type: str = "number",
    *,
    config: dict | None = None,
):
    """Create a saved generator representation."""
    if config is None:
        if generator_type == "number":
            config = {
                "min_value": 10,
                "max_value": 100,
            }
        else:
            config = {
                "length": 12,
                "use_russian": False,
                "use_english": True,
                "use_digits": True,
                "use_special_chars": False,
                "use_uppercase": True,
                "use_lowercase": True,
            }

    return SimpleNamespace(
        id=TEST_GENERATOR_ID,
        type=generator_type,
        config=config,
    )


def configure_valid_robot_request(
    robot_service_mock,
    code: str = NUMBER_ROBOT_CODE,
):
    """Configure the service mock for a valid robot request."""
    portal = Mock()
    portal.id = "test-portal-id"

    generator_type = "text" if code == TEXT_ROBOT_CODE else "number"
    target_field = TEST_TEXT_FIELD if generator_type == "text" else TEST_NUMBER_FIELD

    generator = make_generator(generator_type)

    robot_service_mock.validate_request.return_value = portal
    robot_service_mock.extract_deal_id.return_value = TEST_DEAL_ID
    robot_service_mock.get_generator.return_value = generator

    robot_service_mock.get_deal = AsyncMock(
        side_effect=[
            {
                "id": TEST_DEAL_ID,
                "title": "Test deal",
                "stageId": "NEW",
            },
            {
                "id": TEST_DEAL_ID,
                target_field: (
                    TEST_GENERATED_TEXT if generator_type == "text" else TEST_GENERATED_NUMBER
                ),
            },
        ],
    )

    robot_service_mock.list_deal_fields = AsyncMock(
        return_value=[
            {
                "name": TEST_NUMBER_FIELD,
                "title": "Целое число",
                "type": "int",
                "editable": True,
                "multiple": False,
            },
            {
                "name": TEST_TEXT_FIELD,
                "title": "Строка",
                "type": "string",
                "editable": True,
                "multiple": False,
            },
        ],
    )

    robot_service_mock.update_deal = AsyncMock(return_value=True)
    robot_service_mock.send_event = AsyncMock(return_value=True)
    robot_service_mock.add_deal_field_value = AsyncMock(return_value=True)

    return portal


def test_robot_request_generates_number_and_updates_deal(
    client,
    robot_service_mock,
):
    """A valid number robot request uses the saved generator and updates the deal."""
    portal = configure_valid_robot_request(robot_service_mock)

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(code=NUMBER_ROBOT_CODE),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.validate_request.assert_called_once()

    robot_request = robot_service_mock.validate_request.call_args.args[0]

    assert robot_request.workflow_id == "6ab5bcfde8e8b0.39728274"
    assert robot_request.code == NUMBER_ROBOT_CODE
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
    assert robot_request.properties == {
        "generator_id": str(TEST_GENERATOR_ID),
        "target_field": TEST_NUMBER_FIELD,
        "multiple_field_mode": "overwrite",
    }
    assert robot_request.auth is not None
    assert robot_request.auth.member_id == "test-member-id"

    robot_service_mock.extract_deal_id.assert_called_once_with(robot_request)

    robot_service_mock.get_generator.assert_called_once_with(
        portal=portal,
        generator_id=TEST_GENERATOR_ID,
    )

    robot_service_mock.get_deal.assert_any_await(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        select=["id", "title", "stageId"],
    )

    robot_service_mock.update_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        fields={
            TEST_NUMBER_FIELD: TEST_GENERATED_NUMBER,
        },
    )

    robot_service_mock.send_event.assert_awaited_once_with(
        portal=portal,
        event_token="test-event-token",
        return_values={
            "generated_value": TEST_GENERATED_NUMBER,
        },
        log_message="Генератор успешно выполнил работу.",
    )

    assert robot_service_mock.get_deal.await_count == 2

    robot_service_mock.get_deal.assert_awaited_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        select=["id", TEST_NUMBER_FIELD],
    )


def test_robot_request_generates_text_and_updates_deal(
    client,
    robot_service_mock,
):
    """A valid text robot request uses the saved generator and updates the deal."""
    portal = configure_valid_robot_request(
        robot_service_mock,
        code=TEXT_ROBOT_CODE,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(code=TEXT_ROBOT_CODE),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.validate_request.assert_called_once()

    robot_request = robot_service_mock.validate_request.call_args.args[0]

    assert robot_request.code == TEXT_ROBOT_CODE

    robot_service_mock.get_generator.assert_called_once_with(
        portal=portal,
        generator_id=TEST_GENERATOR_ID,
    )

    robot_service_mock.update_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        fields={
            TEST_TEXT_FIELD: TEST_GENERATED_TEXT,
        },
    )

    robot_service_mock.send_event.assert_awaited_once_with(
        portal=portal,
        event_token="test-event-token",
        return_values={
            "generated_value": TEST_GENERATED_TEXT,
        },
        log_message="Генератор успешно выполнил работу.",
    )

    robot_service_mock.get_deal.assert_awaited_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        select=["id", TEST_TEXT_FIELD],
    )

    assert robot_service_mock.get_deal.await_count == 2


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
    payload = make_robot_payload(code="unknown_robot")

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
            "code": NUMBER_ROBOT_CODE,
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


def test_robot_request_with_invalid_generator_id_returns_422(
    client,
    robot_service_mock,
):
    """A malformed generator UUID is rejected."""
    configure_valid_robot_request(robot_service_mock)

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(generator_id="not-a-uuid"),
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Invalid generator ID.",
    }

    robot_service_mock.get_generator.assert_not_called()


def test_robot_request_without_generator_id_returns_422(
    client,
    robot_service_mock,
):
    """A request without a generator ID is rejected."""
    configure_valid_robot_request(robot_service_mock)

    payload = make_robot_payload()
    payload.pop("properties[generator_id]")

    response = client.post(
        "/robots/bitrix24",
        data=payload,
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Generator ID is required.",
    }

    robot_service_mock.get_generator.assert_not_called()


def test_robot_request_without_target_field_returns_422(
    client,
    robot_service_mock,
):
    """A request without a target field is rejected."""
    configure_valid_robot_request(robot_service_mock)

    payload = make_robot_payload()
    payload.pop("properties[target_field]")

    response = client.post(
        "/robots/bitrix24",
        data=payload,
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Target field is required.",
    }

    robot_service_mock.get_generator.assert_not_called()


def test_robot_request_with_unknown_generator_returns_404(
    client,
    robot_service_mock,
):
    """A generator that does not belong to the portal is rejected."""
    configure_valid_robot_request(robot_service_mock)
    robot_service_mock.get_generator.return_value = None

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": (
            "Выбранный генератор был удалён или больше недоступен. "
            "Откройте настройки робота и выберите другой генератор."
        ),
    }

    robot_service_mock.get_generator.assert_called_once()
    robot_service_mock.update_deal.assert_not_awaited()
    robot_service_mock.send_event.assert_awaited_once()
    robot_service_mock.update_deal.assert_not_awaited()


def test_robot_request_with_mismatched_generator_type_returns_422(
    client,
    robot_service_mock,
    monkeypatch,
):
    """A number robot cannot use a text generator and logs the mismatch."""
    from unittest.mock import Mock

    configure_valid_robot_request(robot_service_mock)
    generator = make_generator("text")
    robot_service_mock.get_generator.return_value = generator

    log_error = Mock()

    monkeypatch.setattr(
        "app.api.routes.robots.error_logging_service.log_error",
        log_error,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(code=NUMBER_ROBOT_CODE),
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Generator type does not match robot type.",
    }

    log_error.assert_called_once()

    logged_call = log_error.call_args.kwargs

    assert isinstance(logged_call["error"], ValueError)
    assert str(logged_call["error"]) == (
        "Generator type does not match robot type: generator_type=text, robot_result_type=number"
    )
    assert logged_call["module"] == "robots"
    assert logged_call["operation"] == "validate_generator_type"
    assert logged_call["context"] == {
        "portal_id": "test-portal-id",
        "robot_code": NUMBER_ROBOT_CODE,
        "generator_id": TEST_GENERATOR_ID,
        "generator_type": "text",
        "robot_result_type": "number",
    }


def test_robot_request_with_deleted_target_field_returns_422(
    client,
    robot_service_mock,
):
    """A robot with a deleted target field is rejected."""
    configure_valid_robot_request(robot_service_mock)

    robot_service_mock.list_deal_fields.return_value = [
        field
        for field in robot_service_mock.list_deal_fields.return_value
        if field["name"] != TEST_NUMBER_FIELD
    ]

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": (
            "Выбранное поле сделки больше не существует. "
            "Откройте настройки робота и выберите другое поле."
        ),
    }

    robot_service_mock.update_deal.assert_not_awaited()
    robot_service_mock.add_deal_field_value.assert_not_awaited()


def test_robot_request_with_readonly_target_field_returns_422(
    client,
    robot_service_mock,
):
    """A robot with a read-only target field is rejected."""
    configure_valid_robot_request(robot_service_mock)

    robot_service_mock.list_deal_fields.return_value[0]["editable"] = False

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": ("Выбранное поле сделки недоступно для редактирования. Выберите другое поле."),
    }

    robot_service_mock.update_deal.assert_not_awaited()
    robot_service_mock.add_deal_field_value.assert_not_awaited()


def test_robot_request_with_crm_api_error_returns_502(
    client,
    robot_service_mock,
):
    """A Bitrix24 API error while retrieving a deal is returned as a gateway error."""
    portal = Mock()
    portal.id = "test-portal-id"

    robot_service_mock.validate_request.return_value = portal
    robot_service_mock.extract_deal_id.return_value = TEST_DEAL_ID
    robot_service_mock.get_generator.return_value = make_generator("number")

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


def test_robot_request_with_update_api_error_returns_502(
    client,
    robot_service_mock,
):
    """A Bitrix24 API error while updating a deal is returned as a gateway error."""
    configure_valid_robot_request(robot_service_mock)

    robot_service_mock.update_deal.side_effect = Bitrix24APIError(
        method="crm.deal.update",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=403,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.update_deal.assert_awaited_once()


def test_robot_request_with_failed_update_returns_502(
    client,
    robot_service_mock,
):
    """A false result from the CRM update operation is treated as a failure."""
    configure_valid_robot_request(robot_service_mock)

    robot_service_mock.update_deal.return_value = False

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.update_deal.assert_awaited_once()


def test_robot_request_with_mismatched_saved_value_returns_502(
    client,
    robot_service_mock,
):
    """A deal is not considered updated if the saved value differs."""
    portal = configure_valid_robot_request(robot_service_mock)

    robot_service_mock.get_deal.side_effect = [
        {
            "id": TEST_DEAL_ID,
            "title": "Test deal",
            "stageId": "NEW",
        },
        {
            "id": TEST_DEAL_ID,
            TEST_NUMBER_FIELD: 99,
        },
    ]

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(code=NUMBER_ROBOT_CODE),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.update_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        fields={
            TEST_NUMBER_FIELD: TEST_GENERATED_NUMBER,
        },
    )

    assert robot_service_mock.get_deal.await_count == 2


def test_number_robot_rejects_string_result(
    client,
    robot_service_mock,
    monkeypatch,
):
    """A number robot must not return a string."""
    configure_valid_robot_request(robot_service_mock)

    monkeypatch.setattr(
        "app.robots.number.NumberRobotHandler.generate",
        lambda self, config: "42",
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(code=NUMBER_ROBOT_CODE),
    )

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Robot generated a value with an invalid type.",
    }

    robot_service_mock.update_deal.assert_not_awaited()


def test_text_robot_rejects_integer_result(
    client,
    robot_service_mock,
    monkeypatch,
):
    """A text robot must not return an integer."""
    configure_valid_robot_request(
        robot_service_mock,
        code=TEXT_ROBOT_CODE,
    )

    monkeypatch.setattr(
        "app.robots.text.TextRobotHandler.generate",
        lambda self, config: 42,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(code=TEXT_ROBOT_CODE),
    )

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Robot generated a value with an invalid type.",
    }

    robot_service_mock.update_deal.assert_not_awaited()


def test_number_robot_rejects_boolean_result(
    client,
    robot_service_mock,
    monkeypatch,
):
    """A number robot must not return a boolean."""
    configure_valid_robot_request(robot_service_mock)

    monkeypatch.setattr(
        "app.robots.number.NumberRobotHandler.generate",
        lambda self, config: True,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(code=NUMBER_ROBOT_CODE),
    )

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Robot generated a value with an invalid type.",
    }

    robot_service_mock.update_deal.assert_not_awaited()


def test_robot_request_with_event_send_api_error_returns_502(
    client,
    robot_service_mock,
):
    """A Bitrix24 API error while returning output values is handled."""
    configure_valid_robot_request(robot_service_mock)

    robot_service_mock.send_event.side_effect = Bitrix24APIError(
        method="bizproc.event.send",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=403,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Failed to return result to business process.",
    }

    robot_service_mock.update_deal.assert_awaited_once()
    assert robot_service_mock.get_deal.await_count == 2
    robot_service_mock.send_event.assert_awaited_once()


def test_robot_request_when_event_send_returns_false_returns_502(
    client,
    robot_service_mock,
):
    """A false result from bizproc.event.send is treated as a failure."""
    configure_valid_robot_request(robot_service_mock)

    robot_service_mock.send_event.return_value = False

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Failed to return result to business process.",
    }

    robot_service_mock.update_deal.assert_awaited_once()
    assert robot_service_mock.get_deal.await_count == 2
    robot_service_mock.send_event.assert_awaited_once()


def test_robot_returns_value_when_crm_delivery_fails(
    client,
    robot_service_mock,
):
    """The business process receives the value even if CRM update fails."""
    configure_valid_robot_request(robot_service_mock)

    robot_service_mock.update_deal.side_effect = Bitrix24APIError(
        method="crm.deal.update",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=403,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.update_deal.assert_awaited_once()

    robot_service_mock.send_event.assert_awaited_once_with(
        portal=robot_service_mock.validate_request.return_value,
        event_token="test-event-token",
        return_values={"generated_value": TEST_GENERATED_NUMBER},
        log_message="Генератор успешно выполнил работу.",
    )


def test_robot_returns_error_when_business_process_delivery_fails(
    client,
    robot_service_mock,
):
    """CRM is updated even if returning the output parameter fails."""
    configure_valid_robot_request(robot_service_mock)

    robot_service_mock.send_event.side_effect = Bitrix24APIError(
        method="bizproc.event.send",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=403,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Failed to return result to business process.",
    }

    robot_service_mock.update_deal.assert_awaited_once_with(
        portal=robot_service_mock.validate_request.return_value,
        deal_id=TEST_DEAL_ID,
        fields={TEST_NUMBER_FIELD: TEST_GENERATED_NUMBER},
    )

    assert robot_service_mock.get_deal.await_count == 2

    robot_service_mock.send_event.assert_awaited_once_with(
        portal=robot_service_mock.validate_request.return_value,
        event_token="test-event-token",
        return_values={"generated_value": TEST_GENERATED_NUMBER},
        log_message="Генератор успешно выполнил работу.",
    )


def test_robot_returns_success_when_both_delivery_channels_succeed(
    client,
    robot_service_mock,
):
    """Both delivery channels receive the same generated value."""
    configure_valid_robot_request(robot_service_mock)

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.send_event.assert_awaited_once_with(
        portal=robot_service_mock.validate_request.return_value,
        event_token="test-event-token",
        return_values={"generated_value": TEST_GENERATED_NUMBER},
        log_message="Генератор успешно выполнил работу.",
    )


def test_robot_request_with_deleted_generator_notifies_business_process(
    client,
    robot_service_mock,
    monkeypatch,
):
    """A deleted generator is logged and the business process is notified."""
    portal = configure_valid_robot_request(robot_service_mock)
    robot_service_mock.get_generator.return_value = None

    log_error = Mock()

    monkeypatch.setattr(
        "app.api.routes.robots.error_logging_service.log_error",
        log_error,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": (
            "Выбранный генератор был удалён или больше недоступен. "
            "Откройте настройки робота и выберите другой генератор."
        ),
    }

    log_error.assert_called_once()

    logged_call = log_error.call_args.kwargs

    assert isinstance(logged_call["error"], LookupError)
    assert str(logged_call["error"]) == (
        "Configured generator was deleted or is no longer available."
    )
    assert logged_call["module"] == "robots"
    assert logged_call["operation"] == "validate_generator_exists"
    assert logged_call["context"] == {
        "portal_id": portal.id,
        "robot_code": NUMBER_ROBOT_CODE,
        "generator_id": TEST_GENERATOR_ID,
    }

    robot_service_mock.send_event.assert_awaited_once_with(
        portal=portal,
        event_token="test-event-token",
        return_values={},
        log_message=(
            "Ошибка: выбранный генератор был удалён или больше недоступен. "
            "Откройте настройки робота и выберите другой генератор."
        ),
    )

    robot_service_mock.get_deal.assert_not_awaited()
    robot_service_mock.list_deal_fields.assert_not_awaited()
    robot_service_mock.update_deal.assert_not_awaited()


def test_robot_request_appends_value_to_multiple_custom_field(
    client,
    robot_service_mock,
):
    """Append mode uses addfieldvalue for a multiple custom field."""
    portal = configure_valid_robot_request(robot_service_mock)

    robot_service_mock.list_deal_fields.return_value[0]["multiple"] = True

    robot_service_mock.get_deal.side_effect = [
        {
            "id": TEST_DEAL_ID,
            "title": "Test deal",
            "stageId": "NEW",
        },
        {
            "id": TEST_DEAL_ID,
            TEST_NUMBER_FIELD: [10, TEST_GENERATED_NUMBER],
        },
    ]

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(
            code=NUMBER_ROBOT_CODE,
            multiple_field_mode="append",
        ),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.add_deal_field_value.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        field_name=TEST_NUMBER_FIELD,
        value=TEST_GENERATED_NUMBER,
    )

    robot_service_mock.update_deal.assert_not_awaited()

    robot_service_mock.get_deal.assert_awaited_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        select=["id", TEST_NUMBER_FIELD],
    )


def test_robot_request_overwrites_multiple_custom_field(
    client,
    robot_service_mock,
):
    """Overwrite mode replaces multiple field values with one generated value."""
    portal = configure_valid_robot_request(robot_service_mock)

    robot_service_mock.list_deal_fields.return_value[0]["multiple"] = True

    robot_service_mock.get_deal.side_effect = [
        {
            "id": TEST_DEAL_ID,
            "title": "Test deal",
            "stageId": "NEW",
        },
        {
            "id": TEST_DEAL_ID,
            TEST_NUMBER_FIELD: [TEST_GENERATED_NUMBER],
        },
    ]

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(
            code=NUMBER_ROBOT_CODE,
            multiple_field_mode="overwrite",
        ),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.update_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        fields={TEST_NUMBER_FIELD: [TEST_GENERATED_NUMBER]},
    )

    robot_service_mock.add_deal_field_value.assert_not_awaited()


def test_robot_request_append_mode_keeps_single_custom_field_overwrite(
    client,
    robot_service_mock,
):
    """Append mode does not change the behavior of single custom fields."""
    portal = configure_valid_robot_request(robot_service_mock)

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(
            code=NUMBER_ROBOT_CODE,
            multiple_field_mode="append",
        ),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    robot_service_mock.update_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        fields={TEST_NUMBER_FIELD: TEST_GENERATED_NUMBER},
    )

    robot_service_mock.add_deal_field_value.assert_not_awaited()


def test_robot_returns_success_and_logs_unexpected_crm_delivery_error(
    client,
    robot_service_mock,
    monkeypatch,
):
    """Unexpected CRM delivery errors are logged without failing robot execution."""
    from unittest.mock import AsyncMock, Mock

    configure_valid_robot_request(robot_service_mock)

    unexpected_error = RuntimeError("Unexpected delivery failure")

    monkeypatch.setattr(
        "app.api.routes.robots.DealFieldResultDelivery.deliver",
        AsyncMock(side_effect=unexpected_error),
    )

    log_error = Mock()

    monkeypatch.setattr(
        "app.api.routes.robots.error_logging_service.log_error",
        log_error,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    log_error.assert_called_once_with(
        error=unexpected_error,
        module="robots",
        operation="deliver_result_to_crm_field",
        context={
            "portal_id": "test-portal-id",
            "robot_code": NUMBER_ROBOT_CODE,
            "deal_id": TEST_DEAL_ID,
            "target_field": TEST_NUMBER_FIELD,
        },
    )

    robot_service_mock.send_event.assert_awaited_once_with(
        portal=robot_service_mock.validate_request.return_value,
        event_token="test-event-token",
        return_values={"generated_value": TEST_GENERATED_NUMBER},
        log_message="Генератор успешно выполнил работу.",
    )


def test_robot_does_not_log_delivery_error_twice(
    client,
    robot_service_mock,
    monkeypatch,
):
    """Expected delivery errors are not logged again by the route."""
    from unittest.mock import AsyncMock, Mock

    configure_valid_robot_request(robot_service_mock)

    delivery_error = ResultUpdateError("Failed to update CRM deal.")

    monkeypatch.setattr(
        "app.api.routes.robots.DealFieldResultDelivery.deliver",
        AsyncMock(side_effect=delivery_error),
    )

    log_error = Mock()

    monkeypatch.setattr(
        "app.api.routes.robots.error_logging_service.log_error",
        log_error,
    )

    response = client.post(
        "/robots/bitrix24",
        data=make_robot_payload(),
    )

    assert response.status_code == 200
    assert response.json() == {"result": "success"}

    log_error.assert_not_called()

    robot_service_mock.send_event.assert_awaited_once_with(
        portal=robot_service_mock.validate_request.return_value,
        event_token="test-event-token",
        return_values={"generated_value": TEST_GENERATED_NUMBER},
        log_message="Генератор успешно выполнил работу.",
    )
