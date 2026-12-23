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
        target_field: str,
        rest_method: str | None = None,
        http_status: int | None = None,
        error_code: str | None = None,
    ) -> None:
        """Register a sanitized result delivery error."""
        context = {
            "portal_id": str(portal.id),
            "deal_id": deal_id,
            "target_field": target_field,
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
        multiple_field_mode: str = "overwrite",
        is_multiple: bool = False,
    ) -> None:
        """Deliver a generated value and verify the saved CRM field."""
        # Append is supported only for multiple custom deal fields.
        append_value = (
            is_multiple and target_field.startswith("UF_CRM_") and multiple_field_mode == "append"
        )

        # Multiple-field overwrite must replace the entire value collection.
        update_value: int | str | list[int | str] = [value] if is_multiple else value

        if append_value:
            try:
                updated = await self.robot_service.add_deal_field_value(
                    portal=portal,
                    deal_id=deal_id,
                    field_name=target_field,
                    value=value,
                )
            except Bitrix24APIError as exc:
                if not exc.logged:
                    self._log_error(
                        error=exc,
                        portal=portal,
                        deal_id=deal_id,
                        operation="add_deal_field_value",
                        target_field=target_field,
                        rest_method=exc.method,
                        http_status=exc.status_code,
                        error_code=exc.error_code,
                    )
                    exc.logged = True

                raise ResultUpdateError("Failed to append value to CRM deal field.") from exc

            operation = "add_deal_field_value"
        else:
            try:
                updated = await self.robot_service.update_deal(
                    portal=portal,
                    deal_id=deal_id,
                    fields={
                        target_field: update_value,
                    },
                )
            except Bitrix24APIError as exc:
                if not exc.logged:
                    self._log_error(
                        error=exc,
                        portal=portal,
                        deal_id=deal_id,
                        operation="update_deal",
                        target_field=target_field,
                        rest_method=exc.method,
                        http_status=exc.status_code,
                        error_code=exc.error_code,
                    )
                    exc.logged = True

                raise ResultUpdateError("Failed to update CRM deal.") from exc

            operation = "update_deal"

        if not updated:
            error = ResultUpdateError("Bitrix24 did not confirm CRM deal field update.")
            self._log_error(
                error=error,
                portal=portal,
                deal_id=deal_id,
                operation=operation,
                target_field=target_field,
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
                    target_field=target_field,
                    rest_method=exc.method,
                    http_status=exc.status_code,
                    error_code=exc.error_code,
                )
                exc.logged = True

            raise ResultVerificationError("Failed to verify CRM deal field update.") from exc

        actual_value = updated_deal.get(target_field)

        if append_value:
            is_verified = isinstance(actual_value, list) and value in actual_value
        elif is_multiple:
            is_verified = actual_value == [value]
        else:
            is_verified = actual_value == value

        if not is_verified:
            error = ResultVerificationError("CRM deal field update verification failed.")
            self._log_error(
                error=error,
                portal=portal,
                deal_id=deal_id,
                operation="verify_deal",
                target_field=target_field,
            )
            raise error
