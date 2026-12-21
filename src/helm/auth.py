"""Verify OIDC provider access tokens with a pinned RSA public key."""

from dataclasses import dataclass

import jwt


@dataclass(frozen=True)
class AccessVerifier:
    issuer: str
    audience: str
    public_key: str

    def subject(self, token: str) -> str:
        if jwt.get_unverified_header(token).get("typ") != "at+jwt":
            raise jwt.InvalidTokenError("Expected access token")
        claims = jwt.decode(
            token,
            self.public_key,
            algorithms=["RS256"],
            audience=self.audience,
            issuer=self.issuer,
            options={"require": ["sub", "exp", "iat", "iss", "aud"]},
        )
        subject = claims["sub"]
        if not isinstance(subject, str) or not subject:
            raise jwt.InvalidTokenError("Missing subject")
        return subject
