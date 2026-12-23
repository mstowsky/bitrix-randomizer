"""Tests for the shared Bitrix24 REST HTTP client."""

from unittest.mock import patch

import httpx
import pytest

import app.integrations.bitrix24.client as client_module
from app.integrations.bitrix24.client import (
    Bitrix24APIError,
    Bitrix24APIVersion,
    Bitrix24RESTClient,
    _classify_bitrix_api_error,
)


@pytest.fixture
def rest_client() -> Bitrix24RESTClient:
    """Provide a shared REST client."""
    return Bitrix24RESTClient()


def mock_http_response(monkeypatch, response: httpx.Response) -> list[httpx.Request]:
    """Mock AsyncClient and capture outgoing requests."""
    requests: list[httpx.Request] = []
    async_client_class = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return response

    transport = httpx.MockTransport(handler)

    def async_client_factory(*, timeout: float) -> httpx.AsyncClient:
        return async_client_class(transport=transport, timeout=timeout)

    monkeypatch.setattr(
        client_module.httpx,
        "AsyncClient",
        async_client_factory,
    )

    return requests


def test_build_url_for_rest_v2() -> None:
    """Build a REST 2.0 URL using the existing client endpoint."""
    url = Bitrix24RESTClient._build_url(
        "https://example.bitrix24.com/rest/",
        "event.get",
        Bitrix24APIVersion.V2,
    )

    assert url == "https://example.bitrix24.com/rest/event.get"

    url = Bitrix24RESTClient._build_url(
        "https://example.bitrix24.com/rest/",
        "crm.deal.get",
        Bitrix24APIVersion.V3,
    )

    assert url == "https://example.bitrix24.com/rest/api/crm.deal.get"


@pytest.mark.asyncio
async def test_call_sends_authenticated_rest_v2_request(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """Send auth and method parameters in a REST 2.0 JSON body."""
    requests = mock_http_response(
        monkeypatch,
        httpx.Response(200, json={"result": True}),
    )

    result = await rest_client.call(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="test-token",
        method="event.bind",
        params={"event": "ONAPPINSTALL"},
    )

    assert result == {"result": True}
    assert len(requests) == 1
    assert str(requests[0].url) == ("https://example.bitrix24.com/rest/event.bind")
    assert requests[0].method == "POST"
    assert requests[0].read() == (b'{"event":"ONAPPINSTALL","auth":"test-token"}')


@pytest.mark.asyncio
async def test_call_sends_idempotency_key_for_rest_v3(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """Send Idempotency-Key only when explicitly supplied for REST 3.0."""
    requests = mock_http_response(
        monkeypatch,
        httpx.Response(200, json={"result": {"result": True}}),
    )

    await rest_client.call(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="test-token",
        method="crm.deal.update",
        params={"id": 123, "fields": {"TITLE": "Updated"}},
        idempotency_key="operation-123",
    )

    assert requests[0].headers["Idempotency-Key"] == "operation-123"


@pytest.mark.asyncio
async def test_call_rejects_idempotency_key_for_rest_v2(
    rest_client: Bitrix24RESTClient,
) -> None:
    """Do not send REST 3.0 idempotency headers to REST 2.0."""
    with pytest.raises(ValueError, match="only by REST API 3.0"):
        await rest_client.call(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="test-token",
            method="event.get",
            idempotency_key="operation-123",
        )


@pytest.mark.asyncio
async def test_call_detects_rest_v2_error(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """Parse the legacy REST 2.0 error structure."""
    mock_http_response(
        monkeypatch,
        httpx.Response(
            200,
            json={
                "error": "ACCESS_DENIED",
                "error_description": "Access denied",
            },
        ),
    )

    with pytest.raises(Bitrix24APIError) as exc_info:
        await rest_client.call(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="test-token",
            method="event.get",
        )

    assert exc_info.value.error_code == "ACCESS_DENIED"
    assert exc_info.value.description == "Access denied"
    assert exc_info.value.status_code == 200


@pytest.mark.asyncio
async def test_call_detects_rest_v3_error(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """Parse the REST 3.0 error structure."""
    mock_http_response(
        monkeypatch,
        httpx.Response(
            400,
            json={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Invalid field value",
                    "validation": [
                        {
                            "field": "opportunity",
                            "message": "Invalid field value",
                        }
                    ],
                }
            },
        ),
    )

    with pytest.raises(Bitrix24APIError) as exc_info:
        await rest_client.call(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="test-token",
            method="crm.deal.update",
        )

    assert exc_info.value.error_code == "VALIDATION_ERROR"
    assert exc_info.value.description == "Invalid field value"
    assert exc_info.value.status_code == 400
    assert exc_info.value.validation == [
        {
            "field": "opportunity",
            "message": "Invalid field value",
        }
    ]


@pytest.mark.asyncio
async def test_call_logs_crm_update_error_with_field_context(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """CRM update errors must include deal and target field context."""
    validation = [
        {
            "field": "opportunity",
            "message": "Invalid field value",
        }
    ]

    mock_http_response(
        monkeypatch,
        httpx.Response(
            400,
            json={
                "error": {
                    "code": "BITRIX_REST_V3_EXCEPTION_DTOVALIDATIONEXCEPTION",
                    "message": "Field validation failed",
                    "validation": validation,
                }
            },
        ),
    )

    with patch.object(
        client_module.error_logging_service,
        "log_error",
    ) as log_error:
        with pytest.raises(Bitrix24APIError) as exc_info:
            await rest_client.call(
                client_endpoint="https://example.bitrix24.com/rest/",
                access_token="test-token",
                portal_id="portal-123",
                method="crm.deal.update",
                params={
                    "id": 123,
                    "fields": {
                        "OPPORTUNITY": "invalid-value",
                    },
                },
            )

    assert exc_info.value.logged is True

    log_error.assert_called_once()

    context = log_error.call_args.kwargs["context"]

    assert context == {
        "rest_method": "crm.deal.update",
        "error_code": "BITRIX_REST_V3_EXCEPTION_DTOVALIDATIONEXCEPTION",
        "error_category": "field_value_validation",
        "error_hint": (
            "Bitrix24 отклонил значение или формат поля. Проверьте тип и допустимые значения поля."
        ),
        "portal_id": "portal-123",
        "deal_id": 123,
        "target_field": "OPPORTUNITY",
        "validation": validation,
        "http_status": 400,
    }


@pytest.mark.asyncio
async def test_call_detects_invalid_json(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """Raise a dedicated API error when a successful response is not JSON."""
    mock_http_response(
        monkeypatch,
        httpx.Response(
            200,
            content=b"not-json",
            headers={"Content-Type": "application/json"},
        ),
    )

    with pytest.raises(Bitrix24APIError) as exc_info:
        await rest_client.call(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="test-token",
            method="event.get",
        )

    assert exc_info.value.error_code == "INVALID_JSON"


@pytest.mark.asyncio
async def test_call_rejects_non_object_json(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """Reject valid JSON values that are not response objects."""
    mock_http_response(
        monkeypatch,
        httpx.Response(200, json=["unexpected", "list"]),
    )

    with pytest.raises(Bitrix24APIError) as exc_info:
        await rest_client.call(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="test-token",
            method="event.get",
        )

    assert exc_info.value.error_code == "INVALID_RESPONSE"


@pytest.mark.asyncio
async def test_call_detects_http_error_with_non_json_body(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """Classify a non-JSON unsuccessful HTTP response as an HTTP error."""
    mock_http_response(
        monkeypatch,
        httpx.Response(
            502,
            content=b"Bad Gateway",
            headers={"Content-Type": "text/plain"},
        ),
    )

    with pytest.raises(Bitrix24APIError) as exc_info:
        await rest_client.call(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="test-token",
            method="event.get",
        )

    assert exc_info.value.error_code == "HTTP_ERROR"
    assert exc_info.value.status_code == 502


@pytest.mark.asyncio
async def test_call_detects_http_transport_error_without_exposing_url(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """Convert transport errors without exposing sensitive endpoint URLs."""
    sensitive_endpoint = "https://example.bitrix24.com/rest/secret-endpoint"

    async_client_class = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(
            f"Connection failed: {request.url}",
            request=request,
        )

    transport = httpx.MockTransport(handler)

    def async_client_factory(*, timeout: float) -> httpx.AsyncClient:
        return async_client_class(transport=transport, timeout=timeout)

    monkeypatch.setattr(
        client_module.httpx,
        "AsyncClient",
        async_client_factory,
    )

    with pytest.raises(Bitrix24APIError) as exc_info:
        await rest_client.call(
            client_endpoint=sensitive_endpoint,
            access_token="test-token",
            method="event.get",
        )

    error = exc_info.value

    assert error.error_code == "HTTP_TRANSPORT_ERROR"
    assert error.description == "Failed to communicate with Bitrix24."
    assert "secret-endpoint" not in str(error)
    assert isinstance(error.__cause__, httpx.ConnectError)


@pytest.mark.asyncio
async def test_call_rejects_auth_in_params(
    rest_client: Bitrix24RESTClient,
) -> None:
    """Prevent request parameters from overriding the OAuth token."""
    with pytest.raises(ValueError, match="must not contain auth"):
        await rest_client.call(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="test-token",
            method="event.get",
            params={"auth": "another-token"},
        )


def test_resolve_version_for_rest_v3(
    rest_client: Bitrix24RESTClient,
) -> None:
    """Known REST 3.0 methods use REST API 3.0."""
    assert rest_client._resolve_version("crm.deal.get") == Bitrix24APIVersion.V3


def test_resolve_version_for_rest_v2(
    rest_client: Bitrix24RESTClient,
) -> None:
    """Known legacy methods use REST API 2.0."""
    assert rest_client._resolve_version("bizproc.robot.add") == Bitrix24APIVersion.V2


def test_resolve_version_defaults_to_rest_v2(
    rest_client: Bitrix24RESTClient,
) -> None:
    """Unknown methods use REST API 2.0 by default."""
    assert rest_client._resolve_version("unknown.method") == Bitrix24APIVersion.V2


def test_resolve_version_for_crm_deal_field_list(
    rest_client: Bitrix24RESTClient,
) -> None:
    """The CRM deal field list method uses REST API 3.0."""
    assert rest_client._resolve_version("crm.deal.field.list") == Bitrix24APIVersion.V3


@pytest.mark.asyncio
async def test_call_logs_bitrix_api_error_without_exposing_secrets(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """REST API errors must be logged once without exposing credentials."""
    mock_http_response(
        monkeypatch,
        httpx.Response(
            400,
            json={
                "error": "ACCESS_DENIED",
                "error_description": "Access denied",
            },
        ),
    )

    with patch.object(
        client_module.error_logging_service,
        "log_error",
    ) as log_error:
        with pytest.raises(Bitrix24APIError) as exc_info:
            await rest_client.call(
                client_endpoint="https://example.bitrix24.com/rest/",
                access_token="super-secret-token",
                method="event.get",
                params={"filter": {"ID": 123}},
            )

    error = exc_info.value

    assert error.logged is True
    log_error.assert_called_once()

    kwargs = log_error.call_args.kwargs

    assert kwargs["error"] is error
    assert kwargs["module"] == "bitrix24_rest"
    assert kwargs["operation"] == "request"
    assert kwargs["context"] == {
        "rest_method": "event.get",
        "error_code": "ACCESS_DENIED",
        "error_category": "access_denied",
        "error_hint": (
            "Bitrix24 отказал в доступе. Проверьте права пользователя "
            "и доступность REST API на портале."
        ),
        "http_status": 400,
    }

    serialized = str(kwargs)

    assert "super-secret-token" not in serialized
    assert "example.bitrix24.com" not in serialized


@pytest.mark.asyncio
async def test_call_logs_transport_error_once(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """HTTP transport errors must be centrally logged."""
    async_client_class = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(
            "Connection failed",
            request=request,
        )

    transport = httpx.MockTransport(handler)

    def async_client_factory(*, timeout: float) -> httpx.AsyncClient:
        return async_client_class(
            transport=transport,
            timeout=timeout,
        )

    monkeypatch.setattr(
        client_module.httpx,
        "AsyncClient",
        async_client_factory,
    )

    with patch.object(
        client_module.error_logging_service,
        "log_error",
    ) as log_error:
        with pytest.raises(Bitrix24APIError) as exc_info:
            await rest_client.call(
                client_endpoint="https://example.bitrix24.com/rest/",
                access_token="super-secret-token",
                method="event.get",
            )

    error = exc_info.value

    assert error.logged is True
    assert error.error_code == "HTTP_TRANSPORT_ERROR"

    log_error.assert_called_once()

    kwargs = log_error.call_args.kwargs

    assert kwargs["module"] == "bitrix24_rest"
    assert kwargs["operation"] == "request"
    assert kwargs["context"] == {
        "rest_method": "event.get",
        "error_code": "HTTP_TRANSPORT_ERROR",
        "error_category": "unknown_bitrix_error",
        "error_hint": (
            "Bitrix24 отклонил запрос. Изучите код ошибки "
            "и диагностические данные validation в журнале."
        ),
    }

    assert "super-secret-token" not in str(kwargs)


def test_resolve_version_for_crm_add_deal_field_value(
    rest_client: Bitrix24RESTClient,
) -> None:
    """The CRM add field value method uses REST API 3.0."""
    assert rest_client._resolve_version("crm.deal.addfieldvalue") == Bitrix24APIVersion.V3


@pytest.mark.asyncio
async def test_call_sends_crm_add_deal_field_value_via_rest_v3(
    rest_client: Bitrix24RESTClient,
    monkeypatch,
) -> None:
    """Send the CRM add field value request to the REST 3.0 endpoint."""
    requests = mock_http_response(
        monkeypatch,
        httpx.Response(200, json={"result": {"result": True}}),
    )

    result = await rest_client.call(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        method="crm.deal.addfieldvalue",
        params={
            "id": 123,
            "fieldName": "UF_CRM_123456",
            "value": "Generated value",
        },
    )

    assert result == {"result": {"result": True}}
    assert len(requests) == 1
    assert str(requests[0].url) == ("https://example.bitrix24.com/rest/api/crm.deal.addfieldvalue")
    assert requests[0].method == "POST"
    assert requests[0].read() == (
        b'{"id":123,"fieldName":"UF_CRM_123456","value":"Generated value","auth":"access-token"}'
    )


@pytest.mark.parametrize(
    ("error_code", "expected_category"),
    [
        (
            "BITRIX_REST_V3_EXCEPTION_ENTITYNOTFOUNDEXCEPTION",
            "entity_not_found",
        ),
        (
            "BITRIX_REST_V3_EXCEPTION_UNKNOWNDTOPROPERTYEXCEPTION",
            "unknown_field",
        ),
        (
            "BITRIX_REST_V3_EXCEPTION_VALIDATION_DTOVALIDATIONEXCEPTION",
            "field_value_validation",
        ),
        (
            "BITRIX_REST_V3_EXCEPTION_VALIDATION_REQUESTVALIDATIONEXCEPTION",
            "request_validation",
        ),
        (
            "BITRIX_REST_V3_EXCEPTION_DTOVALIDATIONEXCEPTION",
            "field_value_validation",
        ),
        ("ACCESS_DENIED", "access_denied"),
        ("insufficient_scope", "insufficient_permissions"),
        ("expired_token", "authorization_error"),
        ("QUERY_LIMIT_EXCEEDED", "rate_limit"),
        ("INTERNAL_SERVER_ERROR", "bitrix_server_error"),
        ("UNRECOGNIZED_ERROR", "unknown_bitrix_error"),
    ],
)
def test_classify_bitrix_api_error(
    error_code: str,
    expected_category: str,
) -> None:
    """Known Bitrix24 error codes must receive stable diagnostic categories."""
    category, hint = _classify_bitrix_api_error(error_code)

    assert category == expected_category
    assert hint
