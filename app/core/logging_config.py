"""Logging configuration and sensitive data filtering."""

import logging
import re

SENSITIVE_QUERY_PARAMETER_PATTERN = re.compile(
    r"([?&][a-zA-Z0-9_.-]*(?:token|secret|password|auth|authorization|signature|code)"
    r"[a-zA-Z0-9_.-]*=)[^&\s\"'<>]+",
    re.IGNORECASE,
)


class SensitiveDataFilter(logging.Filter):
    """Mask sensitive values in log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Redact sensitive query parameter values."""
        message = record.getMessage()

        record.msg = SENSITIVE_QUERY_PARAMETER_PATTERN.sub(
            r"\1***REDACTED***",
            message,
        )
        record.args = ()

        return True


def configure_httpx_logging() -> None:
    """Enable HTTPX logging without exposing credentials in request URLs."""
    httpx_logger = logging.getLogger("httpx")
    httpx_logger.addFilter(SensitiveDataFilter())
