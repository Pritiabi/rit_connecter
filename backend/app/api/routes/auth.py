from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_admin
from app.core.security import create_access_token
from app.models.admin import Admin
from app.schemas.admin import AdminOut
from app.schemas.auth import AdminLoginRequest, AdminRegisterRequest, TokenResponse
from app.services.auth_service import authenticate_admin, register_admin

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_token(admin: Admin) -> TokenResponse:
    access_token = create_access_token(subject=str(admin.id), role="admin")
    return TokenResponse(
        access_token=access_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        admin=AdminOut.model_validate(admin),
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(payload: AdminRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    admin = register_admin(db, payload)
    return _issue_token(admin)


@router.post("/login", response_model=TokenResponse)
def login(payload: AdminLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    admin = authenticate_admin(db, payload.email, payload.password)
    return _issue_token(admin)


@router.get("/me", response_model=AdminOut)
def read_current_admin(current_admin: Admin = Depends(get_current_admin)) -> Admin:
    return current_admin
