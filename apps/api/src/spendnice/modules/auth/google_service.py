"""Signing in with Google: the start of the flow, and linking a Google identity to an account.

Creating an account needs a profile and preferences, so that part is in `account`.
"""

import hmac
import json
import secrets
import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from spendnice.core.audit import ClientInfo, record_audit_event
from spendnice.core.crypto import DecryptionError, KeyRing
from spendnice.core.dates import utc_now
from spendnice.core.google import GoogleIdentity, GoogleOidc, GoogleSignInError
from spendnice.core.live_sync import notify_user_changed
from spendnice.core.logging import get_logger
from spendnice.modules.auth import repository
from spendnice.modules.auth.models import TokenPurpose

log = get_logger(__name__)

_FLOW_CONTEXT = "google_sign_in"


@dataclass(frozen=True, slots=True)
class GoogleFlow:
    """Kept in a sealed cookie while the person is at Google."""

    state: str
    nonce: str
    verifier: str
    keep_signed_in: bool


def start_google_sign_in(
    google: GoogleOidc, key_ring: KeyRing, *, keep_signed_in: bool
) -> tuple[str, str]:
    """Return Google's address to send the browser to, and the sealed cookie to set."""
    flow = GoogleFlow(
        state=secrets.token_urlsafe(32),
        nonce=secrets.token_urlsafe(32),
        # 43 to 128 characters, as PKCE requires.
        verifier=secrets.token_urlsafe(64),
        keep_signed_in=keep_signed_in,
    )
    sealed = key_ring.encrypt(
        json.dumps(
            [flow.state, flow.nonce, flow.verifier, flow.keep_signed_in], separators=(",", ":")
        ),
        context=_FLOW_CONTEXT,
    )
    url = google.authorize_url(state=flow.state, nonce=flow.nonce, verifier=flow.verifier)
    return url, sealed


def read_google_flow(key_ring: KeyRing, sealed: str | None, state: str | None) -> GoogleFlow:
    """Open the cookie and check that Google sent back this browser's own `state`."""
    if sealed is None or state is None:
        raise GoogleSignInError("google flow cookie or state missing")
    try:
        state_kept, nonce, verifier, keep = json.loads(
            key_ring.decrypt(sealed, context=_FLOW_CONTEXT)
        )
    except (DecryptionError, ValueError, TypeError) as exc:
        raise GoogleSignInError("google flow cookie refused") from exc
    if not hmac.compare_digest(str(state_kept), state):
        raise GoogleSignInError("google state does not match")
    return GoogleFlow(str(state_kept), str(nonce), str(verifier), keep is True)


async def link_google_identity(
    session: AsyncSession, identity: GoogleIdentity, *, client: ClientInfo
) -> uuid.UUID | None:
    """Find the account for a Google identity, linking it if the email matches one.

    In the caller's transaction. Returns None when there is no such account yet.
    """
    user = await repository.find_user_by_google_sub(session, identity.sub)
    if user is not None:
        return user.id
    match = await repository.find_user_by_email(session, identity.email)
    if match is None:
        return None
    user = await repository.lock_user(session, match.id)
    if user is None:
        return None
    if user.email != identity.email:
        raise GoogleSignInError("email changed while signing in")
    if not identity.is_authoritative:
        # Google does not run this mailbox, so its check may be years old.
        raise GoogleSignInError("google is not authoritative for this email")
    if user.google_sub is not None:
        # The address belongs to an account linked to another Google account.
        raise GoogleSignInError("email linked to another google account")
    now = utc_now()
    if user.email_verified_at is None:
        # Whoever signed up with this address never proved they own it, and Google says this
        # person does. Shut the first one out (SECURITY.md §2).
        user.password_hash = None
        user.password_changed_at = now
        await repository.delete_sessions(session, user.id)
        await repository.void_tokens(session, user.id, list(TokenPurpose), now=now)
        # Its link was just voided, and whoever asked for it is not the owner.
        user.pending_email = None
        user.email_verified_at = now
    user.google_sub = identity.sub
    # For a verified account, a different address waiting for confirmation is unaffected.
    record_audit_event(session, "auth.google_linked", client=client, user_id=user.id)
    await notify_user_changed(session, user.id)
    log.info("auth.google_linked")
    return user.id
