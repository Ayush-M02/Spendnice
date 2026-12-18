"""Receive an uploaded file without trusting its declared size (SECURITY.md §5)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from tempfile import SpooledTemporaryFile
from typing import IO

from spendnice.core.errors import ErrorCode, PayloadTooLargeError, StatementImportError


@asynccontextmanager
async def received_file(
    chunks: AsyncIterator[bytes], *, max_bytes: int
) -> AsyncIterator[IO[bytes]]:
    """Collect a request body, counting bytes as they arrive, into a file rewound to the start.

    Small files stay in memory; the file is gone when the block ends.
    """
    with SpooledTemporaryFile(max_size=max_bytes) as file:
        size = 0
        async for chunk in chunks:
            size += len(chunk)
            if size > max_bytes:
                raise PayloadTooLargeError("upload too large", meta={"limit": max_bytes})
            file.write(chunk)
        if size == 0:
            raise StatementImportError("empty upload", code=ErrorCode.UNSUPPORTED_FILE)
        file.seek(0)
        yield file
