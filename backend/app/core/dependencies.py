"""Shared FastAPI dependencies: DB session re-export + auth guards."""
import uuid

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.admin import Admin
from app.models.team import Team

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_current_admin(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> Admin:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        if payload.get("role") != "admin":
            raise credentials_error
        admin_id = uuid.UUID(payload.get("sub", ""))
    except (jwt.PyJWTError, ValueError):
        raise credentials_error

    admin = db.get(Admin, admin_id)
    if admin is None or not admin.is_active:
        raise credentials_error

    return admin


def get_current_team(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> Team:
    """Guards team-scoped routes (e.g. `/teams/me`) the same way
    `get_current_admin` guards admin routes — separate token audience via the
    `role` claim, so an admin's token can never be replayed here."""
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        if payload.get("role") != "team":
            raise credentials_error
        team_id = uuid.UUID(payload.get("sub", ""))
    except (jwt.PyJWTError, ValueError):
        raise credentials_error

    team = db.get(Team, team_id)
    if team is None:
        raise credentials_error

    return team


def decode_ws_token(token: str) -> dict:
    """Decodes a token for WebSocket auth without the OAuth2PasswordBearer
    dependency (there's no Authorization header on a WS handshake — the
    token arrives as a query param instead)."""
    return decode_access_token(token)
