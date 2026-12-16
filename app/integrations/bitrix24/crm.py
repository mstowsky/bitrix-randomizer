"""REST API 3.0 client for Bitrix24 CRM deals."""

from app.integrations.bitrix24.client import Bitrix24RESTClient


class Bitrix24CRMClient:
    """Client for reading and updating Bitrix24 CRM deals."""

    def __init__(self, timeout: float = 15.0) -> None:
        """Initialize the CRM client."""
        self.rest_client = Bitrix24RESTClient(timeout=timeout)

    async def get_deal(
        self,
        client_endpoint: str,
        access_token: str,
        deal_id: int,
        select: list[str],
    ) -> dict[str, object]:
        """Retrieve a deal and the explicitly requested fields."""
        if deal_id <= 0:
            raise ValueError("Deal ID must be greater than zero.")

        if not select:
            raise ValueError("At least one deal field must be selected.")

        response_data = await self.rest_client.call(
            client_endpoint=client_endpoint,
            access_token=access_token,
            method="crm.deal.get",
            params={
                "id": deal_id,
                "select": select,
            },
        )

        result = response_data.get("result")

        if not isinstance(result, dict):
            raise ValueError("Invalid result from Bitrix24 crm.deal.get.")

        deal = result.get("item")

        if not isinstance(deal, dict):
            raise ValueError("Invalid deal item from Bitrix24 crm.deal.get.")

        return deal

    async def list_deal_fields(
        self,
        client_endpoint: str,
        access_token: str,
    ) -> list[dict[str, object]]:
        """Retrieve standard fields configured for CRM deals."""
        response_data = await self.rest_client.call(
            client_endpoint=client_endpoint,
            access_token=access_token,
            method="crm.deal.field.list",
            params={
                "select": [
                    "name",
                    "type",
                    "title",
                    "multiple",
                    "editable",
                ],
            },
        )

        result = response_data.get("result")

        if not isinstance(result, dict):
            raise ValueError("Invalid result from Bitrix24 crm.deal.field.list.")

        items = result.get("items")

        if not isinstance(items, list):
            raise ValueError("Invalid deal fields list from Bitrix24.")

        if not all(isinstance(item, dict) for item in items):
            raise ValueError("Invalid deal field item from Bitrix24.")

        return items

    async def list_deal_custom_fields(
        self,
        client_endpoint: str,
        access_token: str,
    ) -> list[dict[str, object]]:
        """Retrieve custom fields configured for CRM deals."""
        response_data = await self.rest_client.call(
            client_endpoint=client_endpoint,
            access_token=access_token,
            method="crm.deal.field.custom.list",
            params={
                "select": [
                    "id",
                    "name",
                    "userTypeId",
                    "editFormLabel",
                ],
                "order": {
                    "name": "asc",
                },
            },
        )

        result = response_data.get("result")

        if not isinstance(result, dict):
            raise ValueError("Invalid result from Bitrix24 crm.deal.field.custom.list.")

        items = result.get("items")

        if not isinstance(items, list):
            raise ValueError("Invalid custom fields list from Bitrix24.")

        if not all(isinstance(item, dict) for item in items):
            raise ValueError("Invalid custom field item from Bitrix24.")

        return items

    async def update_deal(
        self,
        client_endpoint: str,
        access_token: str,
        deal_id: int,
        fields: dict[str, object],
    ) -> bool:
        """Update selected fields of an existing deal."""
        if deal_id <= 0:
            raise ValueError("Deal ID must be greater than zero.")

        if not fields:
            raise ValueError("Deal fields are required for update.")

        response_data = await self.rest_client.call(
            client_endpoint=client_endpoint,
            access_token=access_token,
            method="crm.deal.update",
            params={
                "id": deal_id,
                "fields": fields,
            },
        )

        result = response_data.get("result")

        if not isinstance(result, dict):
            raise ValueError("Invalid result from Bitrix24 crm.deal.update.")

        updated = result.get("result")

        if not isinstance(updated, bool):
            raise ValueError("Invalid update status from Bitrix24 crm.deal.update.")

        return updated
