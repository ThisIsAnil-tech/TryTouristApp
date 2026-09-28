import base64
from functools import lru_cache
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from app.core.config import settings


def _derive(info: bytes) -> bytes:
    if settings.app_env != 'development':
        raise RuntimeError(f'{info.decode()} key must be configured outside development')
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(settings.jwt_secret_key.encode())


def _configured(value: str, info: bytes) -> bytes:
    if not value:
        return _derive(info)
    raw = base64.b64decode(value)
    if len(raw) != 32:
        raise RuntimeError(f'{info.decode()} key must decode to 32 bytes')
    return raw


@lru_cache
def identity_master_key() -> bytes:
    """Key-encryption key that wraps each tourist's data key."""
    return _configured(settings.identity_master_key, b'edge-guard-identity-kek')


@lru_cache
def ledger_signing_key() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(_configured(settings.ledger_signing_key, b'edge-guard-ledger-signing'))


def ledger_public_key_b64() -> str:
    raw = ledger_signing_key().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode()
