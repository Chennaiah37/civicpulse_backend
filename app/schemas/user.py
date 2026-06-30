from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class UserRegister(BaseModel):
    full_name: str      = Field(..., min_length=2, max_length=200)
    email:     EmailStr
    phone:     Optional[str] = None
    password:  str      = Field(..., min_length=6)


class UserLogin(BaseModel):
    email:    EmailStr
    password: str


class UserOut(BaseModel):
    id:            int
    full_name:     str
    email:         str
    phone:         Optional[str]
    role:          str
    department_id: Optional[int]
    is_active:     bool
    created_at:    datetime
    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type:   str = "bearer"
    user:         UserOut


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone:     Optional[str] = None


class UserRoleUpdate(BaseModel):
    role:          str           = Field(..., pattern="^(citizen|admin|department_officer|superadmin)$")
    department_id: Optional[int] = None
