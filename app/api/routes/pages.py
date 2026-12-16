"""Routes for application pages."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.services.portal_service import PortalService
from fastapi import APIRouter, Depends, HTTPException, Query
from app.robots.registry import get_robot

router = APIRouter()

DB_DEPENDENCY = Depends(get_db)

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "static" / "templates"
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "static" / "frontend"


@router.api_route(
    "/install",
    methods=["GET", "HEAD", "POST"],
    include_in_schema=False,
)
async def install_page() -> FileResponse:
    """Return the application installation page."""
    return FileResponse(TEMPLATES_DIR / "install.html")


@router.api_route(
    "/app",
    methods=["GET", "HEAD", "POST"],
    include_in_schema=False,
)
async def app_page() -> FileResponse:
    """Return the main Vue application page."""
    return FileResponse(FRONTEND_DIR / "index.html")


@router.get("/install/status", tags=["installation"])
def installation_status(
    member_id: Annotated[str, Query(min_length=1, max_length=255)],
    db: Session = DB_DEPENDENCY,
) -> dict[str, bool]:
    """Return whether the initial installation is complete."""
    portal = PortalService(db).get_by_member_id(member_id)

    return {"ready": bool(portal is not None and portal.is_active and portal.installation_ready)}

@router.api_route(
    "/robots/settings/{robot_code}",
    methods=["GET", "HEAD"],
    include_in_schema=False,
)
async def robot_settings_page(robot_code: str) -> FileResponse:
    """Return the robot settings page for a registered robot."""
    if get_robot(robot_code) is None:
        raise HTTPException(status_code=404, detail="Unknown robot.")

    return FileResponse(FRONTEND_DIR / "index.html")