from hashlib import sha256
from hmac import compare_digest
from app.core.config import settings

def verify_gateway_secret(secret: str) -> bool:
    return compare_digest(sha256(secret.encode()).hexdigest(), sha256(settings.mesh_gateway_shared_secret.encode()).hexdigest())
