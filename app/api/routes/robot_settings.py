"""API endpoints for Bitrix24 CRM robot settings."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_portal
from app.database.database import get_db
from app.database.models import Portal
from app.integrations.bitrix24.client import Bitrix24APIError
from app.schemas.robot_settings import DealFieldOption
from app.services.robot_service import Bitrix24RobotService

router = APIRouter(
    prefix="/api/robot-settings",
    tags=["robot-settings"],
)

DB_DEPENDENCY = Depends(get_db)
CURRENT_PORTAL_DEPENDENCY = Depends(get_current_portal)


@router.get(
    "/deal-fields",
    response_model=list[DealFieldOption],
)
async def list_deal_fields(
    portal: Portal = CURRENT_PORTAL_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> list[DealFieldOption]:
    """Return editable standard and all custom deal fields."""
    service = Bitrix24RobotService(db)

    try:
        standard_fields = await service.list_deal_fields(portal)
        custom_fields = await service.list_deal_custom_fields(portal)
    except Bitrix24APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to retrieve CRM deal fields from Bitrix24.",
        ) from exc

    fields_by_name: dict[str, DealFieldOption] = {}

    # Include only editable standard fields.
    for field in standard_fields:
        if field.get("editable") is not True:
            continue

        name = field.get("name")

        if not isinstance(name, str) or not name:
            continue

        fields_by_name[name] = DealFieldOption(
            name=name,
            label=str(field.get("title") or name),
            type=field.get("type") if isinstance(field.get("type"), str) else None,
            is_custom=False,
        )

    # Include all custom fields.
    # Custom field information takes precedence over standard field information.
    # Dictionary keys prevent duplicate fields with the same system name.
    for field in custom_fields:
        name = field.get("name")

        if not isinstance(name, str) or not name:
            continue

        fields_by_name[name] = DealFieldOption(
            name=name,
            label=str(field.get("editFormLabel") or name),
            type=(field.get("userTypeId") if isinstance(field.get("userTypeId"), str) else None),
            is_custom=True,
        )

    return sorted(
        fields_by_name.values(),
        key=lambda field: field.label.casefold(),
    )
