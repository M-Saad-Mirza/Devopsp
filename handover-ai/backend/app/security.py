from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from threading import Lock
import time
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import get_db
from app.models import User

password_hasher = PasswordHash.recommended()
DUMMY_HASH = password_hasher.hash('not-a-real-user-password')
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, stored: str) -> bool:
    try:
        return password_hasher.verify(password, stored)
    except Exception:
        return False


def create_access_token(user: User) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    return jwt.encode({'sub': str(user.id), 'ver': user.token_version, 'iat': now,
                       'exp': now + timedelta(minutes=settings.token_minutes),
                       'iss': 'handover-ai', 'aud': 'handover-ui'}, settings.secret_key, algorithm='HS256')


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    error = HTTPException(401, 'Your session has expired. Please sign in again.', headers={'WWW-Authenticate': 'Bearer'})
    if credentials is None:
        raise error
    try:
        data = jwt.decode(credentials.credentials, get_settings().secret_key, algorithms=['HS256'],
                          audience='handover-ui', issuer='handover-ai', options={'require': ['exp','sub','ver','iat']})
        user = db.get(User, int(data['sub']))
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise error
    if user is None or not user.is_active or user.token_version != data['ver']:
        raise error
    return user


# Single application worker: bounded, in-memory brute-force protection; not a distributed rate limiter.
_login_attempts: dict[str, deque] = defaultdict(deque)
_login_lock = Lock()


def check_login_rate(key: str):
    now = time.monotonic()
    with _login_lock:
        if len(_login_attempts) > 10000:
            for k in list(_login_attempts):
                if not _login_attempts[k] or _login_attempts[k][-1] < now - 900:
                    del _login_attempts[k]
        attempts = _login_attempts[key]
        while attempts and attempts[0] < now - 60:
            attempts.popleft()
        if len(attempts) >= 12:
            raise HTTPException(429, 'Too many sign-in attempts. Wait one minute.', headers={'Retry-After':'60'})
        attempts.append(now)
