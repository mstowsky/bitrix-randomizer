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
        deal_fields = await service.list_deal_fields(portal)
    except Bitrix24APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to retrieve CRM deal fields from Bitrix24.",
        ) from exc

    fields_by_name: dict[str, DealFieldOption] = {}

    for field in deal_fields:
        name = field.get("name")

        if not isinstance(name, str) or not name:
            continue

        is_custom = name.startswith("UF_CRM_")

        # Парные служебные поля REST 3.0 не предназначены
        # для непосредственного выбора в настройках робота.
        if is_custom and name.endswith("_data"):
            continue

        # Стандартные поля показываем только если они доступны для изменения.
        # Пользовательские поля сохраняем независимо от этого признака.
        if not is_custom and field.get("editable") is not True:
            continue

        fields_by_name[name] = DealFieldOption(
            name=name,
            label=str(field.get("title") or name),
            type=field.get("type") if isinstance(field.get("type"), str) else None,
            is_custom=is_custom,
        )

    return sorted(
        fields_by_name.values(),
        key=lambda field: field.label.casefold(),
    )
