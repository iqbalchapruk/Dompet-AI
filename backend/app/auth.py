"""Otentikasi Bearer token untuk endpoint /api/* (kecuali /api/health).

Jika APP_ACCESS_TOKEN tidak diisi, otentikasi dinonaktifkan.
"""

import secrets

from fastapi import Header, HTTPException, status

from .config import get_app_access_token


def require_token(authorization: str | None = Header(None)) -> None:
    token = get_app_access_token()
    if not token:
        return
    expected = f"Bearer {token}"
    if authorization is None or not secrets.compare_digest(authorization, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
