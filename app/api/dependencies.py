"""Shared dependencies for authenticated API endpoints."""

import httpx
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import Portal
from app.integrations.bitrix24.oauth import (
    Bitrix24InstallationValidationError,
    Bitrix24OAuthClient,
    Bitrix24OAuthError,
)
from app.services.portal_service import PortalService

# Do not let HTTPBearer return its own error: handle missing credentials uniformly.
bearer_scheme = HTTPBearer(auto_error=False)
BEARER_DEPENDENCY = Depends(bearer_scheme)
MEMBER_ID_HEADER = Header(default=None, alias="X-Bitrix24-Member-Id")
DB_DEPENDENCY = Depends(get_db)


async def get_current_portal(
    credentials: HTTPAuthorizationCredentials | None = BEARER_DEPENDENCY,
    member_id: str | None = MEMBER_ID_HEADER,
    db: Session = DB_DEPENDENCY,
) -> Portal:
    """Authenticate a Bitrix24 request and return its registered portal."""

    # Both values come from BX24.getAuth(), but neither is trusted without validation.
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Bearer access token is required.",
        )

    if member_id is None or not member_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Bitrix24 member ID is required.",
        )

    member_id = member_id.strip()

    # Verify the token and the portal identifier using the fixed OAuth server URL.
    try:
        oauth_client = Bitrix24OAuthClient()
        await oauth_client.validate_installation(
            access_token=credentials.credentials,
            member_id=member_id,
        )
    except Bitrix24InstallationValidationError as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid Bitrix24 authorization.",
        ) from exc
    except Bitrix24OAuthError as exc:
        if exc.error in {"invalid_token", "invalid_grant"}:
            status_code = 401
            detail = "Invalid Bitrix24 authorization."
        elif exc.error == "PAYMENT_REQUIRED":
            status_code = 403
            detail = "The Bitrix24 application payment period has expired."
        else:
            status_code = 502
            detail = "Bitrix24 authorization service returned an unexpected error."

        raise HTTPException(status_code=status_code, detail=detail) from exc
    except httpx.HTTPStatusError as exc:
        # A rejected credential is an authentication error; other HTTP failures
        # indicate that the authorization service could not validate the request.
        if exc.response.status_code in {400, 401}:
            raise HTTPException(
                status_code=401,
                detail="Invalid Bitrix24 authorization.",
            ) from exc

        if exc.response.status_code == 403:
            raise HTTPException(
                status_code=403,
                detail="Bitrix24 authorization was rejected.",
            ) from exc

        raise HTTPException(
            status_code=502,
            detail="Bitrix24 authorization service is unavailable.",
        ) from exc
    except (httpx.RequestError, ValidationError) as exc:
        raise HTTPException(
            status_code=502,
            detail="Failed to validate Bitrix24 authorization.",
        ) from exc

    # Resolve the portal only after the OAuth server has confirmed the token.
    portal = PortalService(db).get_by_member_id(member_id)

    if portal is None:
        raise HTTPException(
            status_code=403,
            detail="Bitrix24 portal is not registered.",
        )

    if not portal.is_active:
        raise HTTPException(
            status_code=403,
            detail="Bitrix24 portal connection is inactive.",
        )

    if not portal.installation_ready:
        raise HTTPException(
            status_code=403,
            detail="Bitrix24 application installation is not complete.",
        )

    return portal
