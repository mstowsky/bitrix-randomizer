"""Tests for the Bitrix24 CRM robot API client."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.integrations.bitrix24.robots import (
    Bitrix24RobotAPIError,
    Bitrix24RobotClient,
)


@pytest.fixture
def robot_client() -> Bitrix24RobotClient:
    """Provide a CRM robot API client."""
    return Bitrix24RobotClient()


@pytest.fixture
def robot_params() -> dict[str, object]:
    """Provide valid CRM robot registration parameters."""
    return {
        "CODE": "bitrix_randomizer",
        "HANDLER": "https://example.com/robots/bitrix24",
        "NAME": "Генератор случайных значений",
        "DESCRIPTION": "Генерация случайных значений для сделки",
        "USE_SUBSCRIPTION": "Y",
        "DOCUMENT_TYPE": [
            "crm",
            "CCrmDocumentDeal",
            "DEAL",
        ],
    }


@pytest.mark.asyncio
async def test_add_robot_success(
    robot_client: Bitrix24RobotClient,
    robot_params: dict[str, object],
) -> None:
    """A successfully registered robot returns True."""
    response = MagicMock()
    response.json.return_value = {"result": True}

    http_client = AsyncMock()
    http_client.post.return_value = response

    with patch("app.integrations.bitrix24.robots.httpx.AsyncClient") as client_class:
        client_class.return_value.__aenter__ = AsyncMock(return_value=http_client)
        client_class.return_value.__aexit__ = AsyncMock(return_value=None)

        result = await robot_client.add_robot(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            params=robot_params,
        )

    assert result is True

    http_client.post.assert_awaited_once_with(
        "https://example.bitrix24.com/rest/bizproc.robot.add",
        json={
            **robot_params,
            "auth": "access-token",
        },
    )
    response.raise_for_status.assert_called_once()


@pytest.mark.asyncio
async def test_add_robot_api_error(
    robot_client: Bitrix24RobotClient,
    robot_params: dict[str, object],
) -> None:
    """A Bitrix24 API error raises a dedicated exception."""
    response = MagicMock()
    response.json.return_value = {
        "error": "ERROR_ACTIVITY_ALREADY_INSTALLED",
        "error_description": "Robot already installed",
    }

    http_client = AsyncMock()
    http_client.post.return_value = response

    with patch("app.integrations.bitrix24.robots.httpx.AsyncClient") as client_class:
        client_class.return_value.__aenter__ = AsyncMock(return_value=http_client)
        client_class.return_value.__aexit__ = AsyncMock(return_value=None)

        with pytest.raises(Bitrix24RobotAPIError) as exc_info:
            await robot_client.add_robot(
                client_endpoint="https://example.bitrix24.com/rest/",
                access_token="access-token",
                params=robot_params,
            )

    assert exc_info.value.error == "ERROR_ACTIVITY_ALREADY_INSTALLED"
    assert exc_info.value.description == "Robot already installed"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("client_endpoint", "access_token"),
    [
        ("", "access-token"),
        ("https://example.bitrix24.com/rest/", ""),
    ],
)
async def test_add_robot_rejects_missing_connection_data(
    robot_client: Bitrix24RobotClient,
    robot_params: dict[str, object],
    client_endpoint: str,
    access_token: str,
) -> None:
    """Missing connection data is rejected."""
    with pytest.raises(ValueError):
        await robot_client.add_robot(
            client_endpoint=client_endpoint,
            access_token=access_token,
            params=robot_params,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["CODE", "HANDLER", "NAME"])
async def test_add_robot_rejects_missing_required_parameters(
    robot_client: Bitrix24RobotClient,
    robot_params: dict[str, object],
    field: str,
) -> None:
    """Missing required robot parameters are rejected."""
    del robot_params[field]

    with pytest.raises(ValueError, match=field):
        await robot_client.add_robot(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            params=robot_params,
        )


@pytest.mark.asyncio
async def test_add_robot_rejects_auth_in_params(
    robot_client: Bitrix24RobotClient,
    robot_params: dict[str, object],
) -> None:
    """The authorization token cannot be overridden by robot parameters."""
    robot_params["auth"] = "another-token"

    with pytest.raises(ValueError, match="auth"):
        await robot_client.add_robot(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            params=robot_params,
        )


@pytest.mark.asyncio
async def test_add_robot_rejects_invalid_response(
    robot_client: Bitrix24RobotClient,
    robot_params: dict[str, object],
) -> None:
    """An invalid Bitrix24 response is rejected."""
    response = MagicMock()
    response.json.return_value = {"result": "true"}

    http_client = AsyncMock()
    http_client.post.return_value = response

    with patch("app.integrations.bitrix24.robots.httpx.AsyncClient") as client_class:
        client_class.return_value.__aenter__ = AsyncMock(return_value=http_client)
        client_class.return_value.__aexit__ = AsyncMock(return_value=None)

        with pytest.raises(ValueError, match="Invalid result"):
            await robot_client.add_robot(
                client_endpoint="https://example.bitrix24.com/rest/",
                access_token="access-token",
                params=robot_params,
            )


@pytest.mark.asyncio
async def test_add_robot_rejects_invalid_json(
    robot_client: Bitrix24RobotClient,
    robot_params: dict[str, object],
) -> None:
    """An invalid JSON response is rejected."""
    response = MagicMock()
    response.json.side_effect = ValueError("Invalid JSON")

    http_client = AsyncMock()
    http_client.post.return_value = response

    with patch("app.integrations.bitrix24.robots.httpx.AsyncClient") as client_class:
        client_class.return_value.__aenter__ = AsyncMock(return_value=http_client)
        client_class.return_value.__aexit__ = AsyncMock(return_value=None)

        with pytest.raises(ValueError, match="Invalid JSON"):
            await robot_client.add_robot(
                client_endpoint="https://example.bitrix24.com/rest/",
                access_token="access-token",
                params=robot_params,
            )


@pytest.mark.asyncio
async def test_list_robots_success(robot_client: Bitrix24RobotClient) -> None:
    """Registered robot codes are returned."""
    response = MagicMock()
    response.json.return_value = {"result": ["bitrix_randomizer", "another_robot"]}

    http_client = AsyncMock()
    http_client.post.return_value = response

    with patch("app.integrations.bitrix24.robots.httpx.AsyncClient") as client_class:
        client_class.return_value.__aenter__ = AsyncMock(return_value=http_client)
        client_class.return_value.__aexit__ = AsyncMock(return_value=None)

        result = await robot_client.list_robots(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
        )

    assert result == ["bitrix_randomizer", "another_robot"]
    http_client.post.assert_awaited_once_with(
        "https://example.bitrix24.com/rest/bizproc.robot.list",
        json={"auth": "access-token"},
    )


@pytest.mark.asyncio
async def test_list_robots_rejects_invalid_result(
    robot_client: Bitrix24RobotClient,
) -> None:
    """An invalid list response is rejected."""
    response = MagicMock()
    response.json.return_value = {"result": "bitrix_randomizer"}

    http_client = AsyncMock()
    http_client.post.return_value = response

    with patch("app.integrations.bitrix24.robots.httpx.AsyncClient") as client_class:
        client_class.return_value.__aenter__ = AsyncMock(return_value=http_client)
        client_class.return_value.__aexit__ = AsyncMock(return_value=None)

        with pytest.raises(ValueError, match="bizproc.robot.list"):
            await robot_client.list_robots(
                client_endpoint="https://example.bitrix24.com/rest/",
                access_token="access-token",
            )


@pytest.mark.asyncio
async def test_ensure_robot_updates_existing_robot(
    robot_client: Bitrix24RobotClient,
    robot_params: dict[str, object],
) -> None:
    """An already registered robot is updated instead of registered again."""
    expected_fields = {
        field: value for field, value in robot_params.items() if field in robot_client.UPDATE_FIELDS
    }

    with (
        patch.object(
            robot_client,
            "list_robots",
            new_callable=AsyncMock,
            return_value=["bitrix_randomizer"],
        ) as list_robots,
        patch.object(
            robot_client,
            "add_robot",
            new_callable=AsyncMock,
        ) as add_robot,
        patch.object(
            robot_client,
            "update_robot",
            new_callable=AsyncMock,
            return_value=True,
        ) as update_robot,
    ):
        result = await robot_client.ensure_robot(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            params=robot_params,
        )

    assert result is True
    list_robots.assert_awaited_once()
    add_robot.assert_not_awaited()
    update_robot.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        code="bitrix_randomizer",
        fields=expected_fields,
    )


@pytest.mark.asyncio
async def test_ensure_robot_registers_missing_robot(
    robot_client: Bitrix24RobotClient,
    robot_params: dict[str, object],
) -> None:
    """A missing robot is registered."""
    with (
        patch.object(
            robot_client,
            "list_robots",
            new_callable=AsyncMock,
            return_value=[],
        ),
        patch.object(
            robot_client,
            "add_robot",
            new_callable=AsyncMock,
            return_value=True,
        ) as add_robot,
    ):
        result = await robot_client.ensure_robot(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            params=robot_params,
        )

    assert result is True
    add_robot.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        params=robot_params,
    )
