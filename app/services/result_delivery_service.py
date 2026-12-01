"""Service for delivering generated values to Bitrix24 CRM."""

from app.integrations.bitrix24.client import Bitrix24APIError
from app.services.robot_service import Bitrix24RobotService


class ResultDeliveryError(Exception):
    """Base exception for result delivery failures."""


class ResultUpdateError(ResultDeliveryError):
    """Raised when a CRM field update fails or is not confirmed."""


class ResultVerificationError(ResultDeliveryError):
    """Raised when the saved CRM field value cannot be verified."""


class DealFieldResultDelivery:
    """Deliver generated values to CRM deal fields."""

    def __init__(self, robot_service: Bitrix24RobotService) -> None:
        """Initialize the delivery service."""
        self.robot_service = robot_service

    async def deliver(
        self,
        *,
        portal: object,
        deal_id: int,
        target_field: str,
        value: int | str,
    ) -> None:
        """Update a deal field and verify the saved value."""
        try:
            updated = await self.robot_service.update_deal(
                portal=portal,
                deal_id=deal_id,
                fields={
                    target_field: value,
                },
            )
        except Bitrix24APIError as exc:
            raise ResultUpdateError("Failed to update CRM deal.") from exc

        if not updated:
            raise ResultUpdateError("Bitrix24 did not confirm CRM deal update.")

        try:
            updated_deal = await self.robot_service.get_deal(
                portal=portal,
                deal_id=deal_id,
                select=["id", target_field],
            )
        except Bitrix24APIError as exc:
            raise ResultVerificationError("Failed to verify CRM deal update.") from exc

        actual_value = updated_deal.get(target_field)

        if actual_value != value:
            raise ResultVerificationError("CRM deal update verification failed.")
