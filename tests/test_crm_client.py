"""Tests for the Bitrix24 CRM REST API client."""

from unittest.mock import AsyncMock

import pytest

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


@pytest.mark.asyncio
async def test_list_deal_custom_fields_success(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A successful REST 3.0 response returns normalized custom fields."""
    fields = [
        {
            "id": 101,
            "name": "UF_CRM_1234567890",
            "userTypeId": "integer",
            "editFormLabel": "Целое число",
            "isMultiple": False,
        },
        {
            "id": 102,
            "name": "UF_CRM_1234567891",
            "userTypeId": "string",
            "editFormLabel": "Строка",
            "isMultiple": True,
        },
    ]

    crm_client.rest_client.call = AsyncMock(
        return_value={
            "result": {
                "items": fields,
            },
        },
    )

    result = await crm_client.list_deal_custom_fields(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
    )

    assert result == [
        {
            "name": "UF_CRM_1234567890",
            "userTypeId": "integer",
            "editFormLabel": "Целое число",
            "multiple": False,
        },
        {
            "name": "UF_CRM_1234567891",
            "userTypeId": "string",
            "editFormLabel": "Строка",
            "multiple": True,
        },
    ]

    crm_client.rest_client.call.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        method="crm.deal.field.custom.list",
        params={
            "select": [
                "id",
                "name",
                "userTypeId",
                "editFormLabel",
                "isMultiple",
            ],
            "order": {
                "name": "asc",
            },
        },
    )


@pytest.mark.asyncio
async def test_list_deal_custom_fields_rejects_invalid_result(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A response without a result object is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": []},
    )

    with pytest.raises(ValueError, match="Invalid result"):
        await crm_client.list_deal_custom_fields(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
        )


@pytest.mark.asyncio
async def test_list_deal_custom_fields_rejects_invalid_items(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A response without a valid result list is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": {"items": "invalid"}},
    )

    with pytest.raises(ValueError, match="Invalid items"):
        await crm_client.list_deal_custom_fields(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
        )


@pytest.mark.asyncio
async def test_list_deal_custom_fields_rejects_invalid_field_item(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A custom field item must be an object."""
    crm_client.rest_client.call = AsyncMock(
        return_value={
            "result": {
                "items": [None],
            },
        },
    )

    with pytest.raises(ValueError, match="Invalid custom deal field"):
        await crm_client.list_deal_custom_fields(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
        )


@pytest.mark.asyncio
async def test_list_deal_fields_success(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A successful REST 2.0 response returns normalized deal fields."""
    fields = {
        "TITLE": {
            "type": "string",
            "title": "Название",
            "isReadOnly": False,
            "isMultiple": False,
        },
        "OPPORTUNITY": {
            "type": "double",
            "title": "Сумма",
            "isReadOnly": False,
            "isMultiple": False,
        },
        "ID": {
            "type": "integer",
            "title": "ID",
            "isReadOnly": True,
            "isMultiple": False,
        },
    }

    crm_client.rest_client.call = AsyncMock(
        return_value={"result": fields},
    )

    result = await crm_client.list_deal_fields(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
    )

    assert result == [
        {
            "name": "TITLE",
            "title": "Название",
            "type": "string",
            "editable": True,
            "multiple": False,
        },
        {
            "name": "OPPORTUNITY",
            "title": "Сумма",
            "type": "double",
            "editable": True,
            "multiple": False,
        },
        {
            "name": "ID",
            "title": "ID",
            "type": "integer",
            "editable": False,
            "multiple": False,
        },
    ]

    crm_client.rest_client.call.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        method="crm.deal.fields",
    )


@pytest.mark.asyncio
async def test_list_deal_fields_rejects_invalid_result(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A response without a result object is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": []},
    )

    with pytest.raises(ValueError, match="Invalid result"):
        await crm_client.list_deal_fields(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
        )


@pytest.mark.asyncio
async def test_list_deal_fields_rejects_invalid_field_metadata(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A deal field with invalid metadata is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={
            "result": {
                "TITLE": {
                    "type": "string",
                    "title": "Название",
                },
                "OPPORTUNITY": None,
            }
        },
    )

    with pytest.raises(ValueError, match="Invalid deal field metadata"):
        await crm_client.list_deal_fields(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
        )


@pytest.mark.asyncio
async def test_list_deal_custom_fields_rejects_invalid_field(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A custom field item that is not an object is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={
            "result": {
                "items": [
                    {
                        "name": "UF_CRM_123456",
                        "userTypeId": "string",
                        "editFormLabel": "Тестовое поле",
                        "isMultiple": False,
                    },
                    None,
                ],
            },
        },
    )

    with pytest.raises(ValueError, match="Invalid custom deal field"):
        await crm_client.list_deal_custom_fields(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
        )


@pytest.mark.asyncio
async def test_add_deal_field_value_success(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A successfully appended deal field value returns True."""
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": {"result": True}},
    )

    result = await crm_client.add_deal_field_value(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        deal_id=123,
        field_name="UF_CRM_123456",
        value="Generated value",
    )

    assert result is True
    crm_client.rest_client.call.assert_awaited_once_with(
        client_endpoint="https://example.bitrix24.com/rest/",
        access_token="access-token",
        method="crm.deal.addfieldvalue",
        params={
            "id": 123,
            "fieldName": "UF_CRM_123456",
            "value": "Generated value",
        },
    )


@pytest.mark.asyncio
async def test_add_deal_field_value_rejects_invalid_id(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A non-positive deal ID is rejected."""
    with pytest.raises(ValueError, match="Deal ID"):
        await crm_client.add_deal_field_value(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=0,
            field_name="UF_CRM_123456",
            value="Generated value",
        )


@pytest.mark.asyncio
async def test_add_deal_field_value_rejects_empty_field_name(
    crm_client: Bitrix24CRMClient,
) -> None:
    """An empty field name is rejected."""
    with pytest.raises(ValueError, match="field name"):
        await crm_client.add_deal_field_value(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=123,
            field_name="   ",
            value="Generated value",
        )


@pytest.mark.asyncio
async def test_add_deal_field_value_rejects_invalid_result(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A response without a result object is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": True},
    )

    with pytest.raises(ValueError, match="Invalid result"):
        await crm_client.add_deal_field_value(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=123,
            field_name="UF_CRM_123456",
            value="Generated value",
        )


@pytest.mark.asyncio
async def test_add_deal_field_value_rejects_invalid_status(
    crm_client: Bitrix24CRMClient,
) -> None:
    """A non-boolean add result is rejected."""
    crm_client.rest_client.call = AsyncMock(
        return_value={"result": {"item": {"id": 123}}},
    )

    with pytest.raises(ValueError, match="Invalid add status"):
        await crm_client.add_deal_field_value(
            client_endpoint="https://example.bitrix24.com/rest/",
            access_token="access-token",
            deal_id=123,
            field_name="UF_CRM_123456",
            value="Generated value",
        )
