"""Tests for the Bitrix24 CRM REST API client."""

from unittest.mock import AsyncMock

import pytest

from app.integrations.bitrix24.client import Bitrix24APIVersion
from app.integrations.bitrix24.crm import Bitrix24CRMClient


@pytest.fixture
def crm_client() -> Bitrix24CRMClient:
    """Provide a CRM API client."""
    return Bitrix24CRMClient()


@pytest.mark.asyncio
async def test_get_deal_success(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A successfully retrieved deal is returned from result.item."""
    deal = {
        "id": 123,
        "title": "Test deal",
        "stageId": "NEW",
        "UF_CRM_123456": "Existing value",
    }
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": {"item": deal}},
    )

    result = await crm_client.get_deal(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        deal_id=123,
        select=["id", "title", "stageId", "UF_CRM_123456"],
    )

    assert result == deal
    crm_client.rest_client.call.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        method="crm.deal.get",
        version=Bitrix24APIVersion.V3,
        params={
            "id": 123,
            "select": ["id", "title", "stageId", "UF_CRM_123456"],
        },
    )


@pytest.mark.asyncio
async def test_get_deal_rejects_invalid_id(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A non-positive deal ID is rejected."""
    with pytest.raises(ValueError, match="Deal ID"):
        await crm_client.get_deal(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=0,
            select=["id"],
        )


@pytest.mark.asyncio
async def test_get_deal_rejects_empty_select(
    crm_client: Bitrix24CRMClient,
) -> None:
    """An empty field selection is rejected."""
    with pytest.raises(ValueError, match="field must be selected"):
        await crm_client.get_deal(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=123,
            select=[],
        )


@pytest.mark.asyncio
async def test_get_deal_rejects_invalid_result(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A response without a result object is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": "unexpected"},
    )

    with pytest.raises(ValueError, match="Invalid result"):
        await crm_client.get_deal(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=123,
            select=["id"],
        )


@pytest.mark.asyncio
async def test_get_deal_rejects_missing_item(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A response without a deal item is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": {}},
    )

    with pytest.raises(ValueError, match="Invalid deal item"):
        await crm_client.get_deal(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=123,
            select=["id"],
        )


@pytest.mark.asyncio
async def test_update_deal_success(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A successfully updated deal returns True."""
    fields = {
        "title": "Updated deal",
        "UF_CRM_123456": "Generated value",
    }
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": {"result": True}},
    )

    result = await crm_client.update_deal(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        deal_id=123,
        fields=fields,
    )

    assert result is True
    crm_client.rest_client.call.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        method="crm.deal.update",
        version=Bitrix24APIVersion.V3,
        params={
            "id": 123,
            "fields": fields,
        },
    )


@pytest.mark.asyncio
async def test_update_deal_rejects_invalid_id(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A non-positive deal ID is rejected."""
    with pytest.raises(ValueError, match="Deal ID"):
        await crm_client.update_deal(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=-1,
            fields={"title": "Updated deal"},
        )


@pytest.mark.asyncio
async def test_update_deal_rejects_empty_fields(
    crm_client: Bitrix24CRMClient,
) -> None:
    """An empty update field set is rejected."""
    with pytest.raises(ValueError, match="fields are required"):
        await crm_client.update_deal(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=123,
            fields={},
        )


@pytest.mark.asyncio
async def test_update_deal_rejects_invalid_result(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A non-boolean update result is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": {"item": {"id": 123}}},
    )

    with pytest.raises(ValueError, match="Invalid update status"):
        await crm_client.update_deal(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=123,
            fields={"title": "Updated deal"},
        )
