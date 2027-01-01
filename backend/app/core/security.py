import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from jose import jwt


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


def require_secret(name: str) -> str:
    value = os.getenv(name)

    if not value or len(value) < 32:
        raise RuntimeError(
            f"{name} must be configured securely."
        )

    return value


SECRET_KEY = require_secret("APPZEON_SECRET_KEY")

ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

PBKDF2_ITERATIONS = 600_000


# Password hashing

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )

    return f"{salt.hex()}${password_hash.hex()}"


def verify_password(
    password: str,
    stored_hash: str,
) -> bool:
    try:
        salt_hex, hash_hex = stored_hash.split("$", 1)

        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(hash_hex)

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            PBKDF2_ITERATIONS,
        )

        return hmac.compare_digest(
            actual_hash,
            expected_hash,
        )

    except (ValueError, TypeError, AttributeError):
        return False


# JWT authentication

def create_access_token(
    user_id: str,
    role: str,
    token_version: int,
    company_id: str,
) -> str:

    expires = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "role": role,
        "ver": token_version,
        "company_id": company_id,
        "exp": expires,
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    return jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
    )


# Password reset utilities (reserved for later use)

def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def digest_otp(user_id: str, otp: str) -> str:
    reset_secret = require_secret(
        "APPZEON_PASSWORD_RESET_SECRET"
    )

    message = f"password-reset:{user_id}:{otp}"

    return hmac.new(
        reset_secret.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_otp(
    user_id: str,
    otp: str,
    stored_digest: str,
) -> bool:
    return hmac.compare_digest(
        digest_otp(user_id, otp),
        stored_digest,
    )


def generate_reset_token() -> str:
    return secrets.token_urlsafe(32)


def digest_reset_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()