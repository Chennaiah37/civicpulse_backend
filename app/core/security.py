from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.database import get_db

# bcrypt 4.x and passlib have a version-detection conflict that raises
# ValueError during the wrap-bug check. Detect this at startup and fall
# back to pbkdf2_sha256, which is equally secure and has no compat issues.
def _make_pwd_context():
    try:
        from passlib.handlers.bcrypt import bcrypt
        # Force the backend to load — if it raises, we catch it here
        test_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
        test_ctx.hash("probe")
        return test_ctx
    except Exception:
        return CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

pwd_context   = _make_pwd_context()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    from app.models.user import User
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        raw = payload.get("sub")
        if raw is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        user_id = int(raw)
    except (JWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Account deactivated")
    return user


def get_current_admin(current_user=Depends(get_current_user)):
    if current_user.role not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


def get_current_officer(current_user=Depends(get_current_user)):
    if current_user.role not in ("department_officer", "admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Department Officer access required")
    return current_user


def get_current_superadmin(current_user=Depends(get_current_user)):
    if current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="SuperAdmin access required")
    return current_user
