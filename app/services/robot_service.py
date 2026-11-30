"""Service for processing Bitrix24 CRM robot requests."""

from hmac import compare_digest

from sqlalchemy.orm import Session

from app.core.security import decrypt_token
from app.schemas.robots import Bitrix24RobotRequest
from app.services.portal_service import PortalService


class InvalidRobotApplicationToken(Exception):
    """Raised when an incoming CRM robot request has an invalid token."""


class Bitrix24RobotService:
    """Validate and process incoming Bitrix24 CRM robot requests."""

    def __init__(self, db: Session) -> None:
        """Initialize the service."""
        self.portal_service = PortalService(db)

    def validate_request(self, request: Bitrix24RobotRequest) -> None:
        """Verify the application token and portal installation."""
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
