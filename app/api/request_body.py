"""Request body size validation utilities."""

from fastapi import HTTPException, Request

MAX_REQUEST_BODY_BYTES = 1024 * 1024


async def read_limited_request_body(request: Request) -> bytes:
    """Read request body while enforcing the maximum allowed size."""
    content_length = request.headers.get("content-length")

    if content_length is not None:
        if not content_length.isascii() or not content_length.isdigit():
            raise HTTPException(
                status_code=400,
                detail="Invalid Content-Length header.",
            )

        if int(content_length) > MAX_REQUEST_BODY_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Request body too large.",
            )

    body = bytearray()

    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_REQUEST_BODY_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Request body too large.",
            )

        body.extend(chunk)

    return bytes(body)
