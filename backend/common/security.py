"""Password hashing (PBKDF2-HMAC-SHA256) and HS256 JWT token utilities.

Uses Python standard library only so both Local Runner and AWS Lambda runtimes
work without compiled native dependencies.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from backend.common.config import get_settings
from backend.common.errors import UnauthorizedError

_PBKDF2_ITERATIONS = 100_000


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def hash_password(plain: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random salt."""
    if not plain:
        raise ValueError("Password must not be empty")
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt.encode("utf-8"), _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(plain: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored `pbkdf2_sha256$salt$hex` hash."""
    if not plain or not stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "pbkdf2_sha256":
        return False
    _alg, salt, expected_hex = parts
    dk = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt.encode("utf-8"), _PBKDF2_ITERATIONS)
    return hmac.compare_digest(dk.hex(), expected_hex)


def create_access_token(
    claims: dict[str, Any],
    *,
    expires_minutes: int | None = None,
    secret_key: str | None = None,
) -> str:
    """Encode an HS256 JWT access token with `iat` and `exp` timestamps."""
    settings = get_settings()
    secret = (secret_key or settings.jwt_secret_key).encode("utf-8")
    ttl_min = expires_minutes if expires_minutes is not None else settings.jwt_expire_minutes
    now = int(time.time())

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        **claims,
        "iat": now,
        "exp": now + int(ttl_min * 60),
    }

    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret, signing_input, hashlib.sha256).digest()
    sig_b64 = _b64url_encode(sig)
    return f"{header_b64}.{payload_b64}.{sig_b64}"


def decode_access_token(token: str, *, secret_key: str | None = None) -> dict[str, Any]:
    """Validate HS256 JWT signature and expiration, returning decoded claims."""
    if not token or token.count(".") != 2:
        raise UnauthorizedError("Token đăng nhập không hợp lệ.")

    settings = get_settings()
    secret = (secret_key or settings.jwt_secret_key).encode("utf-8")
    header_b64, payload_b64, sig_b64 = token.split(".")

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = _b64url_encode(hmac.new(secret, signing_input, hashlib.sha256).digest())
    if not hmac.compare_digest(sig_b64, expected_sig):
        raise UnauthorizedError("Chữ ký token không hợp lệ.")

    try:
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise UnauthorizedError("Không thể giải mã nội dung token.") from exc

    if header.get("alg") != "HS256":
        raise UnauthorizedError("Thuật toán token không được hỗ trợ.")

    exp = payload.get("exp")
    if exp is None or int(exp) <= int(time.time()):
        raise UnauthorizedError("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")

    return payload
