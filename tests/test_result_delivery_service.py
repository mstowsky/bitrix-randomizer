"""Tests for CRM result delivery service."""

from unittest.mock import AsyncMock, MagicMock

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
