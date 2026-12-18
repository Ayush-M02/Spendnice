"""A stand-in for Google's sign-in servers, so tests never reach the real ones."""

import json
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
from joserfc import jwt
from joserfc.jwk import KeySet, RSAKey
from pydantic import SecretStr

from spendnice.core.google import CERTS_URL, TOKEN_URL, GoogleOidc, code_challenge

CLIENT_ID = "spendnice-test.apps.googleusercontent.com"
CLIENT_SECRET = "google-test-secret"


def new_key(kid: str) -> RSAKey:
    return RSAKey.generate_key(2048, parameters={"kid": kid, "alg": "RS256", "use": "sig"})


@dataclass
class FakeGoogle:
    """Hands out codes as if the person signed in, and answers the token and key requests."""

    key: RSAKey = field(default_factory=lambda: new_key("k1"))
    # Code -> (claims, PKCE challenge, redirect URI).
    codes: dict[str, tuple[dict[str, Any], str, str]] = field(default_factory=dict)
    is_down: bool = False
    certs_fetched: int = 0

    def client(self, app_origin: str) -> GoogleOidc:
        http = httpx.AsyncClient(transport=httpx.MockTransport(self._answer))
        return GoogleOidc(
            http, client_id=CLIENT_ID, client_secret=SecretStr(CLIENT_SECRET), app_origin=app_origin
        )

    def sign_in(
        self, authorize_url: str, claims: dict[str, Any], *, key: RSAKey | None = None
    ) -> str:
        """Act as the person choosing an account at `authorize_url`. Returns the code."""
        query = {
            name: values[0] for name, values in parse_qs(urlsplit(authorize_url).query).items()
        }
        assert query["client_id"] == CLIENT_ID
        assert query["code_challenge_method"] == "S256"
        now = int(time.time())
        full = {
            "iss": "https://accounts.google.com",
            "aud": CLIENT_ID,
            "iat": now,
            "exp": now + 3600,
            "nonce": query["nonce"],
            "email_verified": True,
        } | claims
        code = f"code-{len(self.codes)}"
        signer = key or self.key
        self.codes[code] = (
            {"__key": signer, **full},
            query["code_challenge"],
            query["redirect_uri"],
        )
        return code

    def _answer(self, request: httpx.Request) -> httpx.Response:
        if self.is_down:
            return httpx.Response(503)
        if str(request.url) == CERTS_URL:
            self.certs_fetched += 1
            return httpx.Response(200, json=KeySet([self.key]).as_dict(private=False))
        assert str(request.url) == TOKEN_URL
        form = {name: values[0] for name, values in parse_qs(request.content.decode()).items()}
        found = self.codes.pop(form.get("code", ""), None)
        if (
            found is None
            or form.get("client_secret") != CLIENT_SECRET
            or code_challenge(form.get("code_verifier", "")) != found[1]
            or form.get("redirect_uri") != found[2]
        ):
            return httpx.Response(400, json={"error": "invalid_grant"})
        claims = dict(found[0])
        signer: RSAKey = claims.pop("__key")
        id_token = jwt.encode({"alg": "RS256", "kid": signer.kid}, claims, signer)
        return httpx.Response(200, content=json.dumps({"id_token": id_token}))
