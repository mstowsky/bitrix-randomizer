"""Centralized, structured and secure application error logging."""

import json
import logging
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

SENSITIVE_KEY_PATTERN = re.compile(
    r"token|secret|password|authorization|credential|api[_-]?key|"
    r"cookie|signature|session|client[_-]?secret",
    re.IGNORECASE,
)

SENSITIVE_QUERY_PATTERN = re.compile(
    r"([?&][a-zA-Z0-9_.-]*(?:token|secret|password|auth|"
    r"authorization|signature|code|key)[a-zA-Z0-9_.-]*=)[^&\s\"'<>]+",
    re.IGNORECASE,
)

SENSITIVE_VALUE_PATTERN = re.compile(
    r"""(?i)\b(access_token|refresh_token|application_token|"""
    r"""client_secret|password|secret|api_key)"""
    r"""(\s*[:=]\s*)(?:"[^"]*"|'[^']*'|[^\s,;&]+)"""
)

AUTHORIZATION_VALUE_PATTERN = re.compile(
    r"""(?i)\bauthorization(\s*[:=]\s*)"""
    r"""(?!(?:Bearer|Basic)\s)"""
    r"""(?:"[^"]*"|'[^']*'|[^\s,;&]+)"""
)

BEARER_PATTERN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")

SAFE_CONTEXT_KEYS = frozenset(
    {
        "portal_id",
        "robot_code",
        "deal_id",
        "generator_id",
        "rest_method",
        "http_status",
        "error_code",
        "error_category",
        "error_hint",
        "event_name",
        "target_field",
        "validation",
        "generator_type",
        "robot_result_type",
    }
)


def sanitize_string(value: str) -> str:
    """Remove sensitive values from a string."""
    value = BEARER_PATTERN.sub(
        "Bearer ***REDACTED***",
        value,
    )

    value = SENSITIVE_QUERY_PATTERN.sub(
        r"\1***REDACTED***",
        value,
    )

    value = SENSITIVE_VALUE_PATTERN.sub(
        r"\1\2***REDACTED***",
        value,
    )

    value = AUTHORIZATION_VALUE_PATTERN.sub(
        lambda match: f"authorization{match.group(1)}***REDACTED***",
        value,
    )

    return value


def sanitize_data(value: Any) -> Any:
    """Recursively sanitize supported data structures."""
    if isinstance(value, Mapping):
        sanitized = {}

        for key, item in value.items():
            safe_key = str(key)

            if SENSITIVE_KEY_PATTERN.search(safe_key):
                sanitized[safe_key] = "***REDACTED***"
            else:
                sanitized[safe_key] = sanitize_data(item)

        return sanitized

    if isinstance(value, (list, tuple, set)):
        return [sanitize_data(item) for item in value]

    if isinstance(value, str):
        return sanitize_string(value)

    if isinstance(value, UUID):
        return str(value)

    if value is None or isinstance(value, (bool, int, float)):
        return value

    # Do not serialize arbitrary objects: their representations
    # may contain credentials or personal information.
    return f"<{type(value).__name__}>"


class ErrorLoggingService:
    """Single entry point for structured application error logging."""

    def __init__(
        self,
        logger: logging.Logger | None = None,
    ) -> None:
        """Initialize the service."""
        self.logger = logger or logging.getLogger("app.errors")

    def log_error(
        self,
        *,
        error: BaseException,
        module: str,
        operation: str,
        context: Mapping[str, Any] | None = None,
        level: int = logging.ERROR,
    ) -> None:
        """Register an error with sanitized diagnostic information."""
        try:
            safe_context = self._sanitize_context(context or {})

            record = {
                "timestamp": datetime.now(UTC).isoformat(),
                "level": logging.getLevelName(level),
                "module": module,
                "operation": operation,
                "error_type": type(error).__name__,
                "message": sanitize_string(str(error)),
                "context": safe_context,
            }

            self.logger.log(
                level,
                json.dumps(
                    record,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
            )

        except Exception:
            # Logging must never interrupt the main application flow.
            # Do not attempt to log this failure through another logger.
            return

    @staticmethod
    def _sanitize_context(
        context: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Keep only explicitly approved diagnostic context fields."""
        return {
            str(key): sanitize_data(value)
            for key, value in context.items()
            if key in SAFE_CONTEXT_KEYS
        }


error_logging_service = ErrorLoggingService()
