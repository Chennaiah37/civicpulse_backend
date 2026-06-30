from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class DepartmentCreate(BaseModel):
    name:        str           = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    head_name:   Optional[str] = None
    email:       Optional[str] = None
    phone:       Optional[str] = None


class DepartmentUpdate(BaseModel):
    name:        Optional[str] = None
    description: Optional[str] = None
    head_name:   Optional[str] = None
    email:       Optional[str] = None
    phone:       Optional[str] = None
    is_active:   Optional[bool] = None


class DepartmentOut(BaseModel):
    id:          int
    name:        str
    description: Optional[str]
    head_name:   Optional[str]
    email:       Optional[str]
    phone:       Optional[str]
    is_active:   bool
    created_at:  datetime
    model_config = {"from_attributes": True}
