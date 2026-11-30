"""Bitrix24 CRM robot endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.integrations.bitrix24.robot_payload import parse_robot_form_payload
from app.schemas.robots import Bitrix24RobotRequest
from app.services.robot_service import (
    Bitrix24RobotService,
    InvalidRobotApplicationToken,
)

router = APIRouter()

DB_DEPENDENCY = Depends(get_db)


@router.post("/robots/bitrix24", tags=["robots"])
async def handle_bitrix24_robot(
    request: Request,
    db: Session = DB_DEPENDENCY,
) -> dict[str, str]:
    """Validate an incoming Bitrix24 CRM robot request."""
    content_type = request.headers.get("content-type", "")
    media_type = content_type.split(";", maxsplit=1)[0].strip().lower()

    if media_type != "application/x-www-form-urlencoded":
        raise HTTPException(
            status_code=415,
            detail="Unsupported robot request content type.",
        )

    try:
        payload = parse_robot_form_payload(await request.body())
    except (UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid robot request body.",
        ) from exc

    try:
        robot_request = Bitrix24RobotRequest.model_validate(payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail="Invalid Bitrix24 robot payload.",
        ) from exc

    if robot_request.code != "bitrix_randomizer":
        raise HTTPException(
            status_code=404,
            detail="Unknown robot.",
        )

    if robot_request.document_type != [
        "crm",
        "CCrmDocumentDeal",
        "DEAL",
    ]:
        raise HTTPException(
            status_code=422,
            detail="Unsupported CRM document type.",
        )

    service = Bitrix24RobotService(db)

    try:
        service.validate_request(robot_request)
    except InvalidRobotApplicationToken as exc:
        raise HTTPException(
            status_code=403,
            detail="Forbidden",
        ) from exc

    # Execution logic will be implemented in the next step.
    raise HTTPException(
        status_code=501,
        detail="Robot execution is not implemented yet.",
    )
