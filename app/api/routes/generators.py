"""Generator management API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_portal
from app.database.database import get_db
from app.database.models import Portal
from app.schemas.generator import (
    GeneratorCreate,
    GeneratorPreviewRequest,
    GeneratorPreviewResponse,
    GeneratorResponse,
    GeneratorUpdate,
)
from app.services.generator_management_service import (
    DuplicateGeneratorNameError,
    GeneratorManagementService,
)
from app.services.generator_service import GeneratorService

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

    return service.list_generators(portal.id)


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
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generator not found.",
        )

    return generator


@router.post(
    "",
    response_model=GeneratorResponse,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "",
    response_model=GeneratorResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_generator(
    data: GeneratorCreate,
    portal: Portal = CURRENT_PORTAL_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> GeneratorResponse:
    """Create a generator for the current portal."""
    service = GeneratorManagementService(db)

    try:
        generator = service.create_generator(
            portal_id=portal.id,
            data=data,
        )
    except DuplicateGeneratorNameError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return generator


@router.patch(
    "/{generator_id}",
    response_model=GeneratorResponse,
)
async def update_generator(
    generator_id: UUID,
    data: GeneratorUpdate,
    portal: Portal = CURRENT_PORTAL_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> GeneratorResponse:
    """Update a generator belonging to the current portal."""
    service = GeneratorManagementService(db)

    try:
        generator = service.update_generator(
            portal_id=portal.id,
            generator_id=generator_id,
            data=data,
        )
    except DuplicateGeneratorNameError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if generator is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generator not found.",
        )

    return generator


@router.post(
    "/{generator_id}/copy",
    response_model=GeneratorResponse,
    status_code=status.HTTP_201_CREATED,
)
async def copy_generator(
    generator_id: UUID,
    portal: Portal = CURRENT_PORTAL_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> GeneratorResponse:
    """Copy a generator belonging to the current portal."""
    service = GeneratorManagementService(db)

    try:
        generator = service.copy_generator(
            portal_id=portal.id,
            generator_id=generator_id,
        )
    except DuplicateGeneratorNameError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if generator is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generator not found.",
        )

    return generator


@router.delete(
    "/{generator_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_generator(
    generator_id: UUID,
    portal: Portal = CURRENT_PORTAL_DEPENDENCY,
    db: Session = DB_DEPENDENCY,
) -> Response:
    """Soft-delete a generator belonging to the current portal."""
    service = GeneratorManagementService(db)

    deleted = service.delete_generator(
        portal_id=portal.id,
        generator_id=generator_id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generator not found.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/preview",
    response_model=GeneratorPreviewResponse,
)
async def preview_generator(
    data: GeneratorPreviewRequest,
    portal: Portal = CURRENT_PORTAL_DEPENDENCY,
) -> GeneratorPreviewResponse:
    """Generate a preview value without saving a generator."""
    if data.type == "number":
        config = data.config

        result = GeneratorService.generate_number(
            min_value=config.min_value,
            max_value=config.max_value,
        )
    else:
        config = data.config

        result = GeneratorService.generate_text(
            length=config.length,
            use_russian=config.use_russian,
            use_english=config.use_english,
            use_digits=config.use_digits,
            use_special_chars=config.use_special_chars,
            use_uppercase=config.use_uppercase,
            use_lowercase=config.use_lowercase,
            allow_spaces=config.allow_spaces,
        )

    return GeneratorPreviewResponse(result=result)
