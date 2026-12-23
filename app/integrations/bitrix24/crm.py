"""REST API client for Bitrix24 CRM deals."""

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
        """Retrieve standard and custom deal fields using REST API 3.0."""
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
            raise ValueError("Invalid items from Bitrix24 crm.deal.field.list.")

        fields: list[dict[str, object]] = []

        for field in items:
            if not isinstance(field, dict):
                raise ValueError("Invalid deal field metadata from Bitrix24.")

            name = field.get("name")

            if not isinstance(name, str) or not name:
                continue

            fields.append(
                {
                    "name": name,
                    "title": field.get("title"),
                    "type": field.get("type"),
                    "editable": field.get("editable") is True,
                    "multiple": field.get("multiple") is True,
                }
            )

        return fields

    async def update_deal(
        self,
        client_endpoint: str,
        access_token: str,
        deal_id: int,
        fields: dict[str, object],
        portal_id: str | None = None,
    ) -> bool:
        """Update selected fields of an existing deal."""
        if deal_id <= 0:
            raise ValueError("Deal ID must be greater than zero.")

        if not fields:
            raise ValueError("Deal fields are required for update.")

        response_data = await self.rest_client.call(
            client_endpoint=client_endpoint,
            access_token=access_token,
            portal_id=portal_id,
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

    async def add_deal_field_value(
        self,
        client_endpoint: str,
        access_token: str,
        deal_id: int,
        field_name: str,
        value: int | str,
        portal_id: str | None = None,
    ) -> bool:
        """Append a value to a multiple deal field."""
        if deal_id <= 0:
            raise ValueError("Deal ID must be greater than zero.")

        if not field_name.strip():
            raise ValueError("Deal field name is required.")

        response_data = await self.rest_client.call(
            client_endpoint=client_endpoint,
            access_token=access_token,
            portal_id=portal_id,
            method="crm.deal.addfieldvalue",
            params={
                "id": deal_id,
                "fieldName": field_name,
                "value": value,
            },
        )

        result = response_data.get("result")

        if not isinstance(result, dict):
            raise ValueError("Invalid result from Bitrix24 crm.deal.addfieldvalue.")

        added = result.get("result")

        if not isinstance(added, bool):
            raise ValueError("Invalid add status from Bitrix24 crm.deal.addfieldvalue.")

        return added
