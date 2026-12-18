"""Service for delivering generated values to Bitrix24 CRM."""

from app.core.error_logging import error_logging_service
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

    @staticmethod
    def _log_error(
        *,
        error: Exception,
        portal: object,
        deal_id: int,
        operation: str,
        rest_method: str | None = None,
        http_status: int | None = None,
        error_code: str | None = None,
    ) -> None:
        """Register a sanitized result delivery error."""
        context = {
            "portal_id": str(portal.id),
            "deal_id": deal_id,
        }

        if rest_method is not None:
            context["rest_method"] = rest_method

        if http_status is not None:
            context["http_status"] = http_status

        if error_code is not None:
            context["error_code"] = error_code

        error_logging_service.log_error(
            error=error,
            module="result_delivery",
            operation=operation,
            context=context,
        )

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
            if not exc.logged:
                self._log_error(
                    error=exc,
                    portal=portal,
                    deal_id=deal_id,
                    operation="update_deal",
                    rest_method=exc.method,
                    http_status=exc.status_code,
                    error_code=exc.error_code,
                )
                exc.logged = True

            raise ResultUpdateError("Failed to update CRM deal.") from exc

        if not updated:
            error = ResultUpdateError("Bitrix24 did not confirm CRM deal update.")
            self._log_error(
                error=error,
                portal=portal,
                deal_id=deal_id,
                operation="update_deal",
            )
            raise error

        try:
            updated_deal = await self.robot_service.get_deal(
                portal=portal,
                deal_id=deal_id,
                select=["id", target_field],
            )
        except Bitrix24APIError as exc:
            if not exc.logged:
                self._log_error(
                    error=exc,
                    portal=portal,
                    deal_id=deal_id,
                    operation="verify_deal",
                    rest_method=exc.method,
                    http_status=exc.status_code,
                    error_code=exc.error_code,
                )
                exc.logged = True

            raise ResultVerificationError(
                "Failed to verify CRM deal update."
            ) from exc

        actual_value = updated_deal.get(target_field)

        if actual_value != value:
            error = ResultVerificationError("CRM deal update verification failed.")
            self._log_error(
                error=error,
                portal=portal,
                deal_id=deal_id,
                operation="verify_deal",
            )
            raise error
