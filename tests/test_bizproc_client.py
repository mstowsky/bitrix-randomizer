"""Tests for the Bitrix24 business process REST API client."""

from unittest.mock import AsyncMock

import pytest

from app.integrations.bitrix24.bizproc import Bitrix24BizprocClient


@pytest.fixture
def bizproc_client() -> Bitrix24BizprocClient:
    """Provide a business process API client."""
    return Bitrix24BizprocClient()


@pytest.mark.asyncio
async def test_send_event_success(
    bizproc_client: Bitrix24BizprocClient,
) -> None:
    """A successful event send returns True."""
    bizproc_client.rest_client.call = AsyncMock(
        return_value={"result": True},
    )

    result = await bizproc_client.send_event(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        event_token="test-event-token",
        return_values={
            "generated_value": 42,
        },
        log_message="Generator completed.",
    )

    assert result is True

    bizproc_client.rest_client.call.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        method="bizproc.event.send",
        params={
            "event_token": "test-event-token",
            "return_values": {
                "generated_value": 42,
            },
            "log_message": "Generator completed.",
        },
    )


@pytest.mark.asyncio
async def test_send_event_supports_text_value(
    bizproc_client: Bitrix24BizprocClient,
) -> None:
    """A text result is passed without modification."""
    bizproc_client.rest_client.call = AsyncMock(
        return_value={"result": True},
    )

    result = await bizproc_client.send_event(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        event_token="test-event-token",
        return_values={
            "generated_value": "Ab12Cd34",
        },
    )

    assert result is True

    bizproc_client.rest_client.call.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        method="bizproc.event.send",
        params={
            "event_token": "test-event-token",
            "return_values": {
                "generated_value": "Ab12Cd34",
            },
        },
    )


@pytest.mark.asyncio
async def test_send_event_rejects_empty_token(
    bizproc_client: Bitrix24BizprocClient,
) -> None:
    """An empty event token is rejected."""
    bizproc_client.rest_client.call = AsyncMock()

    with pytest.raises(ValueError, match="event token"):
        await bizproc_client.send_event(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            event_token=" ",
            return_values={
                "generated_value": 42,
            },
        )

    bizproc_client.rest_client.call.assert_not_called()


@pytest.mark.asyncio
async def test_send_event_rejects_invalid_result(
    bizproc_client: Bitrix24BizprocClient,
) -> None:
    """A response without a boolean result is rejected."""
    bizproc_client.rest_client.call = AsyncMock(
        return_value={"result": "success"},
    )

    with pytest.raises(ValueError, match="Invalid result"):
        await bizproc_client.send_event(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            event_token="test-event-token",
            return_values={
                "generated_value": 42,
            },
        )
