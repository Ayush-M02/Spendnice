"""Receive an uploaded file without trusting its declared size (SECURITY.md §5)."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from tempfile import SpooledTemporaryFile
from typing import IO

from spendnice.core.errors import (
    ErrorCode,
    PayloadTooLargeError,
    StatementImportError,
    ValidationError,
)
from spendnice.core.limits import UPLOAD_MEMORY_BYTES, UPLOAD_SECONDS


@asynccontextmanager
async def received_file(
    chunks: AsyncIterator[bytes], *, max_bytes: int
) -> AsyncIterator[IO[bytes]]:
    """Collect a request body, counting bytes as they arrive, into a file rewound to the start.

    Small files stay in memory; the file is gone when the block ends.
    """
    with SpooledTemporaryFile(max_size=UPLOAD_MEMORY_BYTES) as file:
        size = 0
        try:
            async with asyncio.timeout(UPLOAD_SECONDS):
                async for chunk in chunks:
                    size += len(chunk)
                    if size > max_bytes:
                        raise PayloadTooLargeError("upload too large", meta={"limit": max_bytes})
                    file.write(chunk)
        except TimeoutError as exc:
            raise ValidationError("upload took too long") from exc
        if size == 0:
            raise StatementImportError("empty upload", code=ErrorCode.UNSUPPORTED_FILE)
        file.seek(0)
        yield file
