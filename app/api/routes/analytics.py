from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.db.database import get_db, engine
from app.models.complaint import Complaint, ComplaintStatus
from app.models.user import User
from app.core.security import get_current_admin

router = APIRouter(prefix="/analytics", tags=["Analytics"])

def _is_sqlite():
    return str(engine.url).startswith("sqlite")


@router.get("/summary")
def get_summary(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    total       = db.query(func.count(Complaint.id)).scalar() or 0
    pending     = db.query(func.count(Complaint.id)).filter(Complaint.status == ComplaintStatus.pending).scalar() or 0
    assigned    = db.query(func.count(Complaint.id)).filter(Complaint.status == ComplaintStatus.assigned).scalar() or 0
    in_progress = db.query(func.count(Complaint.id)).filter(Complaint.status == ComplaintStatus.in_progress).scalar() or 0
    resolved    = db.query(func.count(Complaint.id)).filter(Complaint.status == ComplaintStatus.resolved).scalar() or 0
    rejected    = db.query(func.count(Complaint.id)).filter(Complaint.status == ComplaintStatus.rejected).scalar() or 0
    rate        = round(resolved / total * 100, 1) if total else 0.0
    return {
        "total": total, "pending": pending, "assigned": assigned,
        "in_progress": in_progress, "resolved": resolved,
        "rejected": rejected, "resolution_rate_percent": rate,
    }


@router.get("/by-category")
def by_category(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    rows = (db.query(Complaint.category, func.count(Complaint.id).label("count"))
            .group_by(Complaint.category).order_by(func.count(Complaint.id).desc()).all())
    return [{"category": r.category or "Uncategorized", "count": r.count} for r in rows]


@router.get("/by-priority")
def by_priority(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    rows = (db.query(Complaint.priority, func.count(Complaint.id).label("count"))
            .group_by(Complaint.priority).all())
    return [{"priority": r.priority or "Unknown", "count": r.count} for r in rows]


@router.get("/by-status")
def by_status(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    rows = (db.query(Complaint.status, func.count(Complaint.id).label("count"))
            .group_by(Complaint.status).all())
    return [{"status": r.status, "count": r.count} for r in rows]


@router.get("/by-department")
def by_department(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    rows = (db.query(Complaint.department, func.count(Complaint.id).label("count"))
            .filter(Complaint.department.isnot(None))
            .group_by(Complaint.department).order_by(func.count(Complaint.id).desc()).all())
    return [{"department": r.department, "count": r.count} for r in rows]


@router.get("/by-city")
def by_city(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    rows = (db.query(Complaint.city, func.count(Complaint.id).label("count"))
            .filter(Complaint.city.isnot(None))
            .group_by(Complaint.city).order_by(func.count(Complaint.id).desc()).limit(20).all())
    return [{"city": r.city, "count": r.count} for r in rows]


@router.get("/by-ward")
def by_ward(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    rows = (db.query(Complaint.ward, func.count(Complaint.id).label("count"))
            .filter(Complaint.ward.isnot(None))
            .group_by(Complaint.ward).order_by(func.count(Complaint.id).desc()).limit(20).all())
    return [{"ward": r.ward, "count": r.count} for r in rows]


@router.get("/monthly-trend")
def monthly_trend(db: Session = Depends(get_db), _: User = Depends(get_current_admin)):
    if _is_sqlite():
        month_expr = func.strftime("%Y-%m", Complaint.created_at)
    else:
        month_expr = func.to_char(Complaint.created_at, "YYYY-MM")
    rows = (db.query(month_expr.label("month"), func.count(Complaint.id).label("count"))
            .group_by(month_expr).order_by(month_expr).all())
    return [{"month": r.month, "count": r.count} for r in rows]
