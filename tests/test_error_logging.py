"""Tests for the centralized error logging service."""

import json
import logging
from unittest.mock import Mock
from uuid import UUID

import pytest

from app.core.error_logging import (
    ErrorLoggingService,
    error_logging_service,
    sanitize_data,
    sanitize_string,
)


@pytest.fixture
def logger() -> Mock:
    """Return a mock logger."""
    return Mock(spec=logging.Logger)


@pytest.fixture
def service(logger: Mock) -> ErrorLoggingService:
    """Return an error logging service with a mock logger."""
    return ErrorLoggingService(logger=logger)


def get_logged_record(logger: Mock) -> dict:
    """Extract and decode the JSON log record."""
    logger.log.assert_called_once()

    message = logger.log.call_args.args[1]

    return json.loads(message)


def test_log_error_writes_structured_json(
    service: ErrorLoggingService,
    logger: Mock,
) -> None:
    """The service must write a structured JSON error record."""
    error = ValueError("Invalid generator configuration")

    service.log_error(
        error=error,
        module="robots",
        operation="generate_value",
        context={
            "portal_id": "portal-123",
            "robot_code": "bitrix_randomizer",
            "deal_id": 123,
        },
    )

    record = get_logged_record(logger)

    assert record["level"] == "ERROR"
    assert record["module"] == "robots"
    assert record["operation"] == "generate_value"
    assert record["error_type"] == "ValueError"
    assert record["message"] == "Invalid generator configuration"

    assert record["context"] == {
        "portal_id": "portal-123",
        "robot_code": "bitrix_randomizer",
        "deal_id": 123,
    }

    assert "timestamp" in record


def test_log_error_uses_requested_log_level(
    service: ErrorLoggingService,
    logger: Mock,
) -> None:
    """The requested logging level must be passed to the logger."""
    service.log_error(
        error=RuntimeError("Temporary problem"),
        module="events",
        operation="install",
        level=logging.WARNING,
    )

    assert logger.log.call_args.args[0] == logging.WARNING

    record = get_logged_record(logger)

    assert record["level"] == "WARNING"


def test_log_error_uses_empty_context_by_default(
    service: ErrorLoggingService,
    logger: Mock,
) -> None:
    """The context must be empty when it is not provided."""
    service.log_error(
        error=RuntimeError("Something went wrong"),
        module="robots",
        operation="execute",
    )

    record = get_logged_record(logger)

    assert record["context"] == {}


@pytest.mark.parametrize(
    ("secret_key", "secret_value"),
    [
        ("access_token", "access-secret-123"),
        ("refresh_token", "refresh-secret-123"),
        ("client_secret", "client-secret-123"),
        ("password", "password-secret-123"),
        ("api_key", "api-key-secret-123"),
        ("authorization", "authorization-secret-123"),
        ("cookie", "cookie-secret-123"),
    ],
)
def test_sanitize_data_masks_sensitive_keys(
    secret_key: str,
    secret_value: str,
) -> None:
    """Sensitive dictionary values must be redacted."""
    result = sanitize_data(
        {
            secret_key: secret_value,
            "portal_id": "portal-123",
        }
    )

    assert result[secret_key] == "***REDACTED***"
    assert result["portal_id"] == "portal-123"
    assert secret_value not in json.dumps(result)


def test_sanitize_data_handles_nested_dictionaries() -> None:
    """Sensitive values must be redacted at every nesting level."""
    data = {
        "portal_id": "portal-123",
        "settings": {
            "oauth": {
                "access_token": "nested-access-token",
                "refresh_token": "nested-refresh-token",
            },
            "database": {
                "password": "database-password",
            },
        },
    }

    result = sanitize_data(data)

    assert result["portal_id"] == "portal-123"

    assert result["settings"]["oauth"]["access_token"] == "***REDACTED***"
    assert result["settings"]["oauth"]["refresh_token"] == "***REDACTED***"
    assert result["settings"]["database"]["password"] == "***REDACTED***"


def test_sanitize_data_handles_lists_and_tuples() -> None:
    """Nested lists and tuples must be sanitized."""
    data = [
        {"access_token": "token-one"},
        (
            {"password": "password-one"},
            {"portal_id": "portal-123"},
        ),
    ]

    result = sanitize_data(data)

    assert result[0]["access_token"] == "***REDACTED***"
    assert result[1][0]["password"] == "***REDACTED***"
    assert result[1][1]["portal_id"] == "portal-123"


def test_sanitize_data_preserves_safe_primitive_values() -> None:
    """Safe primitive values must remain unchanged."""
    data = {
        "string": "ordinary text",
        "integer": 123,
        "float": 12.5,
        "boolean": True,
        "none": None,
    }

    result = sanitize_data(data)

    assert result == data


def test_sanitize_data_does_not_serialize_arbitrary_objects() -> None:
    """Arbitrary objects must not expose their representations."""

    class SensitiveObject:
        def __repr__(self) -> str:
            return "access_token=very-secret-token"

    result = sanitize_data(
        {
            "value": SensitiveObject(),
        }
    )

    assert result["value"] == "<SensitiveObject>"
    assert "very-secret-token" not in json.dumps(result)


@pytest.mark.parametrize(
    "value",
    [
        "https://example.com/?access_token=secret123",
        "https://example.com/?refresh_token=secret123",
        "https://example.com/?client_secret=secret123",
        "https://example.com/?api_key=secret123",
        "https://example.com/?password=secret123",
    ],
)
def test_sanitize_string_masks_sensitive_query_parameters(
    value: str,
) -> None:
    """Sensitive URL query parameter values must be redacted."""
    result = sanitize_string(value)

    assert "***REDACTED***" in result
    assert "secret123" not in result


def test_sanitize_string_masks_bearer_tokens() -> None:
    """Bearer authorization tokens must be redacted."""
    value = "Authorization: Bearer very-secret-token-123"

    result = sanitize_string(value)

    assert "Bearer ***REDACTED***" in result
    assert "very-secret-token-123" not in result


@pytest.mark.parametrize(
    ("value", "secret"),
    [
        ("access_token=secret123", "secret123"),
        ("refresh_token: secret123", "secret123"),
        ('client_secret="secret123"', "secret123"),
        ("password: 'secret123'", "secret123"),
        ("api_key=secret123", "secret123"),
        ("authorization=secret123", "secret123"),
    ],
)
def test_sanitize_string_masks_sensitive_assignments(
    value: str,
    secret: str,
) -> None:
    """Sensitive key-value assignments must be redacted."""
    result = sanitize_string(value)

    assert "***REDACTED***" in result
    assert secret not in result


def test_log_error_does_not_include_unapproved_context_fields(
    service: ErrorLoggingService,
    logger: Mock,
) -> None:
    """Only explicitly approved context fields may be logged."""
    service.log_error(
        error=RuntimeError("Operation failed"),
        module="robots",
        operation="execute",
        context={
            "portal_id": "portal-123",
            "robot_code": "bitrix_randomizer",
            "deal_id": 123,
            "user_email": "user@example.com",
            "customer_name": "John Doe",
            "payload": {
                "access_token": "must-not-be-logged",
            },
        },
    )

    record = get_logged_record(logger)

    assert record["context"] == {
        "portal_id": "portal-123",
        "robot_code": "bitrix_randomizer",
        "deal_id": 123,
    }

    serialized = json.dumps(record)

    assert "user@example.com" not in serialized
    assert "John Doe" not in serialized
    assert "must-not-be-logged" not in serialized


def test_log_error_masks_sensitive_values_in_exception(
    service: ErrorLoggingService,
    logger: Mock,
) -> None:
    """Sensitive values in exception messages must be redacted."""
    error = RuntimeError("Request failed: access_token=very-secret-token")

    service.log_error(
        error=error,
        module="bitrix24",
        operation="request",
    )

    record = get_logged_record(logger)

    assert "very-secret-token" not in record["message"]
    assert "***REDACTED***" in record["message"]


def test_log_error_does_not_write_traceback(
    service: ErrorLoggingService,
    logger: Mock,
) -> None:
    """The service must not attach an unsafe exception traceback."""
    try:
        raise RuntimeError("Sensitive failure")
    except RuntimeError as error:
        service.log_error(
            error=error,
            module="robots",
            operation="execute",
        )

    assert logger.log.call_args.kwargs.get("exc_info") is None


def test_log_error_does_not_raise_when_logger_fails(
    logger: Mock,
) -> None:
    """A logging failure must not interrupt application execution."""
    logger.log.side_effect = RuntimeError("Logger is unavailable")

    service = ErrorLoggingService(logger=logger)

    service.log_error(
        error=RuntimeError("Original application error"),
        module="robots",
        operation="execute",
    )


def test_global_error_logging_service_is_available() -> None:
    """A shared service instance must be available for application modules."""
    assert isinstance(error_logging_service, ErrorLoggingService)


def test_sanitize_data_converts_uuid_to_string() -> None:
    """UUID values must be converted to strings."""
    identifier = UUID("12345678-1234-5678-1234-567812345678")

    result = sanitize_data(
        {
            "portal_id": identifier,
            "generator_id": identifier,
        }
    )

    assert result == {
        "portal_id": str(identifier),
        "generator_id": str(identifier),
    }


def test_log_error_preserves_uuid_context_identifiers(
    service: ErrorLoggingService,
    logger: Mock,
) -> None:
    """UUID identifiers must remain useful in structured log records."""
    identifier = UUID("12345678-1234-5678-1234-567812345678")

    service.log_error(
        error=RuntimeError("Operation failed"),
        module="robots",
        operation="execute",
        context={
            "portal_id": identifier,
            "generator_id": identifier,
            "deal_id": 123,
        },
    )

    record = get_logged_record(logger)

    assert record["context"] == {
        "portal_id": str(identifier),
        "generator_id": str(identifier),
        "deal_id": 123,
    }


def test_log_error_preserves_target_field_and_validation_context(
    service: ErrorLoggingService,
    logger: Mock,
) -> None:
    """Target field and validation details must be preserved in error logs."""
    validation = [
        {"field": "OPPORTUNITY", "message": "Invalid field value"},
        {"field": "CURRENCY_ID", "message": "Unsupported currency"},
    ]

    service.log_error(
        error=RuntimeError("CRM field update failed"),
        module="result_delivery",
        operation="update_deal",
        context={
            "portal_id": "portal-123",
            "deal_id": 456,
            "target_field": "OPPORTUNITY",
            "validation": validation,
            "error_category": "field_value_validation",
            "error_hint": (
                "Bitrix24 отклонил значение или формат поля. "
                "Проверьте тип и допустимые значения поля."
            ),
        },
    )

    record = get_logged_record(logger)

    assert record["context"] == {
        "portal_id": "portal-123",
        "deal_id": 456,
        "target_field": "OPPORTUNITY",
        "validation": validation,
        "error_category": "field_value_validation",
        "error_hint": (
            "Bitrix24 отклонил значение или формат поля. Проверьте тип и допустимые значения поля."
        ),
    }


def test_log_error_preserves_generator_type_context(
    service: ErrorLoggingService,
    logger: Mock,
) -> None:
    """Generator and robot result types must be preserved in error logs."""
    service.log_error(
        error=ValueError(
            "Generator type does not match robot type: "
            "generator_type=text, robot_result_type=number"
        ),
        module="robots",
        operation="validate_generator_type",
        context={
            "portal_id": "portal-123",
            "robot_code": "randomizer_number",
            "generator_id": "12345678-1234-5678-1234-567812345678",
            "generator_type": "text",
            "robot_result_type": "number",
        },
    )

    record = get_logged_record(logger)

    assert record["module"] == "robots"
    assert record["operation"] == "validate_generator_type"
    assert record["error_type"] == "ValueError"
    assert record["context"] == {
        "portal_id": "portal-123",
        "robot_code": "randomizer_number",
        "generator_id": "12345678-1234-5678-1234-567812345678",
        "generator_type": "text",
        "robot_result_type": "number",
    }
