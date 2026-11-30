"""REST API client for Bitrix24 event subscriptions."""

from app.integrations.bitrix24.client import (
    Bitrix24APIError,
    Bitrix24APIVersion,
    Bitrix24RESTClient,
)

# Keep the old exception name available for backward compatibility.
Bitrix24EventAPIError = Bitrix24APIError


class Bitrix24EventClient:
    """Client for managing Bitrix24 event subscriptions."""

    def __init__(self, timeout: float = 15.0) -> None:
        self.rest_client = Bitrix24RESTClient(timeout=timeout)

    async def get_event_handlers(
        self,
        client_endpoint: str,
        access_token: str,
    ) -> list[dict[str, object]]:
        """Return event handlers registered by the application."""
        response_data = await self._request(
            client_endpoint=client_endpoint,
            method="event.get",
            access_token=access_token,
        )

        result = response_data.get("result")
        if not isinstance(result, list) or not all(isinstance(item, dict) for item in result):
            raise ValueError("Invalid response from Bitrix24 event.get.")

        return result

    async def bind_event(
        self,
        client_endpoint: str,
        access_token: str,
        event: str,
        handler: str,
    ) -> bool:
        """Register an online event handler."""
        response_data = await self._request(
            client_endpoint=client_endpoint,
            method="event.bind",
            access_token=access_token,
            params={
                "event": event,
                "handler": handler,
            },
        )

        result = response_data.get("result")
        if not isinstance(result, bool):
            raise ValueError("Invalid response from Bitrix24 event.bind.")

        return result

    async def ensure_event_handler(
        self,
        client_endpoint: str,
        access_token: str,
        event: str,
        handler: str,
    ) -> bool:
        """Ensure that the specified event handler is registered."""
        handlers = await self.get_event_handlers(
            client_endpoint=client_endpoint,
            access_token=access_token,
        )

        for registered_handler in handlers:
            if (
                registered_handler.get("event") == event
                and registered_handler.get("handler") == handler
                and registered_handler.get("offline") == 0
            ):
                return False

        return await self.bind_event(
            client_endpoint=client_endpoint,
            access_token=access_token,
            event=event,
            handler=handler,
        )

    async def _request(
        self,
        client_endpoint: str,
        method: str,
        access_token: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Send a REST 2.0 request through the shared HTTP client."""
        return await self.rest_client.call(
            client_endpoint=client_endpoint,
            access_token=access_token,
            method=method,
            version=Bitrix24APIVersion.V2,
            params=params,
        )
