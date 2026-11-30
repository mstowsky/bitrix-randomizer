"""Pydantic schemas for Bitrix24 CRM robot requests."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Bitrix24RobotAuth(BaseModel):
    """Authorization data included in a CRM robot request."""

    model_config = ConfigDict(extra="ignore")

    domain: str | None = None
    member_id: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    application_token: str | None = None
    client_endpoint: str | None = None
    server_endpoint: str | None = None


class Bitrix24RobotRequest(BaseModel):
    """Incoming request sent by Bitrix24 to a CRM robot handler."""

    model_config = ConfigDict(extra="ignore")

    workflow_id: str
    code: str

    document_id: list[str] = Field(min_length=3, max_length=3)
    document_type: list[str] = Field(min_length=3, max_length=3)

    event_token: str
    properties: dict[str, Any] = Field(default_factory=dict)

    use_subscription: str | bool | None = None
    timeout_duration: int | None = None
    ts: int | None = None

    auth: Bitrix24RobotAuth | None = None
