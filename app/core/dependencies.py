"""
FastAPI dependency functions.

Role enforcement is done through composable dependencies rather than
decorator-based guards — this keeps route signatures clean and gives
better IDE support for the ``current_user`` object.

Usage in routes:
    # Require any authenticated user
    user: User = Depends(get_current_active_user)

    # Require specific role(s) — returns the user for convenience
    user: User = Depends(require_roles(Role.ADMIN))
    user: User = Depends(require_roles(Role.ANALYST, Role.ADMIN))
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import Role, User

_bearer = HTTPBearer(auto_error=False)


def _get_token(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authorization header.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials


def get_current_user(
    token: str = Depends(_get_token),
    db: Session = Depends(get_db),
) -> User:
    """Decode the JWT and load the matching user from the database."""
    user_id = decode_access_token(token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is invalid or has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user: User | None = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")
    return user


def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated user's account is not deactivated."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Please contact an administrator.",
        )
    return current_user


def require_roles(*roles: Role):
    """Return a dependency that allows only users with one of the given roles.

    Example::
        @router.post("/records", dependencies=[Depends(require_roles(Role.ADMIN))])
    """

    def dependency(current_user: User = Depends(get_current_active_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"This action requires one of the following roles: "
                    f"{', '.join(r.value for r in roles)}. "
                    f"Your current role is '{current_user.role.value}'."
                ),
            )
        return current_user

    return dependency
