"""Bitrix24 CRM robot endpoints."""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.error_logging import error_logging_service
from app.database.database import get_db
from app.integrations.bitrix24.client import Bitrix24APIError
from app.integrations.bitrix24.robot_payload import parse_robot_form_payload
from app.robots.registry import get_robot
from app.schemas.generator import NumberConfig, TextConfig
from app.schemas.robots import Bitrix24RobotRequest
from app.services.result_delivery_service import (
    DealFieldResultDelivery,
    ResultDeliveryError,
)
from app.services.robot_service import (
    Bitrix24RobotService,
    InvalidRobotApplicationToken,
    InvalidRobotContext,
)

router = APIRouter()

DB_DEPENDENCY = Depends(get_db)

logger = logging.getLogger(__name__)


@router.post("/robots/bitrix24", tags=["robots"])
async def handle_bitrix24_robot(
    request: Request,
    db: Session = DB_DEPENDENCY,
) -> dict[str, str]:
    """Validate and process an incoming typed Bitrix24 CRM robot request."""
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
            "Received Bitrix24 CRM robot request.",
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

    robot = get_robot(robot_request.code)

    if robot is None:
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

    if not robot_request.event_token.strip():
        raise HTTPException(
            status_code=422,
            detail="Event token is required.",
        )

    service = Bitrix24RobotService(db)

    try:
        portal = service.validate_request(robot_request)
        generator_id_value = robot_request.properties.get("generator_id")
        target_field = robot_request.properties.get("target_field")

        if not isinstance(generator_id_value, str) or not generator_id_value:
            raise HTTPException(
                status_code=422,
                detail="Generator ID is required.",
            )

        if not isinstance(target_field, str) or not target_field.strip():
            raise HTTPException(
                status_code=422,
                detail="Target field is required.",
            )

        try:
            generator_id = UUID(generator_id_value)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail="Invalid generator ID.",
            ) from exc

        generator = service.get_generator(
            portal=portal,
            generator_id=generator_id,
        )

        if generator is None:
            error_message = (
                "Ошибка: выбранный генератор был удалён или больше недоступен. "
                "Откройте настройки робота и выберите другой генератор."
            )

            error_logging_service.log_error(
                error=LookupError("Configured generator was deleted or is no longer available."),
                module="robots",
                operation="validate_generator_exists",
                context={
                    "portal_id": portal.id,
                    "robot_code": robot.code,
                    "generator_id": generator_id,
                },
            )

            try:
                event_accepted = await service.send_event(
                    portal=portal,
                    event_token=robot_request.event_token,
                    return_values={},
                    log_message=error_message,
                )

                if not event_accepted:
                    error_logging_service.log_error(
                        error=ValueError("Bitrix24 did not accept robot error notification."),
                        module="robots",
                        operation="notify_missing_generator",
                        context={
                            "portal_id": portal.id,
                            "robot_code": robot.code,
                            "generator_id": generator_id,
                        },
                    )

            except Exception as exc:
                if not isinstance(exc, Bitrix24APIError) or not exc.logged:
                    error_logging_service.log_error(
                        error=exc,
                        module="robots",
                        operation="notify_missing_generator",
                        context={
                            "portal_id": portal.id,
                            "robot_code": robot.code,
                            "generator_id": generator_id,
                        },
                    )

                    if isinstance(exc, Bitrix24APIError):
                        exc.logged = True

            raise HTTPException(
                status_code=404,
                detail=(
                    "Выбранный генератор был удалён или больше недоступен. "
                    "Откройте настройки робота и выберите другой генератор."
                ),
            )

        if generator.type != robot.handler.result_type:
            error_logging_service.log_error(
                error=ValueError(
                    "Generator type does not match robot type: "
                    f"generator_type={generator.type}, "
                    f"robot_result_type={robot.handler.result_type}"
                ),
                module="robots",
                operation="validate_generator_type",
                context={
                    "portal_id": portal.id,
                    "robot_code": robot.code,
                    "generator_id": generator.id,
                    "generator_type": generator.type,
                    "robot_result_type": robot.handler.result_type,
                },
            )

            raise HTTPException(
                status_code=422,
                detail="Generator type does not match robot type.",
            )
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
            if not exc.logged:
                error_logging_service.log_error(
                    error=exc,
                    module="robots",
                    operation="retrieve_deal",
                    context={
                        "portal_id": portal.id,
                        "robot_code": robot.code,
                        "deal_id": deal_id,
                        "rest_method": exc.method,
                        "http_status": exc.status_code,
                        "error_code": exc.error_code,
                    },
                )
                exc.logged = True
            raise HTTPException(
                status_code=502,
                detail="Failed to retrieve CRM deal.",
            ) from exc

        try:
            deal_fields = await service.list_deal_fields(
                portal=portal,
            )
        except Bitrix24APIError as exc:
            if not exc.logged:
                error_logging_service.log_error(
                    error=exc,
                    module="robots",
                    operation="retrieve_deal_fields",
                    context={
                        "portal_id": portal.id,
                        "robot_code": robot.code,
                        "rest_method": exc.method,
                        "http_status": exc.status_code,
                        "error_code": exc.error_code,
                    },
                )
                exc.logged = True
            raise HTTPException(
                status_code=502,
                detail="Failed to retrieve CRM deal fields.",
            ) from exc

        logger.info(
            "CRM deal fields retrieved: %s",
            [
                {
                    "name": field.get("name"),
                    "title": field.get("title"),
                    "type": field.get("type"),
                    "multiple": field.get("multiple"),
                }
                for field in deal_fields
            ],
        )

        logger.info(
            "CRM deal successfully retrieved: deal_id=%s, fields=%s",
            deal.get("id"),
            list(deal.keys()),
        )

        multiple_field_mode = robot_request.properties.get(
            "multiple_field_mode",
            "overwrite",
        )

        if multiple_field_mode not in {"overwrite", "append"}:
            raise HTTPException(
                status_code=422,
                detail="Invalid multiple field mode.",
            )

        target_field_metadata = next(
            (field for field in deal_fields if field.get("name") == target_field),
            None,
        )

        if target_field_metadata is None:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Выбранное поле сделки больше не существует. "
                    "Откройте настройки робота и выберите другое поле."
                ),
            )

        if target_field_metadata.get("editable") is not True:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Выбранное поле сделки недоступно для редактирования. Выберите другое поле."
                ),
            )

        is_multiple = target_field_metadata.get("multiple") is True

    except InvalidRobotContext as exc:
        raise HTTPException(
            status_code=422,
            detail="Invalid CRM robot document context.",
        ) from exc

    logger.info(
        "Validated CRM robot context: portal_id=%s, deal_id=%s, robot_code=%s",
        portal.id,
        deal_id,
        robot.code,
    )

    try:
        if generator.type == "number":
            config = NumberConfig.model_validate(generator.config)
        elif generator.type == "text":
            config = TextConfig.model_validate(generator.config)
        else:
            raise HTTPException(
                status_code=422,
                detail="Unsupported generator type.",
            )

        generated_value = robot.handler.generate(config)

    except ValidationError as exc:
        error_logging_service.log_error(
            error=exc,
            module="robots",
            operation="validate_generator_config",
            context={
                "portal_id": portal.id,
                "robot_code": robot.code,
                "deal_id": deal_id,
                "generator_id": generator.id,
            },
        )
        raise HTTPException(
            status_code=500,
            detail="Invalid saved generator configuration.",
        ) from exc

    except HTTPException:
        raise

    expected_types = {
        "number": int,
        "text": str,
    }

    expected_type = expected_types.get(robot.handler.result_type)

    if expected_type is None:
        error_logging_service.log_error(
            error=ValueError(f"Unsupported robot result type: {robot.handler.result_type}"),
            module="robots",
            operation="validate_result_type",
            context={
                "portal_id": portal.id,
                "robot_code": robot.code,
                "deal_id": deal_id,
            },
        )
        raise HTTPException(
            status_code=500,
            detail="Unsupported robot result type.",
        )

    if type(generated_value) is not expected_type:
        error_logging_service.log_error(
            error=TypeError(
                f"Expected {expected_type.__name__}, received {type(generated_value).__name__}"
            ),
            module="robots",
            operation="validate_generated_value",
            context={
                "portal_id": portal.id,
                "robot_code": robot.code,
                "deal_id": deal_id,
            },
        )
        raise HTTPException(
            status_code=500,
            detail="Robot generated a value with an invalid type.",
        )

    delivery = DealFieldResultDelivery(service)

    # Track each delivery channel independently.
    event_delivery_error: Exception | None = None

    # Channel 1: save the generated value to the selected CRM deal field.
    try:
        await delivery.deliver(
            portal=portal,
            deal_id=deal_id,
            target_field=target_field,
            value=generated_value,
            multiple_field_mode=multiple_field_mode,
            is_multiple=is_multiple,
        )
    except Exception as exc:
        # Expected delivery errors are already logged by DealFieldResultDelivery.
        # Log unexpected errors here to avoid losing them.
        if not isinstance(exc, ResultDeliveryError):
            if not isinstance(exc, Bitrix24APIError) or not exc.logged:
                error_logging_service.log_error(
                    error=exc,
                    module="robots",
                    operation="deliver_result_to_crm_field",
                    context={
                        "portal_id": str(portal.id),
                        "robot_code": robot.code,
                        "deal_id": deal_id,
                        "target_field": target_field,
                    },
                )

                if isinstance(exc, Bitrix24APIError):
                    exc.logged = True

    # Channel 2: return the same generated value to the business process.
    # This attempt is performed even if CRM field delivery has failed.
    try:
        event_accepted = await service.send_event(
            portal=portal,
            event_token=robot_request.event_token,
            return_values={
                "generated_value": generated_value,
            },
            log_message="Генератор успешно выполнил работу.",
        )

        if not event_accepted:
            raise ValueError(
                "Bitrix24 did not accept generated output values.",
            )

    except Exception as exc:
        event_delivery_error = exc

        if not isinstance(exc, Bitrix24APIError) or not exc.logged:
            error_logging_service.log_error(
                error=exc,
                module="robots",
                operation="return_result_to_business_process",
                context={
                    "portal_id": str(portal.id),
                    "robot_code": robot.code,
                    "deal_id": deal_id,
                },
            )

            if isinstance(exc, Bitrix24APIError):
                exc.logged = True

    # Failure to save the generated value to a CRM field
    # does not mean that the robot execution itself has failed.
    # The error has already been registered in the universal error log.

    # Failure to return the output value to the business process
    # is still an execution error.
    if event_delivery_error is not None:
        raise HTTPException(
            status_code=502,
            detail="Failed to return result to business process.",
        )

    return {"result": "success"}
