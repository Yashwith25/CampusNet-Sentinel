import base64
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.core.config import get_settings

PBKDF2_ITERATIONS = 600_000


class AuthenticationError(ValueError):
    pass


@dataclass(frozen=True)
class AuthActor:
    institutional_id: str
    role: str


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt, PBKDF2_ITERATIONS)
    return (
        f"pbkdf2_sha256${PBKDF2_ITERATIONS}${base64.urlsafe_b64encode(salt).decode().rstrip('=')}"
        f"${base64.urlsafe_b64encode(digest).decode().rstrip('=')}")


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algorithm, iterations, salt_text, digest_text = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        salt = base64.urlsafe_b64decode(salt_text + "=" * (-len(salt_text) % 4))
        expected = base64.urlsafe_b64decode(digest_text + "=" * (-len(digest_text) % 4))
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), salt, int(iterations))
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def _secret() -> bytes:
    secret = get_settings().auth_secret
    if secret is None:
        raise AuthenticationError("CNS_AUTH_SECRET is required for API authentication")
    return secret.get_secret_value().encode()


def create_access_token(actor: AuthActor) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": actor.institutional_id,
        "role": actor.role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=get_settings().auth_ttl_seconds)).timestamp()),
    }
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    payload_part = base64.urlsafe_b64encode(payload_bytes).decode().rstrip("=")
    signature = hmac.new(_secret(), payload_part.encode(), hashlib.sha256).digest()
    signature_part = base64.urlsafe_b64encode(signature).decode().rstrip("=")
    return f"{payload_part}.{signature_part}"


def decode_access_token(token: str) -> AuthActor:
    try:
        payload_part, signature_part = token.split(".")
        expected = hmac.new(_secret(), payload_part.encode(), hashlib.sha256).digest()
        actual = base64.urlsafe_b64decode(signature_part + "=" * (-len(signature_part) % 4))
        if not hmac.compare_digest(expected, actual):
            raise AuthenticationError("invalid signature")
        payload_bytes = base64.urlsafe_b64decode(
            payload_part + "=" * (-len(payload_part) % 4))
        payload = json.loads(payload_bytes)
        if int(payload["exp"]) < int(datetime.now(timezone.utc).timestamp()):
            raise AuthenticationError("token expired")
        return AuthActor(str(payload["sub"]), str(payload["role"]))
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise AuthenticationError("invalid token") from None
