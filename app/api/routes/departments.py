from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.models.department import Department
from app.models.user import User
from app.schemas.department import DepartmentCreate, DepartmentUpdate, DepartmentOut
from app.core.security import get_current_user, get_current_superadmin

router = APIRouter(prefix="/departments", tags=["Departments"])


# ── Any logged-in user can READ departments ───────────────────
# Officers need this to know their own department info.
# Admins need it to populate the assign dropdown.
@router.get("/", response_model=list[DepartmentOut])
def list_departments(
    db: Session = Depends(get_db),
    _:  User    = Depends(get_current_user),
):
    return db.query(Department).order_by(Department.name).all()


# ── Only SuperAdmin can CREATE / UPDATE / DELETE ──────────────
@router.post("/", response_model=DepartmentOut, status_code=201)
def create_department(
    payload: DepartmentCreate,
    db:      Session = Depends(get_db),
    _:       User    = Depends(get_current_superadmin),
):
    if db.query(Department).filter(Department.name == payload.name).first():
        raise HTTPException(400, "Department with this name already exists")
    dept = Department(**payload.model_dump())
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


@router.patch("/{dept_id}", response_model=DepartmentOut)
def update_department(
    dept_id: int,
    payload: DepartmentUpdate,
    db:      Session = Depends(get_db),
    _:       User    = Depends(get_current_superadmin),
):
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(404, "Department not found")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(dept, k, v)
    db.commit()
    db.refresh(dept)
    return dept


@router.delete("/{dept_id}")
def delete_department(
    dept_id: int,
    db:      Session = Depends(get_db),
    _:       User    = Depends(get_current_superadmin),
):
    dept = db.query(Department).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(404, "Department not found")
    db.delete(dept)
    db.commit()
    return {"detail": f"Department '{dept.name}' deleted"}
