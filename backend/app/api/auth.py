"""Demo authentication: HTTP Basic over HTTPS, users configured in environment variables.

Two ways to define users, which can be combined:
- INTAKE_PASSWORD, ANALYST_PASSWORD, MANAGER_PASSWORD create the users "intake", "analyst"
  and "manager", one per role.
- APP_USERS adds named users, one per person, so the audit trail says who acted:
      APP_USERS=ana:analyst:secret1,bruno:analyst:secret2,carla:manager:secret3
  Format: username:role:password, separated by commas. A password may contain ":" but not ",".
"""
import hmac
import logging
import os
import re
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

logger = logging.getLogger(__name__)
security = HTTPBasic()

ROLES = ("intake", "analyst", "manager")
USERNAME_PATTERN = re.compile(r"^[a-z0-9._-]{1,40}$")

_PASSWORD_VARIABLES = {
    "intake": "INTAKE_PASSWORD",
    "analyst": "ANALYST_PASSWORD",
    "manager": "MANAGER_PASSWORD",
}


@dataclass(frozen=True)
class User:
    username: str
    role: str

    @property
    def actor(self) -> str:
        """How the user appears in the audit trail."""
        return f"{self.username}@local"


@dataclass(frozen=True)
class ConfiguredUser:
    role: str
    password: str


def configured_users() -> dict[str, ConfiguredUser]:
    """Read the users from the environment on every call, so a change of settings applies
    after a restart and tests can set them freely. Invalid APP_USERS entries are skipped
    with a warning instead of stopping the app."""
    users: dict[str, ConfiguredUser] = {}
    for username, variable in _PASSWORD_VARIABLES.items():
        password = os.getenv(variable)
        if password:
            users[username] = ConfiguredUser(role=username, password=password)

    for entry in os.getenv("APP_USERS", "").split(","):
        entry = entry.strip()
        if not entry:
            continue
        parts = entry.split(":", 2)
        if len(parts) != 3:
            logger.warning("APP_USERS entry ignored: expected username:role:password")
            continue
        username, role, password = parts[0].strip().lower(), parts[1].strip().lower(), parts[2]
        if not USERNAME_PATTERN.match(username) or role not in ROLES or not password:
            logger.warning("APP_USERS entry for %r ignored: invalid name, role or empty password", username)
            continue
        users[username] = ConfiguredUser(role=role, password=password)
    return users


def get_current_user(
    credentials: Annotated[HTTPBasicCredentials, Depends(security)],
) -> User:
    users = configured_users()
    if not users:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Demo users are not configured",
        )
    username = credentials.username.strip().lower()
    user = users.get(username)
    # Compare even when the user does not exist, so the answer takes the same time
    expected = user.password if user else "no-such-user"
    password_ok = hmac.compare_digest(credentials.password.encode(), expected.encode())
    if user is None or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return User(username=username, role=user.role)


def require_roles(*roles: str):
    def dependency(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return user

    return dependency
