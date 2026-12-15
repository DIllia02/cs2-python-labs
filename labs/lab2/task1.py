
from __future__ import annotations

import hashlib
import hmac
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, ClassVar

PBKDF2_ITERATIONS = 200_000
SALT_SIZE_BYTES = 16
SESSION_TIMEOUT_SEC = 900

ACTION_LOGIN_SUCCESS = "login_success"
ACTION_LOGIN_FAILURE = "login_failure"
ACTION_LOGOUT = "logout"

EMAIL_RE = re.compile(
    r"[A-Za-z][A-Za-z0-9_]{2,63}@(?:[A-Za-z0-9-]+\.)+[A-Za-z0-9-]+"
)


def _derive_key(password: str, salt: bytes) -> bytes:
    """Повертає PBKDF2-HMAC-SHA256 ключ для пароля та солі."""
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )


class User:
    """Користувач із безпечним зберіганням пароля та валідацією email."""

    def __init__(
        self,
        username: str,
        email: str,
        role: str = "user",
        active: bool = True,
    ) -> None:
        self.username = username
        self.email = email  
        self.role = role
        self.active = active
        self.__password_hash = b""
        self.__password_salt = b""

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        if not isinstance(value, str) or not EMAIL_RE.fullmatch(value):
            raise ValueError(f"Invalid email: {value!r}")
        self._email = value

    def set_password(self, password: str) -> None:
        if not password:
            raise ValueError("Password must not be empty")
        self.__password_salt = os.urandom(SALT_SIZE_BYTES)
        self.__password_hash = _derive_key(password, self.__password_salt)

    def check_password(self, password: str) -> bool:
        if not self.__password_hash:
            return False
        candidate = _derive_key(password, self.__password_salt)
        return hmac.compare_digest(candidate, self.__password_hash)

    def deactivate(self) -> None:
        self.active = False

    def __str__(self) -> str:
        return (
            f"User(username={self.username}, email={self.email}, "
            f"role={self.role}, active={self.active})"
        )


class Admin(User):
    """Адміністратор: користувач із набором дозволів."""

    def __init__(
        self,
        username: str,
        email: str,
        permissions: set[str] | None = None,
    ) -> None:
        super().__init__(username, email, role="admin")
        self.permissions: set[str] = set(permissions) if permissions else set()

    def grant_permission(self, permission: str) -> None:
        self.permissions.add(permission)

    def revoke_permission(self, permission: str) -> None:
        self.permissions.discard(permission)

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def __str__(self) -> str:
        return f"{super().__str__()}, permissions={sorted(self.permissions)}"


class Session:
    """Сеанс користувача з відстеженням активності (час UTC)."""

    def __init__(self, ip: str) -> None:
        now = datetime.now(timezone.utc)
        self.ip = ip
        self.login_time = now
        self.last_activity = now

    def touch(self, now: datetime | None = None) -> None:
        self.last_activity = now or datetime.now(timezone.utc)

    def is_active(self, timeout_sec: int, now: datetime | None = None) -> bool:
        if timeout_sec <= 0:
            raise ValueError("timeout_sec must be positive")
        now = now or datetime.now(timezone.utc)
        return now - self.last_activity <= timedelta(seconds=timeout_sec)

    def __str__(self) -> str:
        return (
            f"Session(ip={self.ip}, login_time={self.login_time:%H:%M:%S}, "
            f"last_activity={self.last_activity:%H:%M:%S})"
        )


@dataclass(frozen=True)
class AuditEntry:
    """Незмінний запис журналу аудиту."""

    timestamp: datetime
    username: str
    action: str


class AuditLog:
    """Журнал аудиту подій облікового запису."""

    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    def add_log(self, username: str, action: str) -> None:
        self.entries.append(
            AuditEntry(datetime.now(timezone.utc), username, action)
        )

    def show_all(self) -> None:
        for e in self.entries:
            print(f"{e.timestamp:%Y-%m-%d %H:%M:%S} UTC | {e.username} | {e.action}")


class UserAccount:
    """Обліковий запис: композиція User, Session та AuditLog."""

    _ALLOWED_KEYS: ClassVar[dict[str, type | tuple[type, ...]]] = {
        "user": User,
        "session": (Session, type(None)),
        "audit": AuditLog,
    }

    def __init__(self, user: User, audit: AuditLog | None = None) -> None:
        self.user = user
        self.audit = audit if audit is not None else AuditLog()
        self.session: Session | None = None

    def login(self, username: str, password: str, ip: str) -> bool:
        ok = (
            self.user.active
            and username == self.user.username
            and self.user.check_password(password)
        )
        if not ok:
            self.audit.add_log(username, ACTION_LOGIN_FAILURE)
            return False
        self.session = Session(ip)
        self.session.touch()
        self.audit.add_log(username, ACTION_LOGIN_SUCCESS)
        return True

    def is_authenticated(self) -> bool:
        # Лише перевірка: touch() не викликаємо, сеанс не подовжується.
        return self.session is not None and self.session.is_active(
            SESSION_TIMEOUT_SEC
        )

    def logout(self) -> None:
        if self.session is not None:
            self.audit.add_log(self.user.username, ACTION_LOGOUT)
            self.session = None

    def __getitem__(self, key: str) -> Any:
        if key not in self._ALLOWED_KEYS:
            raise KeyError(key)
        return getattr(self, key)

    def __setitem__(self, key: str, value: Any) -> None:
        if key not in self._ALLOWED_KEYS:
            raise KeyError(key)
        if not isinstance(value, self._ALLOWED_KEYS[key]):
            raise TypeError(
                f"Invalid type for {key!r}: {type(value).__name__}"
            )
        setattr(self, key, value)

    def __str__(self) -> str:
        state = "active session" if self.session else "no session"
        return f"UserAccount(user={self.user.username}, {state})"

    
            