"""Bitrix24 CRM robot endpoints."""

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.integrations.bitrix24.client import Bitrix24APIError
from app.integrations.bitrix24.robot_payload import parse_robot_form_payload
from app.schemas.robots import Bitrix24RobotRequest
from app.services.generator_service import GeneratorService
from app.services.robot_service import (
    Bitrix24RobotService,
    InvalidRobotApplicationToken,
    InvalidRobotContext,
)

router = APIRouter()

DB_DEPENDENCY = Depends(get_db)

logger = logging.getLogger(__name__)

SENSITIVE_KEYWORDS = (
    "token",
    "secret",
    "password",
    "authorization",
    "credential",
    "api_key",
    "cookie",
)

# Temporary generator configuration for development and API testing.
# Type = 'number' or 'text'
GENERATOR_TYPE = "number"

NUMBER_FIELD = "UF_CRM_1795431961"
TEXT_FIELD = "UF_CRM_1795431973"

NUMBER_MIN_VALUE = -100
NUMBER_MAX_VALUE = 100

TEXT_LENGTH = 12
TEXT_USE_RUSSIAN = False
TEXT_USE_ENGLISH = True
TEXT_USE_DIGITS = True
TEXT_CASE = "mixed"


def redact_sensitive_values(value: Any) -> Any:
    """Recursively redact sensitive values in a payload."""
    if isinstance(value, dict):
        return {
            key: (
                "***REDACTED***"
                if any(keyword in str(key).lower() for keyword in SENSITIVE_KEYWORDS)
                else redact_sensitive_values(item)
            )
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [redact_sensitive_values(item) for item in value]

    return value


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
        logger.info(
            "Received Bitrix24 CRM robot payload: %s",
            redact_sensitive_values(payload),
        )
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
        portal = service.validate_request(robot_request)
    except InvalidRobotApplicationToken as exc:
        raise HTTPException(
            status_code=403,
            detail="Forbidden",
        ) from exc

    try:
        deal_id = service.extract_deal_id(robot_request)
        try:
            deal = await service.get_deal(
                portal=portal,
                deal_id=deal_id,
                select=["id", "title", "stageId"],
            )
        except Bitrix24APIError as exc:
            logger.exception("Failed to retrieve CRM deal from Bitrix24.")
            raise HTTPException(
                status_code=502,
                detail="Failed to retrieve CRM deal.",
            ) from exc

        try:
            custom_fields = await service.list_deal_custom_fields(
                portal=portal,
            )
        except Bitrix24APIError as exc:
            logger.exception(
                "Failed to retrieve CRM deal custom fields from Bitrix24.",
            )
            raise HTTPException(
                status_code=502,
                detail="Failed to retrieve CRM deal custom fields.",
            ) from exc

        logger.info(
            "CRM deal custom fields retrieved: %s",
            [
                {
                    "id": field.get("id"),
                    "name": field.get("name"),
                    "userTypeId": field.get("userTypeId"),
                    "editFormLabel": field.get("editFormLabel"),
                }
                for field in custom_fields
            ],
        )

        logger.info(
            "CRM deal successfully retrieved: deal_id=%s, fields=%s",
            deal.get("id"),
            list(deal.keys()),
        )
    except InvalidRobotContext as exc:
        raise HTTPException(
            status_code=422,
            detail="Invalid CRM robot document context.",
        ) from exc

    logger.info(
        "Validated CRM robot context: portal_id=%s, deal_id=%s",
        portal.id,
        deal_id,
    )

    generator = GeneratorService()

    if GENERATOR_TYPE == "number":
        target_field = NUMBER_FIELD
        generated_value = generator.generate_number(
            min_value=NUMBER_MIN_VALUE,
            max_value=NUMBER_MAX_VALUE,
        )
        logger.info(
            "Generated random number: deal_id=%s, value=%s",
            deal_id,
            generated_value,
        )

    elif GENERATOR_TYPE == "text":
        target_field = TEXT_FIELD
        generated_value = generator.generate_text(
            length=TEXT_LENGTH,
            use_russian=TEXT_USE_RUSSIAN,
            use_english=TEXT_USE_ENGLISH,
            use_digits=TEXT_USE_DIGITS,
            case=TEXT_CASE,
        )
        logger.info(
            "Generated random text: deal_id=%s, length=%s",
            deal_id,
            len(generated_value),
        )

    else:
        raise HTTPException(
            status_code=500,
            detail="Unsupported generator type.",
        )

    logger.info(
        "Generated random number: deal_id=%s, value=%s",
        deal_id,
        generated_value,
    )

    try:
        updated = await service.update_deal(
            portal=portal,
            deal_id=deal_id,
            fields={
                target_field: generated_value,
            },
        )
    except Bitrix24APIError as exc:
        logger.exception("Failed to update CRM deal in Bitrix24.")
        raise HTTPException(
            status_code=502,
            detail="Failed to update CRM deal.",
        ) from exc

    if not updated:
        logger.error(
            "Bitrix24 did not confirm CRM deal update: deal_id=%s",
            deal_id,
        )
        raise HTTPException(
            status_code=502,
            detail="Bitrix24 did not confirm CRM deal update.",
        )

    try:
        updated_deal = await service.get_deal(
            portal=portal,
            deal_id=deal_id,
            select=["id", target_field],
        )
    except Bitrix24APIError as exc:
        logger.exception("Failed to verify CRM deal update.")
        raise HTTPException(
            status_code=502,
            detail="Failed to verify CRM deal update.",
        ) from exc

    actual_value = updated_deal.get(target_field)

    if actual_value != generated_value:
        logger.error(
            "CRM deal update verification failed: deal_id=%s",
            deal_id,
        )
        raise HTTPException(
            status_code=502,
            detail="CRM deal update verification failed.",
        )

    logger.info(
        "CRM deal successfully updated and verified: deal_id=%s",
        deal_id,
    )

    return {"result": "success"}
