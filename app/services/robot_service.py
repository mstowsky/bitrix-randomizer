"""Service for processing Bitrix24 CRM robot requests."""

import re
from hmac import compare_digest

from sqlalchemy.orm import Session

from app.core.security import decrypt_token
from app.database.models import Portal
from app.schemas.robots import Bitrix24RobotRequest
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
