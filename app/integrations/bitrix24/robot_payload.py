"""Parsing utilities for incoming Bitrix24 CRM robot requests."""

import re
from urllib.parse import parse_qsl

_FIELD_PATTERN = re.compile(r"^([a-zA-Z_][a-zA-Z0-9_]*)(.*)$")
_BRACKET_PATTERN = re.compile(r"\[([^\]]*)\]")


def parse_robot_form_payload(body: bytes) -> dict:
    """Convert URL-encoded CRM robot fields into a nested dictionary."""
    decoded_body = body.decode("utf-8")
    form_data = parse_qsl(decoded_body, keep_blank_values=True)

    payload: dict = {}

    for key, value in form_data:
        match = _FIELD_PATTERN.fullmatch(key)

        if not match:
            payload[key] = value
            continue

        root, remainder = match.groups()
        parts = _BRACKET_PATTERN.findall(remainder)

        if not parts:
            payload[root] = value
            continue

        current = payload.setdefault(root, {})

        for index, part in enumerate(parts):
            is_last = index == len(parts) - 1

            if part.isdigit():
                position = int(part)

                if not isinstance(current, list):
                    raise ValueError(f"Invalid indexed field: {key}")

                while len(current) <= position:
                    current.append(None)

                if is_last:
                    current[position] = value
                else:
                    if current[position] is None:
                        current[position] = {}
                    current = current[position]

            else:
                if not isinstance(current, dict):
                    raise ValueError(f"Invalid nested field: {key}")

                if is_last:
                    current[part] = value
                else:
                    current = current.setdefault(
                        part,
                        [] if parts[index + 1].isdigit() else {},
                    )

    return payload
