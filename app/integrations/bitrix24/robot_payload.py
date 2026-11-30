"""Parsing utilities for incoming Bitrix24 CRM robot requests."""

import re
from urllib.parse import parse_qsl

_KEY_PATTERN = re.compile(r"^([a-zA-Z_][a-zA-Z0-9_]*)(.*)$")
_BRACKET_PATTERN = re.compile(r"\[([^\[\]]*)\]")


def _parse_key(key: str) -> tuple[str, list[str]]:
    """Split a PHP-style form key into its root and bracket segments."""
    match = _KEY_PATTERN.fullmatch(key)
    if match is None:
        raise ValueError(f"Invalid form field name: {key}")

    root, remainder = match.groups()
    parts: list[str] = []
    position = 0

    for bracket in _BRACKET_PATTERN.finditer(remainder):
        if bracket.start() != position:
            raise ValueError(f"Invalid form field name: {key}")

        parts.append(bracket.group(1))
        position = bracket.end()

    if position != len(remainder):
        raise ValueError(f"Invalid form field name: {key}")

    return root, parts


def _new_container(next_part: str) -> dict | list:
    """Create a container matching the next key segment."""
    return [] if next_part.isdigit() else {}


def parse_robot_form_payload(body: bytes) -> dict:
    """Convert URL-encoded form fields into a nested dictionary."""
    payload: dict = {}

    for key, value in parse_qsl(
        body.decode("utf-8"),
        keep_blank_values=True,
    ):
        root, parts = _parse_key(key)

        if not parts:
            payload[root] = value
            continue

        if root not in payload:
            payload[root] = _new_container(parts[0])

        current = payload[root]

        for index, part in enumerate(parts):
            is_last = index == len(parts) - 1

            if isinstance(current, list):
                if not part.isdigit():
                    raise ValueError(f"Invalid indexed field: {key}")

                position = int(part)

                while len(current) <= position:
                    current.append(None)

                if is_last:
                    current[position] = value
                else:
                    if current[position] is None:
                        current[position] = _new_container(parts[index + 1])
                    current = current[position]

            elif isinstance(current, dict):
                if part.isdigit():
                    raise ValueError(f"Invalid nested field: {key}")

                if is_last:
                    current[part] = value
                else:
                    if part not in current:
                        current[part] = _new_container(parts[index + 1])
                    current = current[part]

            else:
                raise ValueError(f"Conflicting form fields: {key}")

    return payload
