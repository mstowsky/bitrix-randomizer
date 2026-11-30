"""Tests for sensitive data logging filters."""

import logging

import pytest

from app.core.logging_config import SensitiveDataFilter


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/?client_secret=secret123&client_id=app123",
        "https://example.com/?refresh_token=refresh123",
        "https://example.com/?access_token=access123",
        "https://example.com/?application_token=application123",
        "https://example.com/?custom_token=custom123",
        "https://example.com/?api_secret=secret123",
        "https://example.com/?password=password123",
        "https://example.com/?auth=auth123",
    ],
)
def test_sensitive_query_parameters_are_redacted(url: str) -> None:
    """Sensitive query parameter values must not appear in log messages."""
    log_filter = SensitiveDataFilter()

    record = logging.LogRecord(
        name="httpx",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="HTTP Request: GET %s HTTP/1.1 200 OK",
        args=(url,),
        exc_info=None,
    )

    assert log_filter.filter(record) is True

    message = record.getMessage()

    assert "***REDACTED***" in message
    assert "secret123" not in message
    assert "refresh123" not in message
    assert "access123" not in message
    assert "application123" not in message
    assert "custom123" not in message
    assert "password123" not in message
    assert "auth123" not in message


def test_non_sensitive_query_parameters_are_preserved() -> None:
    """Non-sensitive query parameters must remain visible."""
    log_filter = SensitiveDataFilter()

    record = logging.LogRecord(
        name="httpx",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="HTTP Request: GET %s HTTP/1.1 200 OK",
        args=("https://example.com/?client_id=app123&grant_type=refresh_token",),
        exc_info=None,
    )

    log_filter.filter(record)

    message = record.getMessage()

    assert "client_id=app123" in message
    assert "grant_type=refresh_token" in message
