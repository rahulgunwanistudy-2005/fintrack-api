"""
UserService encapsulates all business logic around user management.

Design note: every method that modifies state commits the session *inside*
the service, so callers don't need to remember to call db.commit().
"""

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status

from app.core.logging import get_logger
from app.core.security import hash_password, verify_password
from app.models.user import Role, User
from app.schemas.auth import RegisterRequest
from app.schemas.user import UserCreate, UserUpdate

logger = get_logger(__name__)


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_by_id(self, user_id: str) -> User:
        user = self.db.get(User, user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        return user

    def get_by_email(self, email: str) -> User | None:
        return self.db.query(User).filter(User.email == email.lower()).first()

    def list_users(self, skip: int = 0, limit: int = 20) -> tuple[list[User], int]:
        total = self.db.query(User).count()
        users = self.db.query(User).order_by(User.created_at.desc()).offset(skip).limit(limit).all()
        return users, total

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    def register(self, payload: RegisterRequest) -> User:
        """Public self-registration: first user gets ADMIN, rest get VIEWER."""
        existing = self.get_by_email(payload.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        is_first_user = self.db.query(User).count() == 0
        user = User(
            email=payload.email.lower(),
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            role=Role.ADMIN if is_first_user else Role.VIEWER,
        )
        self.db.add(user)
        self._commit_or_409(user.email)
        self.db.refresh(user)
        logger.info("User registered: email=%s role=%s", user.email, user.role.value)
        return user

    def create_user(self, payload: UserCreate) -> User:
        """Admin-only: create a user with an explicit role."""
        if self.get_by_email(payload.email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        user = User(
            email=payload.email.lower(),
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            role=payload.role,
        )
        self.db.add(user)
        self._commit_or_409(user.email)
        self.db.refresh(user)
        logger.info("User created by admin: email=%s role=%s", user.email, user.role.value)
        return user

    def update_user(self, user_id: str, payload: UserUpdate) -> User:
        user = self.get_by_id(user_id)
        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(user, field, value)
        self.db.commit()
        self.db.refresh(user)
        logger.info("User updated: id=%s fields=%s", user_id, list(update_data.keys()))
        return user

    def authenticate(self, email: str, password: str) -> User:
        user = self.get_by_email(email)
        if user is None or not verify_password(password, user.hashed_password):
            # Identical error message prevents email enumeration
            logger.warning("Failed login attempt for email=%s", email)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password.",
            )
        if not user.is_active:
            logger.warning("Login attempt by deactivated user: email=%s", email)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account has been deactivated.",
            )
        logger.debug("Successful login: email=%s", email)
        return user

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _commit_or_409(self, email: str) -> None:
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            logger.warning("IntegrityError on commit for email=%s — duplicate key race condition", email)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email '{email}' is already registered.",
            )
