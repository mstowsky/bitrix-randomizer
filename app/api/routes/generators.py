"""Generator management API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_portal
from app.database.database import get_db
from app.database.models import Portal
from app.schemas.generator import GeneratorResponse
from app.services.generator_management_service import GeneratorManagementService

router = APIRouter(prefix="/api/generators", tags=["generators"])

DB_DEPENDENCY = Depends(get_db)
CURRENT_PORTAL_DEPENDENCY = Depends(get_current_portal)


@router.get(
    "",
    response_model=list[GeneratorResponse],
)
async def list_generators(
    portal: Portal = CURRENT_PORTAL_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> list[GeneratorResponse]:
    """Return all active generators belonging to the current portal."""
    service = GeneratorManagementService(db)

    generators = service.list_generators(portal.id)

    return generators


@router.get(
    "/{generator_id}",
    response_model=GeneratorResponse,
)
async def get_generator(
    generator_id: UUID,
    portal: Portal = CURRENT_PORTAL_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> GeneratorResponse:
    """Return a single active generator belonging to the current portal."""
    service = GeneratorManagementService(db)

    generator = service.get_generator(
        portal_id=portal.id,
        generator_id=generator_id,
    )

    if generator is None:
        raise HTTPException(
            status_code=404,
            detail="Generator not found.",
        )

    return generator
