from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.models.user import User
from app.schemas.user import UserRegister, UserLogin, Token, UserOut, UserUpdate
from app.core.security import (
    get_password_hash, verify_password,
    create_access_token, get_current_user, get_current_superadmin
)
from pydantic import BaseModel, EmailStr, Field
from typing import Optional

router = APIRouter(prefix="/auth", tags=["Authentication"])

VALID_ROLES = {"citizen", "admin", "department_officer", "superadmin"}


class UserCreateByAdmin(BaseModel):
    full_name:     str      = Field(..., min_length=2, max_length=200)
    email:         EmailStr
    phone:         Optional[str] = None
    password:      str      = Field(..., min_length=6)
    role:          str      = Field(..., pattern="^(citizen|admin|department_officer|superadmin)$")
    department_id: Optional[int] = None


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(
        User.email == payload.email.lower().strip()
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists"
        )

    # ── Bootstrap: first ever user becomes superadmin automatically ──
    is_first_user = db.query(User).count() == 0
    role = "superadmin" if is_first_user else "citizen"

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone,
        hashed_password=get_password_hash(payload.password),
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": str(user.id)})
    return Token(access_token=token, user=UserOut.model_validate(user))


@router.post("/create-user", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user_by_superadmin(
    payload: UserCreateByAdmin,
    db:      Session = Depends(get_db),
    _:       User    = Depends(get_current_superadmin),
):
    """SuperAdmin creates any role user directly — admin, officer, citizen, superadmin."""
    existing = db.query(User).filter(
        User.email == payload.email.lower().strip()
    ).first()
    if existing:
        raise HTTPException(400, "An account with this email already exists")

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone,
        hashed_password=get_password_hash(payload.password),
        role=payload.role,
        department_id=payload.department_id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(
        User.email == payload.email.lower().strip()
    ).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your account has been deactivated. Contact admin."
        )
    token = create_access_token({"sub": str(user.id)})
    return Token(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.full_name:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone
    db.commit()
    db.refresh(current_user)
    return current_user
