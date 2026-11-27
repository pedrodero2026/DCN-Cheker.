"""Senhas (Argon2), sessão (JWT em cookie HttpOnly) e limite de tentativas de login."""
import threading
import time
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Response

from . import config

_hasher = PasswordHasher()
# Hash descartável: usado quando o e-mail não existe, para o tempo de resposta
# ser parecido e não revelar quais e-mails têm conta.
_DUMMY_HASH = _hasher.hash("senha-ficticia-para-igualar-o-tempo")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def waste_time(password: str) -> None:
    verify_password(_DUMMY_HASH, password)


# --- sessão -----------------------------------------------------------------------
def create_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(days=config.SESSION_DAYS)}
    return jwt.encode(payload, config.SECRET_KEY, algorithm="HS256")


def read_token(token: str) -> int | None:
    try:
        payload = jwt.decode(
            token, config.SECRET_KEY, algorithms=["HS256"], options={"require": ["exp", "sub"]}
        )
        return int(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        return None


def _cookie_options() -> dict:
    return {
        "httponly": True,  # o JavaScript da página não consegue ler o cookie
        "samesite": "lax",  # não é enviado em requisições vindas de outros sites
        "secure": config.COOKIE_SECURE,
        "path": "/",
    }


def set_session_cookie(response: Response, user_id: int) -> None:
    response.set_cookie(
        config.COOKIE_NAME,
        create_token(user_id),
        max_age=config.SESSION_DAYS * 24 * 3600,
        **_cookie_options(),
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(config.COOKIE_NAME, **_cookie_options())


# --- limite de tentativas de login --------------------------------------------------
class LoginLimiter:
    """Bloqueia um par (IP, e-mail) após muitas falhas seguidas. Em memória: vale por processo."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._failures: dict[str, list[float]] = {}

    def _recent(self, key: str, now: float) -> list[float]:
        window = config.LOGIN_WINDOW_SECONDS
        recent = [t for t in self._failures.get(key, []) if now - t < window]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._recent(key, time.monotonic())) >= config.LOGIN_MAX_ATTEMPTS

    def register_failure(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            if len(self._failures) > 10_000:  # evita crescimento sem limite
                for k in list(self._failures):
                    self._recent(k, now)
            self._failures.setdefault(key, []).append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


login_limiter = LoginLimiter()
