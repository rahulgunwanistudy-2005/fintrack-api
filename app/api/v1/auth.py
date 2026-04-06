"""
Authentication routes.

POST /auth/register  — public self-registration
POST /auth/login     — returns a JWT access token
GET  /auth/me        — returns the authenticated user's profile
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.core.security import create_access_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserResponse
from app.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new account",
    description=(
        "Open registration endpoint. The **first** user to register automatically "
        "receives the `admin` role; all subsequent registrations receive `viewer`."
    ),
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    svc = UserService(db)
    user = svc.register(payload)
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Obtain a JWT access token",
)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    svc = UserService(db)
    user = svc.authenticate(payload.email, payload.password)
    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the current user's profile",
)
def me(current_user: User = Depends(get_current_active_user)):
    return current_user
