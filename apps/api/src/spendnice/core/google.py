"""Google sign-in with OpenID Connect: the authorisation code flow with PKCE.

Only this module talks to Google. It checks the ID token itself: Google's signature, the
issuer, this app as the audience, the expiry and the nonce from the start of the flow.
"""

import base64
import hashlib
import time
from dataclasses import dataclass
from typing import Annotated, Final
from urllib.parse import urlencode

import httpx
from fastapi import Depends, Request
from joserfc import jwt
from joserfc.errors import InvalidKeyIdError, JoseError
from joserfc.jwk import KeySet
from joserfc.jwt import JWTClaimsRegistry
from pydantic import SecretStr, TypeAdapter
from pydantic import ValidationError as PydanticValidationError

from spendnice.core.errors import AppError, ErrorCode, NotFoundError
from spendnice.core.logging import get_logger
from spendnice.core.urls import API_PREFIX
from spendnice.core.validators import Email

log = get_logger(__name__)

_EMAIL: TypeAdapter[str] = TypeAdapter(Email)

AUTHORIZE_URL: Final = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL: Final = "https://oauth2.googleapis.com/token"  # noqa: S105 (a URL, not a secret)
CERTS_URL: Final = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS: Final = ["https://accounts.google.com", "accounts.google.com"]
CALLBACK_PATH: Final = f"{API_PREFIX}/auth/google/callback"
TIMEOUT_SECONDS: Final = 5
# Google rotates its keys every few weeks and publishes new ones well before use.
_CERTS_LIFETIME_SECONDS: Final = 60 * 60
# Tolerates small clock differences between Google and this server.
_LEEWAY_SECONDS: Final = 60


class GoogleSignInError(AppError):
    """Google refused, or answered with something that cannot be trusted."""

    status_code = 502
    code = ErrorCode.EXTERNAL_SERVICE


class GoogleEmailUnverifiedError(GoogleSignInError):
    """Google has not checked that this person owns the address."""


@dataclass(frozen=True, slots=True)
class GoogleIdentity:
    sub: str
    email: str
    email_verified: bool
    name: str | None
    # Google runs the mailbox: Gmail, or a Workspace domain (the `hd` claim).
    is_authoritative: bool


def code_challenge(verifier: str) -> str:
    """The PKCE S256 challenge for a verifier."""
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


class GoogleOidc:
    """Google as an OpenID provider, for one OAuth client."""

    def __init__(
        self, http: httpx.AsyncClient, *, client_id: str, client_secret: SecretStr, app_origin: str
    ) -> None:
        self._http = http
        self._client_id = client_id
        self._client_secret = client_secret
        self._redirect_uri = app_origin + CALLBACK_PATH
        self._certs: KeySet | None = None
        self._certs_until = 0.0

    def authorize_url(self, *, state: str, nonce: str, verifier: str) -> str:
        """Where to send the browser to sign in."""
        query = {
            "client_id": self._client_id,
            "redirect_uri": self._redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge(verifier),
            "code_challenge_method": "S256",
            # Lets people with several Google accounts pick one.
            "prompt": "select_account",
        }
        return f"{AUTHORIZE_URL}?{urlencode(query)}"

    async def identify(self, *, code: str, verifier: str, nonce: str) -> GoogleIdentity:
        """Swap the code from the callback for the person's checked identity."""
        response = await self._call(
            "POST",
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": verifier,
                "redirect_uri": self._redirect_uri,
                "client_id": self._client_id,
                "client_secret": self._client_secret.get_secret_value(),
            },
        )
        id_token = response.json().get("id_token")
        if not isinstance(id_token, str):
            raise GoogleSignInError("no id token in the token response")
        claims = await self._verify(id_token, nonce)
        sub, email = claims.get("sub"), claims.get("email")
        if not isinstance(sub, str) or not isinstance(email, str):
            raise GoogleSignInError("id token without sub or email")
        try:
            # The same rules as an email typed into our own forms.
            checked_email = _EMAIL.validate_python(email)
        except PydanticValidationError as exc:
            raise GoogleSignInError("google email refused") from exc
        name = claims.get("name")
        return GoogleIdentity(
            sub=sub,
            email=checked_email,
            email_verified=claims.get("email_verified") is True,
            name=name if isinstance(name, str) else None,
            is_authoritative=checked_email.endswith("@gmail.com")
            or isinstance(claims.get("hd"), str),
        )

    async def _verify(self, id_token: str, nonce: str) -> dict[str, object]:
        registry = JWTClaimsRegistry(
            leeway=_LEEWAY_SECONDS,
            iss={"essential": True, "values": ISSUERS},
            aud={"essential": True, "value": self._client_id},
            exp={"essential": True},
            nonce={"essential": True, "value": nonce},
        )
        for refresh in (False, True):
            # A key id we have not seen means Google has rotated: fetch its keys again.
            certs = await self._signing_keys(refresh=refresh)
            try:
                token = jwt.decode(id_token, certs, algorithms=["RS256"])
                registry.validate(token.claims)
            except InvalidKeyIdError as exc:
                if refresh:
                    raise GoogleSignInError("id token key not found") from exc
                continue
            except JoseError as exc:
                raise GoogleSignInError(f"id token refused: {exc.error}") from exc
            return dict(token.claims)
        raise GoogleSignInError("id token not checked")

    async def _signing_keys(self, *, refresh: bool) -> KeySet:
        if refresh or self._certs is None or time.monotonic() > self._certs_until:
            response = await self._call("GET", CERTS_URL)
            self._certs = KeySet.import_key_set(response.json())
            self._certs_until = time.monotonic() + _CERTS_LIFETIME_SECONDS
        return self._certs

    async def _call(
        self, method: str, url: str, *, data: dict[str, str] | None = None
    ) -> httpx.Response:
        try:
            response = await self._http.request(method, url, data=data, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            log.warning("google.call_failed", reason=type(exc).__name__)
            raise GoogleSignInError("google did not answer") from exc
        return response


def get_google(request: Request) -> GoogleOidc:
    """Return the Google client, or 404 while Google sign-in is not set up."""
    google: GoogleOidc | None = request.app.state.google
    if google is None:
        raise NotFoundError("google sign-in is not set up")
    return google


Google = Annotated[GoogleOidc, Depends(get_google)]
