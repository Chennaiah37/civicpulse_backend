from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class ComplaintCreate(BaseModel):
    title:       str           = Field(..., min_length=5, max_length=300)
    description: str           = Field(..., min_length=10)
    address:     Optional[str] = None
    latitude:    Optional[float] = None
    longitude:   Optional[float] = None
    ward:        Optional[str] = None
    city:        Optional[str] = None


class HistoryOut(BaseModel):
    id:         int
    old_status: Optional[str]
    new_status: Optional[str]
    note:       Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}


class ComplaintOut(BaseModel):
    id:                   int
    title:                str
    description:          str
    address:              Optional[str]
    latitude:             Optional[float]
    longitude:            Optional[float]
    ward:                 Optional[str]
    city:                 Optional[str]
    category:             Optional[str]
    priority:             Optional[str]
    ml_confidence:        Optional[float]
    image_analysis_result: Optional[str]
    status:               str
    department:           Optional[str]
    admin_note:           Optional[str]
    progress_note:        Optional[str]
    image_path:           Optional[str]
    citizen_id:           int
    officer_id:           Optional[int]
    assigned_by:          Optional[int]
    created_at:           datetime
    updated_at:           Optional[datetime]
    resolved_at:          Optional[datetime]
    history:              List[HistoryOut] = []
    model_config = {"from_attributes": True}


class ComplaintListOut(BaseModel):
    total:     int
    page:      int
    page_size: int
    items:     List[ComplaintOut]


# ── Admin schemas ─────────────────────────────────────────────
class AdminAssignPayload(BaseModel):
    """Admin assigns a complaint to a department + officer."""
    department: str               = Field(..., min_length=2)
    dept_id:    Optional[int]     = None
    officer_id: Optional[int]     = None
    admin_note: Optional[str]     = None


class AdminStatusUpdate(BaseModel):
    """Admin updates status (Pending → Assigned / Rejected)."""
    status:     str               = Field(..., pattern="^(Pending|Assigned|Rejected)$")
    admin_note: Optional[str]     = None


# ── Department Officer schemas ────────────────────────────────
class OfficerProgressUpdate(BaseModel):
    """Officer updates progress or resolves a complaint."""
    status:        str           = Field(..., pattern="^(In Progress|Resolved)$")
    progress_note: Optional[str] = None


class ComplaintAssign(BaseModel):
    department: str = Field(..., min_length=2)
