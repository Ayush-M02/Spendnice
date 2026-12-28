"""Private object storage. There are no public URLs, only short-lived signed ones."""

from collections.abc import AsyncIterator, Iterator
from contextlib import AsyncExitStack, asynccontextmanager, contextmanager
from typing import IO, TYPE_CHECKING, Annotated, Self
from urllib.parse import quote

import aioboto3
from aiobotocore.config import AioConfig
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, Request

from spendnice.core.config import Settings
from spendnice.core.errors import ExternalServiceError
from spendnice.core.limits import SIGNED_URL_TTL_SECONDS
from spendnice.core.logging import get_logger

if TYPE_CHECKING:
    from types_aiobotocore_s3 import S3Client
    from types_aiobotocore_s3.type_defs import ObjectIdentifierTypeDef

log = get_logger(__name__)

_CHUNK_BYTES = 64 * 1024


class Storage:
    """One bucket. Open it once per process with `Storage.connect`."""

    def __init__(self, bucket: str, client: "S3Client", signing_client: "S3Client") -> None:
        self._bucket = bucket
        self._client = client
        self._signing_client = signing_client

    @classmethod
    @asynccontextmanager
    async def connect(cls, settings: Settings) -> AsyncIterator[Self]:
        """Open clients for the lifetime of the block. No request is made until first use."""
        session = aioboto3.Session(
            aws_access_key_id=settings.s3_access_key_id.get_secret_value(),
            aws_secret_access_key=settings.s3_secret_access_key.get_secret_value(),
            region_name=settings.s3_region,
        )
        config = AioConfig(
            signature_version="s3v4",
            connect_timeout=5,
            read_timeout=30,
            retries={"mode": "standard", "max_attempts": 3},
            # MinIO has no bucket subdomains; AWS works out the style itself.
            s3={"addressing_style": "path" if settings.s3_endpoint_url else "auto"},
        )
        async with AsyncExitStack() as stack:
            client = await stack.enter_async_context(
                session.client("s3", endpoint_url=settings.s3_endpoint_url, config=config)
            )
            signing_client = client
            if settings.s3_public_endpoint_url is not None:
                signing_client = await stack.enter_async_context(
                    session.client(
                        "s3", endpoint_url=settings.s3_public_endpoint_url, config=config
                    )
                )
            yield cls(settings.s3_bucket, client, signing_client)

    async def put_private(self, key: str, file: IO[bytes], *, content_type: str) -> None:
        """Store a file, encrypted at rest."""
        with _translate_errors("put"):
            await self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=file,
                ContentType=content_type,
                ServerSideEncryption="AES256",
            )

    async def open_stream(self, key: str) -> AsyncIterator[bytes]:
        """Yield an object's bytes in chunks."""
        with _translate_errors("get"):
            response = await self._client.get_object(Bucket=self._bucket, Key=key)
            body = response["Body"]
            async with body:
                async for chunk in body.iter_chunks(_CHUNK_BYTES):
                    yield chunk

    async def delete(self, key: str) -> None:
        """Delete an object. Deleting one that is already gone succeeds."""
        with _translate_errors("delete"):
            await self._client.delete_object(Bucket=self._bucket, Key=key)

    async def delete_prefix(self, prefix: str) -> int:
        """Delete every object whose key starts with `prefix`, and return how many went.

        Needs permission to list the bucket. Raises if any object stays, so a job can retry.
        """
        if not prefix.endswith("/"):
            # "attachments/1" would also match "attachments/12...".
            raise ValueError("a prefix must end with /")
        deleted = 0
        with _translate_errors("delete_prefix"):
            paginator = self._client.get_paginator("list_objects_v2")
            async for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                keys: list[ObjectIdentifierTypeDef] = [
                    {"Key": item["Key"]} for item in page.get("Contents", [])
                ]
                if not keys:
                    continue
                # A page holds at most 1,000 keys, the most one request may delete.
                response = await self._client.delete_objects(
                    Bucket=self._bucket, Delete={"Objects": keys, "Quiet": True}
                )
                if response.get("Errors"):
                    raise ExternalServiceError("storage delete_prefix left objects")
                deleted += len(keys)
        return deleted

    async def signed_get_url(self, key: str, *, file_name: str, content_type: str) -> str:
        """Return a URL that downloads the object as an attachment and expires in a minute."""
        with _translate_errors("sign"):
            return await self._signing_client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": self._bucket,
                    "Key": key,
                    "ResponseContentDisposition": (
                        f"attachment; filename*=UTF-8''{quote(file_name, safe='')}"
                    ),
                    "ResponseContentType": content_type,
                },
                ExpiresIn=SIGNED_URL_TTL_SECONDS,
            )


async def delete_unused(storage: Storage, key: str | None, *, event: str) -> None:
    """Delete a file nothing points at any more, after the commit that let it go.

    Best effort: a failure only leaves an unused private file, so it is logged as `event`.
    """
    if key is None:
        return
    try:
        await storage.delete(key)
    except ExternalServiceError:
        log.error(event)


def get_storage(request: Request) -> Storage:
    storage: Storage = request.app.state.storage
    return storage


Store = Annotated[Storage, Depends(get_storage)]


@contextmanager
def _translate_errors(operation: str) -> Iterator[None]:
    try:
        yield
    except (BotoCoreError, ClientError) as exc:
        raise ExternalServiceError(f"storage {operation} failed") from exc
