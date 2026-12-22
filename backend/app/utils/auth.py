"""API key authentication helpers for external agent endpoints (e.g. Muse.ai)."""
import hmac

from fastapi import Header, HTTPException, status

from app.config import settings


def extract_api_key(
    x_api_key: str | None = None,
    authorization: str | None = None,
) -> str | None:
    """Read an API key from `X-API-Key` or `Authorization: Bearer <key>`."""
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()
    if authorization:
        raw = authorization.strip()
        if raw.lower().startswith("bearer "):
            token = raw[7:].strip()
            return token or None
    return None


def is_valid_api_key(provided: str | None, expected: str | None) -> bool:
    """Constant-time comparison returning False when either value is missing."""
    if not provided or not expected:
        return False
    p = provided.strip()
    e = expected.strip()
    if not p or not e:
        return False
    return hmac.compare_digest(p, e)


def require_agent_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> None:
    """FastAPI dependency protecting `/api/agent/*` routes."""
    expected = settings.AGENT_API_KEY
    if not (expected and expected.strip()):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AGENT_API_KEY is not configured in backend/.env",
        )
    provided = extract_api_key(x_api_key, authorization)
    if not is_valid_api_key(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key. Provide X-API-Key or Authorization: Bearer <key>.",
        )
