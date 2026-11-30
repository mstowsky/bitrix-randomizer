"""Tests for the Bitrix24 event API client."""

from unittest.mock import AsyncMock

import pytest

from app.integrations.bitrix24.client import (
    Bitrix24APIError,
    Bitrix24APIVersion,
)
from app.integrations.bitrix24.events import Bitrix24EventClient


@pytest.fixture
def event_client() -> Bitrix24EventClient:
    """Provide a Bitrix24 event client."""
    return Bitrix24EventClient()


@pytest.mark.asyncio
async def test_get_event_handlers(
    event_client: Bitrix24EventClient,
) -> None:
    """Registered event handlers are returned."""
    handlers = [
        {
            "event": "ONAPPUNINSTALL",
            "handler": "https://example.com/events",
            "offline": 0,
        }
    ]
    event_client.rest_client.call = AsyncMock(return_value={"result": handlers})

    result = await event_client.get_event_handlers(
        client_endpoint="https://example.bitrix24.ru/rest/",
        access_token="access-token",
    )

    assert result == handlers
    event_client.rest_client.call.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.ru/rest/",
        access_token="access-token",
        method="event.get",
        version=Bitrix24APIVersion.V2,
        params=None,
    )


@pytest.mark.asyncio
async def test_get_event_handlers_rejects_invalid_result(
    event_client: Bitrix24EventClient,
) -> None:
    """An invalid event.get result raises a validation error."""
    event_client.rest_client.call = AsyncMock(return_value={"result": "invalid"})

    with pytest.raises(ValueError, match="Invalid response from Bitrix24 event.get"):
        await event_client.get_event_handlers(
            client_endpoint="https://example.bitrix24.ru/rest/",
            access_token="access-token",
        )


@pytest.mark.asyncio
async def test_get_event_handlers_rejects_invalid_handler_item(
    event_client: Bitrix24EventClient,
) -> None:
    """An event.get result must contain handler objects."""
    event_client.rest_client.call = AsyncMock(
        return_value={"result": [{"event": "ONAPPUNINSTALL"}, "invalid"]}
    )

    with pytest.raises(ValueError, match="Invalid response from Bitrix24 event.get"):
        await event_client.get_event_handlers(
            client_endpoint="https://example.bitrix24.ru/rest/",
            access_token="access-token",
        )


@pytest.mark.asyncio
async def test_bind_event(
    event_client: Bitrix24EventClient,
) -> None:
    """An event handler is registered successfully."""
    event_client.rest_client.call = AsyncMock(return_value={"result": True})

    result = await event_client.bind_event(
        client_endpoint="https://example.bitrix24.ru/rest/",
        access_token="access-token",
        event="ONAPPUNINSTALL",
        handler="https://example.com/events",
    )

    assert result is True
    event_client.rest_client.call.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.ru/rest/",
        access_token="access-token",
        method="event.bind",
        version=Bitrix24APIVersion.V2,
        params={
            "event": "ONAPPUNINSTALL",
            "handler": "https://example.com/events",
        },
    )


@pytest.mark.asyncio
async def test_bind_event_rejects_invalid_result(
    event_client: Bitrix24EventClient,
) -> None:
    """An invalid event.bind result raises a validation error."""
    event_client.rest_client.call = AsyncMock(return_value={"result": "true"})

    with pytest.raises(ValueError, match="Invalid response from Bitrix24 event.bind"):
        await event_client.bind_event(
            client_endpoint="https://example.bitrix24.ru/rest/",
            access_token="access-token",
            event="ONAPPUNINSTALL",
            handler="https://example.com/events",
        )


@pytest.mark.asyncio
async def test_ensure_event_handler_skips_existing_subscription(
    event_client: Bitrix24EventClient,
) -> None:
    """An existing online subscription is not registered again."""
    event_client.get_event_handlers = AsyncMock(
        return_value=[
            {
                "event": "ONAPPUNINSTALL",
                "handler": "https://example.com/events",
                "offline": 0,
            }
        ]
    )
    event_client.bind_event = AsyncMock()

    result = await event_client.ensure_event_handler(
        client_endpoint="https://example.bitrix24.ru/rest/",
        access_token="access-token",
        event="ONAPPUNINSTALL",
        handler="https://example.com/events",
    )

    assert result is False
    event_client.get_event_handlers.assert_awaited_once()
    event_client.bind_event.assert_not_awaited()


@pytest.mark.asyncio
async def test_ensure_event_handler_registers_missing_subscription(
    event_client: Bitrix24EventClient,
) -> None:
    """A missing subscription is registered."""
    event_client.get_event_handlers = AsyncMock(return_value=[])
    event_client.bind_event = AsyncMock(return_value=True)

    result = await event_client.ensure_event_handler(
        client_endpoint="https://example.bitrix24.ru/rest/",
        access_token="access-token",
        event="ONAPPUNINSTALL",
        handler="https://example.com/events",
    )

    assert result is True
    event_client.get_event_handlers.assert_awaited_once()
    event_client.bind_event.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.ru/rest/",
        access_token="access-token",
        event="ONAPPUNINSTALL",
        handler="https://example.com/events",
    )


@pytest.mark.asyncio
async def test_ensure_event_handler_registers_online_when_only_offline_exists(
    event_client: Bitrix24EventClient,
) -> None:
    """An offline subscription does not replace the required online subscription."""
    event_client.get_event_handlers = AsyncMock(
        return_value=[
            {
                "event": "ONAPPUNINSTALL",
                "handler": "https://example.com/events",
                "offline": 1,
            }
        ]
    )
    event_client.bind_event = AsyncMock(return_value=True)

    result = await event_client.ensure_event_handler(
        client_endpoint="https://example.bitrix24.ru/rest/",
        access_token="access-token",
        event="ONAPPUNINSTALL",
        handler="https://example.com/events",
    )

    assert result is True
    event_client.bind_event.assert_awaited_once()


@pytest.mark.asyncio
async def test_request_propagates_shared_api_error(
    event_client: Bitrix24EventClient,
) -> None:
    """Bitrix24 REST errors are propagated as the shared API exception."""
    api_error = Bitrix24APIError(
        method="event.get",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=200,
    )
    event_client.rest_client.call = AsyncMock(side_effect=api_error)

    with pytest.raises(Bitrix24APIError) as exc_info:
        await event_client.get_event_handlers(
            client_endpoint="https://example.bitrix24.ru/rest/",
            access_token="access-token",
        )

    assert exc_info.value is api_error
    assert exc_info.value.error_code == "ACCESS_DENIED"
    assert exc_info.value.description == "Access denied"
