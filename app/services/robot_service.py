"""Service for processing Bitrix24 CRM robot requests."""

import re
from hmac import compare_digest
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.security import decrypt_token
from app.database.models import Generator, Portal
from app.integrations.bitrix24.bizproc import Bitrix24BizprocClient
from app.integrations.bitrix24.crm import Bitrix24CRMClient
from app.schemas.robots import Bitrix24RobotRequest
from app.services.generator_management_service import GeneratorManagementService
from app.services.portal_service import PortalService


class InvalidRobotApplicationToken(Exception):
    """Raised when an incoming CRM robot request has an invalid token."""


class InvalidRobotContext(Exception):
    """Raised when an incoming CRM robot request has an invalid context."""


class Bitrix24RobotService:
    """Validate and process incoming Bitrix24 CRM robot requests."""

    DEAL_ID_PATTERN = re.compile(r"DEAL_([1-9]\d*)")

    def __init__(self, db: Session) -> None:
        """Initialize the service."""
        self.portal_service = PortalService(db)
        self.crm_client = Bitrix24CRMClient()
        self.generator_service = GeneratorManagementService(db)
        self.bizproc_client = Bitrix24BizprocClient()

    def validate_request(self, request: Bitrix24RobotRequest) -> Portal:
        """Verify the application token and return the installed portal."""
        auth = request.auth

        if auth is None or not auth.member_id or not auth.application_token:
            raise InvalidRobotApplicationToken

        portal = self.portal_service.get_by_member_id(auth.member_id)

        if (
            portal is None
            or not portal.is_active
            or not portal.installation_ready
            or not portal.application_token_encrypted
        ):
            raise InvalidRobotApplicationToken

        stored_token = decrypt_token(portal.application_token_encrypted)

        if not compare_digest(stored_token, auth.application_token):
            raise InvalidRobotApplicationToken

        return portal

    @classmethod
    def extract_deal_id(cls, request: Bitrix24RobotRequest) -> int:
        """Extract and validate the deal ID from the robot document context."""
        document_id = request.document_id

        if (
            len(document_id) != 3
            or document_id[:2] != ["crm", "CCrmDocumentDeal"]
            or not isinstance(document_id[2], str)
        ):
            raise InvalidRobotContext

        match = cls.DEAL_ID_PATTERN.fullmatch(document_id[2])

        if match is None:
            raise InvalidRobotContext

        return int(match.group(1))

    async def get_deal(
        self,
        portal: Portal,
        deal_id: int,
        select: list[str],
    ) -> dict[str, object]:
        """Retrieve a deal using the portal's stored OAuth credentials."""
        if not portal.client_endpoint:
            raise ValueError("Portal REST endpoint is not configured.")

        access_token = await self.portal_service.get_valid_access_token(
            portal.id,
        )

        return await self.crm_client.get_deal(
            client_endpoint=portal.client_endpoint,
            access_token=access_token,
            deal_id=deal_id,
            select=select,
        )

    async def list_deal_fields(
        self,
        portal: Portal,
    ) -> list[dict[str, object]]:
        """Retrieve standard deal fields using the portal's stored credentials."""
        if not portal.client_endpoint:
            raise ValueError("Portal REST endpoint is not configured.")

        access_token = await self.portal_service.get_valid_access_token(
            portal.id,
        )

        return await self.crm_client.list_deal_fields(
            client_endpoint=portal.client_endpoint,
            access_token=access_token,
        )

    async def list_deal_custom_fields(
        self,
        portal: Portal,
    ) -> list[dict[str, object]]:
        """Retrieve custom deal fields using the portal's stored credentials."""
        if not portal.client_endpoint:
            raise ValueError("Portal REST endpoint is not configured.")

        access_token = await self.portal_service.get_valid_access_token(
            portal.id,
        )

        return await self.crm_client.list_deal_custom_fields(
            client_endpoint=portal.client_endpoint,
            access_token=access_token,
        )

    def get_generator(
        self,
        portal: Portal,
        generator_id: UUID,
    ) -> Generator | None:
        """Get an active generator belonging to the current portal."""
        return self.generator_service.get_generator(
            portal_id=portal.id,
            generator_id=generator_id,
        )

    async def update_deal(
        self,
        portal: Portal,
        deal_id: int,
        fields: dict[str, object],
    ) -> bool:
        """Update deal fields using the portal's stored OAuth credentials."""
        if not portal.client_endpoint:
            raise ValueError("Portal REST endpoint is not configured.")

        access_token = await self.portal_service.get_valid_access_token(
            portal.id,
        )

        return await self.crm_client.update_deal(
            client_endpoint=portal.client_endpoint,
            access_token=access_token,
            deal_id=deal_id,
            fields=fields,
        )

    async def add_deal_field_value(
        self,
        portal: Portal,
        deal_id: int,
        field_name: str,
        value: int | str,
    ) -> bool:
        """Append a value to a multiple deal field."""
        if not portal.client_endpoint:
            raise ValueError("Portal REST endpoint is not configured.")

        access_token = await self.portal_service.get_valid_access_token(
            portal.id,
        )

        return await self.crm_client.add_deal_field_value(
            client_endpoint=portal.client_endpoint,
            access_token=access_token,
            deal_id=deal_id,
            field_name=field_name,
            value=value,
        )

    async def send_event(
        self,
        portal: Portal,
        event_token: str,
        return_values: dict[str, object],
        log_message: str | None = None,
    ) -> bool:
        """Return generated values to the running Bitrix24 business process."""
        if not portal.client_endpoint:
            raise ValueError("Portal REST endpoint is not configured.")

        access_token = await self.portal_service.get_valid_access_token(
            portal.id,
        )

        return await self.bizproc_client.send_event(
            client_endpoint=portal.client_endpoint,
            access_token=access_token,
            event_token=event_token,
            return_values=return_values,
            log_message=log_message,
        )
