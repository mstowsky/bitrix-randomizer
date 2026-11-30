"""REST API client for Bitrix24 CRM robot registration."""

import logging

import httpx

logger = logging.getLogger(__name__)


class Bitrix24RobotAPIError(Exception):
    """Error returned by the Bitrix24 REST API."""

    def __init__(self, error: str, description: str) -> None:
        self.error = error
        self.description = description
        super().__init__(f"Bitrix24 API error: {error}")


class Bitrix24RobotClient:
    """Client for registering and updating CRM robots in Bitrix24."""

    # These fields can be updated without replacing robot properties.
    UPDATE_FIELDS = {
        "HANDLER",
        "AUTH_USER_ID",
        "USE_SUBSCRIPTION",
        "NAME",
        "DESCRIPTION",
        "DOCUMENT_TYPE",
        "FILTER",
        "USE_PLACEMENT",
        "PLACEMENT_HANDLER",
    }

    def __init__(self, timeout: float = 15.0) -> None:
        """Initialize the client."""
        self.timeout = timeout

    async def _request(
        self,
        client_endpoint: str,
        access_token: str,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Send an authenticated REST request to Bitrix24."""
        if not client_endpoint or not access_token:
            raise ValueError("Bitrix24 endpoint and access token are required.")

        url = f"{client_endpoint.rstrip('/')}/{method}"
        payload = {**(params or {}), "auth": access_token}

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(url, json=payload)

        try:
            response_data = response.json()
        except ValueError as exc:
            raise ValueError("Invalid JSON response from Bitrix24.") from exc

        if not isinstance(response_data, dict):
            raise ValueError("Invalid response from Bitrix24.")

        if response_data.get("error"):
            error = str(response_data["error"])
            description = str(response_data.get("error_description", ""))

            logger.error(
                "Bitrix24 REST method %s failed: %s — %s",
                method,
                error,
                description,
            )

            raise Bitrix24RobotAPIError(
                error=error,
                description=description,
            )

        response.raise_for_status()
        return response_data

    async def list_robots(
        self,
        client_endpoint: str,
        access_token: str,
    ) -> list[str]:
        """Return codes of robots registered by the application."""
        response_data = await self._request(
            client_endpoint=client_endpoint,
            access_token=access_token,
            method="bizproc.robot.list",
        )

        result = response_data.get("result")

        if not isinstance(result, list) or not all(isinstance(code, str) for code in result):
            raise ValueError("Invalid result from Bitrix24 bizproc.robot.list.")

        logger.info(
            "Bitrix24 bizproc.robot.list returned robot codes: %s",
            result,
        )

        return result

    async def add_robot(
        self,
        client_endpoint: str,
        access_token: str,
        params: dict[str, object],
    ) -> bool:
        """Register a CRM robot using bizproc.robot.add."""
        required_fields = ("CODE", "HANDLER", "NAME")

        for field in required_fields:
            if not params.get(field):
                raise ValueError(f"Robot parameter {field} is required.")

        if "auth" in params:
            raise ValueError("Robot parameters must not contain auth.")

        response_data = await self._request(
            client_endpoint=client_endpoint,
            access_token=access_token,
            method="bizproc.robot.add",
            params=params,
        )

        result = response_data.get("result")

        if not isinstance(result, bool):
            raise ValueError("Invalid result from Bitrix24 bizproc.robot.add.")

        logger.info(
            "Bitrix24 bizproc.robot.add returned result: %s",
            result,
        )

        return result

    async def update_robot(
        self,
        client_endpoint: str,
        access_token: str,
        code: str,
        fields: dict[str, object],
    ) -> bool:
        """Update an existing CRM robot using bizproc.robot.update."""
        if not code:
            raise ValueError("Robot parameter CODE is required.")

        if not fields:
            raise ValueError("Robot fields are required for update.")

        if "auth" in fields or "CODE" in fields:
            raise ValueError("Robot update fields must not contain auth or CODE.")

        unsupported_fields = set(fields) - self.UPDATE_FIELDS

        if unsupported_fields:
            raise ValueError(
                "Unsupported robot update fields: " + ", ".join(sorted(unsupported_fields))
            )

        response_data = await self._request(
            client_endpoint=client_endpoint,
            access_token=access_token,
            method="bizproc.robot.update",
            params={
                "CODE": code,
                "FIELDS": fields,
            },
        )

        result = response_data.get("result")

        if not isinstance(result, bool):
            raise ValueError("Invalid result from Bitrix24 bizproc.robot.update.")

        logger.info(
            "Bitrix24 bizproc.robot.update for %s returned result: %s",
            code,
            result,
        )

        return result

    async def ensure_robot(
        self,
        client_endpoint: str,
        access_token: str,
        params: dict[str, object],
    ) -> bool:
        """Register a missing robot or update an existing one."""
        code = params.get("CODE")

        if not isinstance(code, str) or not code:
            raise ValueError("Robot parameter CODE is required.")

        if "auth" in params:
            raise ValueError("Robot parameters must not contain auth.")

        registered_codes = await self.list_robots(
            client_endpoint=client_endpoint,
            access_token=access_token,
        )

        if code not in registered_codes:
            logger.info(
                "Bitrix24 robot %s is not registered; starting registration.",
                code,
            )

            return await self.add_robot(
                client_endpoint=client_endpoint,
                access_token=access_token,
                params=params,
            )

        logger.info(
            "Bitrix24 robot %s is already registered; updating its configuration.",
            code,
        )

        update_fields = {
            field: value for field, value in params.items() if field in self.UPDATE_FIELDS
        }

        return await self.update_robot(
            client_endpoint=client_endpoint,
            access_token=access_token,
            code=code,
            fields=update_fields,
        )
