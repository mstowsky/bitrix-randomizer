"""REST API client for Bitrix24 CRM robot registration."""

import httpx


class Bitrix24RobotAPIError(Exception):
    """Error returned by the Bitrix24 REST API."""

    def __init__(self, error: str, description: str) -> None:
        self.error = error
        self.description = description
        super().__init__(f"Bitrix24 API error: {error}")


class Bitrix24RobotClient:
    """Client for registering CRM robots in Bitrix24."""

    def __init__(self, timeout: float = 15.0) -> None:
        """Initialize the client."""
        self.timeout = timeout

    async def add_robot(
        self,
        client_endpoint: str,
        access_token: str,
        params: dict[str, object],
    ) -> bool:
        """Register a CRM robot using bizproc.robot.add."""
        if not client_endpoint or not access_token:
            raise ValueError("Bitrix24 endpoint and access token are required.")

        required_fields = ("CODE", "HANDLER", "NAME")

        for field in required_fields:
            if not params.get(field):
                raise ValueError(f"Robot parameter {field} is required.")

        if "auth" in params:
            raise ValueError("Robot parameters must not contain auth.")

        url = f"{client_endpoint.rstrip('/')}/bizproc.robot.add"
        payload = {**params, "auth": access_token}

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(url, json=payload)

        try:
            response_data = response.json()
        except ValueError as exc:
            raise ValueError("Invalid JSON response from Bitrix24.") from exc

        if not isinstance(response_data, dict):
            raise ValueError("Invalid response from Bitrix24.")

        if response_data.get("error"):
            raise Bitrix24RobotAPIError(
                error=str(response_data["error"]),
                description=str(response_data.get("error_description", "")),
            )

        response.raise_for_status()

        result = response_data.get("result")

        if not isinstance(result, bool):
            raise ValueError("Invalid result from Bitrix24 bizproc.robot.add.")

        return result
