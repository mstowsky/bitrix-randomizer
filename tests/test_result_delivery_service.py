"""Tests for CRM result delivery service."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.integrations.bitrix24.client import Bitrix24APIError
from app.services.result_delivery_service import (
    DealFieldResultDelivery,
    ResultUpdateError,
    ResultVerificationError,
)

TEST_DEAL_ID = 17
TEST_FIELD = "UF_CRM_1795431961"
TEST_VALUE = 42


@pytest.fixture
def delivery_context():
    """Provide a delivery service with mocked CRM operations."""
    robot_service = MagicMock()
    robot_service.add_deal_field_value = AsyncMock(return_value=True)
    robot_service.update_deal = AsyncMock(return_value=True)
    robot_service.get_deal = AsyncMock(
        return_value={
            "id": TEST_DEAL_ID,
            TEST_FIELD: TEST_VALUE,
        },
    )

    portal = MagicMock()
    portal.id = "test-portal-id"

    delivery = DealFieldResultDelivery(robot_service)

    return delivery, robot_service, portal


@pytest.mark.asyncio
async def test_deliver_updates_and_verifies_deal_field(
    delivery_context,
):
    """A generated value is saved and successfully verified."""
    delivery, robot_service, portal = delivery_context

    await delivery.deliver(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        target_field=TEST_FIELD,
        value=TEST_VALUE,
    )

    robot_service.update_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        fields={TEST_FIELD: TEST_VALUE},
    )

    robot_service.get_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        select=["id", TEST_FIELD],
    )


@pytest.mark.asyncio
async def test_deliver_raises_error_when_update_fails(
    delivery_context,
):
    """A Bitrix24 API error during update becomes a delivery error."""
    delivery, robot_service, portal = delivery_context

    robot_service.update_deal.side_effect = Bitrix24APIError(
        method="crm.item.update",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=403,
    )

    with pytest.raises(ResultUpdateError, match="Failed to update"):
        await delivery.deliver(
            portal=portal,
            deal_id=TEST_DEAL_ID,
            target_field=TEST_FIELD,
            value=TEST_VALUE,
        )

    robot_service.get_deal.assert_not_awaited()


@pytest.mark.asyncio
async def test_deliver_raises_error_when_update_is_not_confirmed(
    delivery_context,
):
    """A false update result is treated as an unsuccessful delivery."""
    delivery, robot_service, portal = delivery_context

    robot_service.update_deal.return_value = False

    with pytest.raises(ResultUpdateError, match="did not confirm"):
        await delivery.deliver(
            portal=portal,
            deal_id=TEST_DEAL_ID,
            target_field=TEST_FIELD,
            value=TEST_VALUE,
        )

    robot_service.get_deal.assert_not_awaited()


@pytest.mark.asyncio
async def test_deliver_raises_error_when_verification_fails(
    delivery_context,
):
    """A Bitrix24 API error during verification becomes a delivery error."""
    delivery, robot_service, portal = delivery_context

    robot_service.get_deal.side_effect = Bitrix24APIError(
        method="crm.item.get",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=403,
    )

    with pytest.raises(ResultVerificationError, match="Failed to verify"):
        await delivery.deliver(
            portal=portal,
            deal_id=TEST_DEAL_ID,
            target_field=TEST_FIELD,
            value=TEST_VALUE,
        )


@pytest.mark.asyncio
async def test_deliver_raises_error_when_saved_value_differs(
    delivery_context,
):
    """A delivery is rejected when the saved value differs from the generated one."""
    delivery, robot_service, portal = delivery_context

    robot_service.get_deal.return_value = {
        "id": TEST_DEAL_ID,
        TEST_FIELD: 99,
    }

    with pytest.raises(
        ResultVerificationError,
        match="verification failed",
    ):
        await delivery.deliver(
            portal=portal,
            deal_id=TEST_DEAL_ID,
            target_field=TEST_FIELD,
            value=TEST_VALUE,
        )


@pytest.mark.asyncio
async def test_deliver_logs_bitrix_update_error(
    delivery_context,
):
    """REST update errors must be logged with safe diagnostic context."""
    delivery, robot_service, portal = delivery_context

    api_error = Bitrix24APIError(
        method="crm.deal.update",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=403,
    )

    robot_service.update_deal.side_effect = api_error

    with patch("app.services.result_delivery_service.error_logging_service.log_error") as log_error:
        with pytest.raises(ResultUpdateError):
            await delivery.deliver(
                portal=portal,
                deal_id=TEST_DEAL_ID,
                target_field=TEST_FIELD,
                value=TEST_VALUE,
            )

    log_error.assert_called_once()

    kwargs = log_error.call_args.kwargs

    assert kwargs["error"] is api_error
    assert kwargs["module"] == "result_delivery"
    assert kwargs["operation"] == "update_deal"
    assert kwargs["context"] == {
        "portal_id": str(portal.id),
        "deal_id": TEST_DEAL_ID,
        "rest_method": "crm.deal.update",
        "http_status": 403,
        "error_code": "ACCESS_DENIED",
        "target_field": TEST_FIELD,
    }


@pytest.mark.asyncio
async def test_deliver_logs_unconfirmed_update(
    delivery_context,
):
    """An unconfirmed update must be logged."""
    delivery, robot_service, portal = delivery_context

    robot_service.update_deal.return_value = False

    with patch("app.services.result_delivery_service.error_logging_service.log_error") as log_error:
        with pytest.raises(ResultUpdateError):
            await delivery.deliver(
                portal=portal,
                deal_id=TEST_DEAL_ID,
                target_field=TEST_FIELD,
                value=TEST_VALUE,
            )

    log_error.assert_called_once()

    kwargs = log_error.call_args.kwargs

    assert isinstance(kwargs["error"], ResultUpdateError)
    assert kwargs["operation"] == "update_deal"
    assert kwargs["context"] == {
        "portal_id": str(portal.id),
        "deal_id": TEST_DEAL_ID,
        "target_field": TEST_FIELD,
    }


@pytest.mark.asyncio
async def test_deliver_logs_bitrix_verification_error(
    delivery_context,
):
    """REST verification errors must be logged."""
    delivery, robot_service, portal = delivery_context

    api_error = Bitrix24APIError(
        method="crm.deal.get",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=403,
    )

    robot_service.get_deal.side_effect = api_error

    with patch("app.services.result_delivery_service.error_logging_service.log_error") as log_error:
        with pytest.raises(ResultVerificationError):
            await delivery.deliver(
                portal=portal,
                deal_id=TEST_DEAL_ID,
                target_field=TEST_FIELD,
                value=TEST_VALUE,
            )

    log_error.assert_called_once()

    kwargs = log_error.call_args.kwargs

    assert kwargs["error"] is api_error
    assert kwargs["module"] == "result_delivery"
    assert kwargs["operation"] == "verify_deal"

    assert kwargs["context"] == {
        "portal_id": str(portal.id),
        "deal_id": TEST_DEAL_ID,
        "rest_method": "crm.deal.get",
        "http_status": 403,
        "error_code": "ACCESS_DENIED",
        "target_field": TEST_FIELD,
    }


@pytest.mark.asyncio
async def test_deliver_logs_value_verification_mismatch(
    delivery_context,
):
    """A saved value mismatch must be logged without exposing the value."""
    delivery, robot_service, portal = delivery_context

    robot_service.get_deal.return_value = {
        "id": TEST_DEAL_ID,
        TEST_FIELD: 99,
    }

    with patch("app.services.result_delivery_service.error_logging_service.log_error") as log_error:
        with pytest.raises(ResultVerificationError):
            await delivery.deliver(
                portal=portal,
                deal_id=TEST_DEAL_ID,
                target_field=TEST_FIELD,
                value=TEST_VALUE,
            )

    log_error.assert_called_once()

    kwargs = log_error.call_args.kwargs

    assert isinstance(kwargs["error"], ResultVerificationError)
    assert kwargs["module"] == "result_delivery"
    assert kwargs["operation"] == "verify_deal"

    assert kwargs["context"] == {
        "portal_id": str(portal.id),
        "deal_id": TEST_DEAL_ID,
        "target_field": TEST_FIELD,
    }

    assert str(TEST_VALUE) not in str(kwargs["context"])


@pytest.mark.asyncio
async def test_deliver_does_not_log_already_logged_api_error(
    delivery_context,
):
    """An API error logged by the REST client must not be logged again."""
    delivery, robot_service, portal = delivery_context

    api_error = Bitrix24APIError(
        method="crm.deal.update",
        error_code="ACCESS_DENIED",
        description="Access denied",
        status_code=403,
    )
    api_error.logged = True

    robot_service.update_deal.side_effect = api_error

    with patch("app.services.result_delivery_service.error_logging_service.log_error") as log_error:
        with pytest.raises(ResultUpdateError):
            await delivery.deliver(
                portal=portal,
                deal_id=TEST_DEAL_ID,
                target_field=TEST_FIELD,
                value=TEST_VALUE,
            )

    log_error.assert_not_called()


@pytest.mark.asyncio
async def test_multiple_field_overwrite_replaces_values_with_single_item(
    delivery_context,
):
    """Multiple-field overwrite sends a one-item list."""
    delivery, robot_service, portal = delivery_context
    robot_service.get_deal.return_value = {
        "id": TEST_DEAL_ID,
        TEST_FIELD: [TEST_VALUE],
    }

    await delivery.deliver(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        target_field=TEST_FIELD,
        value=TEST_VALUE,
        is_multiple=True,
        multiple_field_mode="overwrite",
    )

    robot_service.update_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        fields={TEST_FIELD: [TEST_VALUE]},
    )
    robot_service.add_deal_field_value.assert_not_awaited()


@pytest.mark.asyncio
async def test_multiple_field_append_adds_value_and_verifies_membership(
    delivery_context,
):
    """Append uses addfieldvalue and verifies that the value is present."""
    delivery, robot_service, portal = delivery_context
    robot_service.get_deal.return_value = {
        "id": TEST_DEAL_ID,
        TEST_FIELD: [10, TEST_VALUE, 99],
    }

    await delivery.deliver(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        target_field=TEST_FIELD,
        value=TEST_VALUE,
        is_multiple=True,
        multiple_field_mode="append",
    )

    robot_service.add_deal_field_value.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        field_name=TEST_FIELD,
        value=TEST_VALUE,
    )
    robot_service.update_deal.assert_not_awaited()


@pytest.mark.asyncio
async def test_append_mode_does_not_change_single_field_behavior(
    delivery_context,
):
    """Append mode is ignored for a single field."""
    delivery, robot_service, portal = delivery_context

    await delivery.deliver(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        target_field=TEST_FIELD,
        value=TEST_VALUE,
        is_multiple=False,
        multiple_field_mode="append",
    )

    robot_service.update_deal.assert_awaited_once_with(
        portal=portal,
        deal_id=TEST_DEAL_ID,
        fields={TEST_FIELD: TEST_VALUE},
    )
    robot_service.add_deal_field_value.assert_not_awaited()


@pytest.mark.asyncio
async def test_append_mode_rejects_missing_saved_value(
    delivery_context,
):
    """Append is unsuccessful when the generated value is absent after saving."""
    delivery, robot_service, portal = delivery_context
    robot_service.get_deal.return_value = {
        "id": TEST_DEAL_ID,
        TEST_FIELD: [10, 99],
    }

    with pytest.raises(
        ResultVerificationError,
        match="verification failed",
    ):
        await delivery.deliver(
            portal=portal,
            deal_id=TEST_DEAL_ID,
            target_field=TEST_FIELD,
            value=TEST_VALUE,
            is_multiple=True,
            multiple_field_mode="append",
        )


@pytest.mark.asyncio
async def test_append_mode_logs_bitrix_api_error(
    delivery_context,
):
    """An addfieldvalue REST error is logged with safe diagnostic context."""
    delivery, robot_service, portal = delivery_context
    api_error = Bitrix24APIError(
        method="crm.deal.addfieldvalue",
        error_code="CRM_FIELD_NOT_MULTIPLE",
        description="Field is not multiple",
        status_code=400,
    )
    robot_service.add_deal_field_value.side_effect = api_error

    with patch("app.services.result_delivery_service.error_logging_service.log_error") as log_error:
        with pytest.raises(ResultUpdateError, match="Failed to append"):
            await delivery.deliver(
                portal=portal,
                deal_id=TEST_DEAL_ID,
                target_field=TEST_FIELD,
                value=TEST_VALUE,
                is_multiple=True,
                multiple_field_mode="append",
            )

    log_error.assert_called_once()
    kwargs = log_error.call_args.kwargs

    assert kwargs["error"] is api_error
    assert kwargs["operation"] == "add_deal_field_value"
    assert kwargs["context"] == {
        "portal_id": str(portal.id),
        "deal_id": TEST_DEAL_ID,
        "rest_method": "crm.deal.addfieldvalue",
        "http_status": 400,
        "error_code": "CRM_FIELD_NOT_MULTIPLE",
        "target_field": TEST_FIELD,
    }
