# app/services/auth_service.py
import hashlib
import secrets
from sqlalchemy.orm import Session
from app.models.api_key import ApiKey


class InvalidApiKey(Exception):
    """Raised when a provided key doesn't match any active key on record."""
    pass


class PermissionDenied(Exception):
    """Raised when an authenticated key doesn't have the required permission."""
    pass


def hash_key(plaintext_key: str) -> str:
    return hashlib.sha256(plaintext_key.encode()).hexdigest()


def generate_key_pair() -> tuple[str, str, str]:
    """Returns (plaintext_key, hashed_key, key_prefix).
    The plaintext is what gets shown to the merchant once; only the hash
    and prefix are ever stored."""
    plaintext_key = f"sk_test_{secrets.token_hex(24)}"
    hashed_key = hash_key(plaintext_key)
    key_prefix = plaintext_key[:12]
    return plaintext_key, hashed_key, key_prefix


def authenticate_api_key(db: Session, plaintext_key: str) -> ApiKey:
    hashed = hash_key(plaintext_key)
    api_key = db.query(ApiKey).filter(ApiKey.hashed_key == hashed).first()

    if api_key is None or api_key.revoked_at is not None:
        raise InvalidApiKey("No active key matches the provided credentials")

    return api_key


def require_permission(api_key: ApiKey, action: str) -> None:
    if action not in api_key.permissions:
        raise PermissionDenied(
            f"Key {api_key.key_prefix} does not have permission for '{action}'"
        )

def authenticate_and_authorize(db: Session, plaintext_key: str, action: str) -> ApiKey:
    api_key = authenticate_api_key(db, plaintext_key)
    require_permission(api_key, action)
    return api_key