import hashlib
import hmac
import time
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import SECRET_KEY, TOKEN_MAX_AGE_SECONDS, VALID_USERS

bearer = HTTPBearer(auto_error=False)


def verify_credentials(username: str, password: str) -> bool:
    expected = VALID_USERS.get(username)
    return bool(expected) and hmac.compare_digest(expected, password)


def create_token(username: str) -> str:
    issued = str(int(time.time()))
    payload = f"{username}.{issued}"
    sig = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def parse_token(token: str) -> Optional[str]:
    try:
        username, issued_s, sig = token.split(".", 2)
        payload = f"{username}.{issued_s}"
        expected = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            return None
        if int(time.time()) - int(issued_s) > TOKEN_MAX_AGE_SECONDS:
            return None
        if username not in VALID_USERS:
            return None
        return username
    except Exception:
        return None


def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
) -> str:
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    username = parse_token(creds.credentials)
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    return username
