"""REST API client for Bitrix24 business process events."""

from app.integrations.bitrix24.client import Bitrix24RESTClient


class Bitrix24BizprocClient:
    """Client for returning output values to Bitrix24 business processes."""

    def __init__(self, timeout: float = 15.0) -> None:
        """Initialize the client."""
        self.rest_client = Bitrix24RESTClient(timeout=timeout)

    async def send_event(
        self,
        client_endpoint: str,
        access_token: str,
        event_token: str,
        return_values: dict[str, object] | None = None,
        log_message: str | None = None,
    ) -> bool:
        """Return output values to a running business process."""
        if not event_token or not event_token.strip():
            raise ValueError("Bitrix24 event token is required.")

        params: dict[str, object] = {
            "event_token": event_token,
        }

        if return_values is not None:
            params["return_values"] = return_values

        if log_message:
            params["log_message"] = log_message

        response_data = await self.rest_client.call(
            client_endpoint=client_endpoint,
            access_token=access_token,
            method="bizproc.event.send",
            params=params,
        )

        result = response_data.get("result")

        if not isinstance(result, bool):
            raise ValueError(
                "Invalid result from Bitrix24 bizproc.event.send.",
            )

        return result
