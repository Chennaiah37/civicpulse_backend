import os, uuid, aiofiles
from datetime import datetime, timezone
from typing import Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_

from app.db.database import get_db
from app.models.user import User
from app.models.complaint import Complaint, ComplaintStatus
from app.models.history import ComplaintHistory
from app.schemas.complaint import (
    ComplaintOut, ComplaintListOut,
    AdminAssignPayload, AdminStatusUpdate, OfficerProgressUpdate,
)
from app.core.security import get_current_user, get_current_admin, get_current_officer
from app.core.config import settings
from app.ml.classifier import classify_complaint, predict_priority, get_suggested_department, analyze_image
from app.services.notification_service import create_notification

router = APIRouter(prefix="/complaints", tags=["Complaints"])
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


async def save_upload(file: UploadFile) -> Tuple[str, bytes]:
    content = await file.read()
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(400, f"Image must be under {settings.MAX_FILE_SIZE_MB}MB")
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    ext      = os.path.splitext(file.filename or "")[-1] or ".jpg"
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(settings.UPLOAD_DIR, filename)
    async with aiofiles.open(filepath, "wb") as out:
        await out.write(content)
    return filepath, content


def _add_history(db, complaint_id, changed_by, old_status, new_status, note=None):
    db.add(ComplaintHistory(
        complaint_id=complaint_id,
        changed_by=changed_by,
        old_status=old_status,
        new_status=new_status,
        note=note,
    ))


# ─── CITIZEN: Submit ──────────────────────────────────────────
@router.post("/", response_model=ComplaintOut, status_code=status.HTTP_201_CREATED)
async def submit_complaint(
    title:       str             = Form(..., min_length=5),
    description: str             = Form(..., min_length=10),
    address:     Optional[str]   = Form(None),
    latitude:    Optional[float] = Form(None),
    longitude:   Optional[float] = Form(None),
    ward:        Optional[str]   = Form(None),
    city:        Optional[str]   = Form(None),
    image:       Optional[UploadFile] = File(None),
    db:          Session         = Depends(get_db),
    current_user: User           = Depends(get_current_user),
):
    image_path, image_analysis = None, None
    if image and image.filename:
        if image.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(400, "Only JPEG/PNG/WEBP images allowed")
        image_path, img_bytes = await save_upload(image)
        image_analysis = analyze_image(img_bytes)

    category, confidence = classify_complaint(title, description)
    priority             = predict_priority(title, description, category)
    suggested_dept       = get_suggested_department(category)

    complaint = Complaint(
        title=title, description=description,
        address=address, latitude=latitude, longitude=longitude,
        ward=ward, city=city,
        category=category, priority=priority,
        ml_confidence=confidence, image_analysis_result=image_analysis,
        image_path=image_path,
        status=ComplaintStatus.pending,
        department=suggested_dept,
        citizen_id=current_user.id,
    )
    db.add(complaint)
    db.flush()
    _add_history(db, complaint.id, current_user.id, None, ComplaintStatus.pending, "Complaint submitted")
    db.commit()
    db.refresh(complaint)

    create_notification(db, current_user.id, complaint.id,
        "Complaint Submitted ✅",
        f"Your complaint '{title}' is received. Category: {category}. Priority: {priority}.")
    return complaint


# ─── CITIZEN: My complaints ───────────────────────────────────
@router.get("/my", response_model=ComplaintListOut)
def my_complaints(
    page:          int           = Query(1, ge=1),
    page_size:     int           = Query(10, ge=1, le=50),
    status_filter: Optional[str] = Query(None),
    db:            Session       = Depends(get_db),
    current_user:  User          = Depends(get_current_user),
):
    q = db.query(Complaint).filter(Complaint.citizen_id == current_user.id)
    if status_filter:
        q = q.filter(Complaint.status == status_filter)
    total = q.count()
    items = q.order_by(desc(Complaint.created_at)).offset((page-1)*page_size).limit(page_size).all()
    return ComplaintListOut(total=total, page=page, page_size=page_size, items=items)


# ─── OFFICER: Assigned complaints ────────────────────────────
# Shows complaints where:
#   - officer_id = me (directly assigned), OR
#   - dept_id = my dept (assigned to my whole department)
# Guard: if officer has no department_id, only show directly assigned ones.
@router.get("/assigned", response_model=ComplaintListOut)
def my_assigned_complaints(
    page:          int           = Query(1, ge=1),
    page_size:     int           = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None),
    db:            Session       = Depends(get_db),
    current_user:  User          = Depends(get_current_officer),
):
    # Build the visibility filter dynamically
    visibility_filters = [Complaint.officer_id == current_user.id]
    if current_user.department_id is not None:
        visibility_filters.append(Complaint.dept_id == current_user.department_id)

    q = db.query(Complaint).filter(
        or_(*visibility_filters),
        Complaint.status.in_([
            ComplaintStatus.assigned,
            ComplaintStatus.in_progress,
            ComplaintStatus.resolved,
        ])
    )
    if status_filter:
        q = q.filter(Complaint.status == status_filter)

    total = q.count()
    items = q.order_by(desc(Complaint.created_at)).offset((page-1)*page_size).limit(page_size).all()
    return ComplaintListOut(total=total, page=page, page_size=page_size, items=items)


# ─── ADMIN: All complaints ────────────────────────────────────
@router.get("/all", response_model=ComplaintListOut)
def list_all_complaints(
    page:          int           = Query(1, ge=1),
    page_size:     int           = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None),
    category:      Optional[str] = Query(None),
    priority:      Optional[str] = Query(None),
    city:          Optional[str] = Query(None),
    db:            Session       = Depends(get_db),
    current_user:  User          = Depends(get_current_admin),
):
    q = db.query(Complaint)
    if status_filter: q = q.filter(Complaint.status == status_filter)
    if category:      q = q.filter(Complaint.category == category)
    if priority:      q = q.filter(Complaint.priority == priority)
    if city:          q = q.filter(Complaint.city.ilike(f"%{city}%"))
    total = q.count()
    items = q.order_by(desc(Complaint.created_at)).offset((page-1)*page_size).limit(page_size).all()
    return ComplaintListOut(total=total, page=page, page_size=page_size, items=items)


# ─── SINGLE complaint ─────────────────────────────────────────
@router.get("/{complaint_id}", response_model=ComplaintOut)
def get_complaint(
    complaint_id: int,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(404, "Complaint not found")
    if current_user.role == "citizen" and c.citizen_id != current_user.id:
        raise HTTPException(403, "Access denied")
    if current_user.role == "department_officer":
        can_view = (
            c.officer_id == current_user.id or
            (current_user.department_id is not None and c.dept_id == current_user.department_id)
        )
        if not can_view:
            raise HTTPException(403, "Not assigned to you or your department")
    return c


# ─── ADMIN: Assign to department + optional officer ──────────
@router.patch("/{complaint_id}/assign", response_model=ComplaintOut)
def admin_assign(
    complaint_id: int,
    payload:      AdminAssignPayload,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_admin),
):
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(404, "Complaint not found")
    if not payload.dept_id:
        raise HTTPException(400, "dept_id is required — select a department")

    old_status    = c.status
    c.department  = payload.department
    c.dept_id     = payload.dept_id
    c.officer_id  = payload.officer_id
    c.admin_note  = payload.admin_note
    c.assigned_by = current_user.id
    c.status      = ComplaintStatus.assigned

    note_text = f"Assigned to {payload.department}"
    if payload.admin_note:
        note_text += f" — {payload.admin_note}"

    _add_history(db, c.id, current_user.id, old_status, ComplaintStatus.assigned, note_text)
    db.commit()
    db.refresh(c)

    # Notify citizen
    create_notification(db, c.citizen_id, c.id,
        "Complaint Assigned 📋",
        f"Your complaint '{c.title}' has been assigned to {payload.department}.")

    # Notify specific officer if chosen
    if payload.officer_id:
        create_notification(db, payload.officer_id, c.id,
            "New Complaint Assigned to You 🔧",
            f"You have been assigned: '{c.title}'. Priority: {c.priority}.")

    # Notify ALL officers in the department when no specific officer chosen
    if payload.dept_id and not payload.officer_id:
        dept_officers = db.query(User).filter(
            User.department_id == payload.dept_id,
            User.role          == "department_officer",
            User.is_active     == True,
        ).all()
        for officer in dept_officers:
            create_notification(db, officer.id, c.id,
                "New Complaint for Your Department 🏢",
                f"A complaint has been assigned to your department: '{c.title}'. Priority: {c.priority}.")

    return c


# ─── ADMIN: Reject / re-open ─────────────────────────────────
@router.patch("/{complaint_id}/review", response_model=ComplaintOut)
def admin_review(
    complaint_id: int,
    payload:      AdminStatusUpdate,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_admin),
):
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(404, "Complaint not found")

    old_status   = c.status
    c.status     = payload.status
    c.admin_note = payload.admin_note

    _add_history(db, c.id, current_user.id, old_status, payload.status, payload.admin_note)
    db.commit()
    db.refresh(c)

    create_notification(db, c.citizen_id, c.id,
        f"Complaint {payload.status}",
        f"Your complaint '{c.title}' has been marked as {payload.status}." +
        (f" Reason: {payload.admin_note}" if payload.admin_note else ""))
    return c


# ─── OFFICER: Update progress / resolve ──────────────────────
@router.patch("/{complaint_id}/progress", response_model=ComplaintOut)
def officer_update_progress(
    complaint_id: int,
    payload:      OfficerProgressUpdate,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_officer),
):
    c = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not c:
        raise HTTPException(404, "Complaint not found")

    if current_user.role == "department_officer":
        can_update = (
            c.officer_id == current_user.id or
            (current_user.department_id is not None and c.dept_id == current_user.department_id)
        )
        if not can_update:
            raise HTTPException(403, "This complaint is not assigned to you or your department")

    old_status      = c.status
    c.status        = payload.status
    c.progress_note = payload.progress_note
    if payload.status == ComplaintStatus.resolved:
        c.resolved_at = datetime.now(timezone.utc)

    _add_history(db, c.id, current_user.id, old_status, payload.status, payload.progress_note)
    db.commit()
    db.refresh(c)

    create_notification(db, c.citizen_id, c.id,
        f"Complaint Update: {payload.status} 🔔",
        f"Your complaint '{c.title}' is now '{payload.status}'." +
        (f" Update: {payload.progress_note}" if payload.progress_note else ""))
    return c
