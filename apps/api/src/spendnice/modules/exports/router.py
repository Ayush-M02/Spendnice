"""Downloads of the signed-in user's data."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from spendnice.core.audit import Client
from spendnice.core.db import DbSession
from spendnice.core.errors import ForbiddenError
from spendnice.core.rate_limit import Limit, Limiter
from spendnice.modules.auth import CurrentUser, SignedIn
from spendnice.modules.exports import service
from spendnice.modules.exports.schemas import MyDataRequest
from spendnice.modules.transactions import TransactionQuery

router = APIRouter(prefix="/exports", tags=["exports"], dependencies=[SignedIn])

EXPORTS_PER_USER = Limit("export.user", max_hits=10, window_seconds=60 * 60)


def refuse_other_sites(request: Request) -> None:
    """A download is a GET, so a link on another site could use up the person's exports."""
    if request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        raise ForbiddenError("export asked for by another site")


async def limit_exports(user: CurrentUser, limiter: Limiter) -> None:
    await limiter.hit(EXPORTS_PER_USER, str(user.id))


@router.get(
    "/transactions.csv",
    operation_id="exports_transactions_csv",
    dependencies=[Depends(refuse_other_sites), Depends(limit_exports)],
    response_class=Response,
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}}},
)
async def export_transactions_csv(
    query: Annotated[TransactionQuery, Query()],
    user: CurrentUser,
    session: DbSession,
    client: Client,
) -> Response:
    """Download the transactions matching the list's search, filters and sort, as CSV."""
    file_name, text = await service.transactions_csv(session, user.id, query, client=client)
    return Response(
        text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )


@router.post(
    "/my-data",
    operation_id="exports_my_data",
    dependencies=[Depends(limit_exports)],
    response_class=Response,
    responses={
        200: {"content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
async def export_my_data(
    body: MyDataRequest, user: CurrentUser, session: DbSession, client: Client
) -> Response:
    """Download everything Spendnice holds about you, as a ZIP of JSON and CSV."""
    file_name, archive = await service.my_data_zip(session, user, body, client=client)
    return Response(
        archive,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )
