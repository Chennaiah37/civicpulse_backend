from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.models.user import User
from app.schemas.user import UserOut, UserRoleUpdate
from app.core.security import get_current_admin, get_current_superadmin

router = APIRouter(prefix="/admin", tags=["Admin"])


# ─── Admin: list users ────────────────────────────────────────
@router.get("/users", response_model=list[UserOut])
def list_users(
    page:      int          = Query(1, ge=1),
    page_size: int          = Query(20, ge=1, le=100),
    role:      str          = Query(None),
    db:        Session      = Depends(get_db),
    _:         User         = Depends(get_current_admin),
):
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    return q.order_by(User.created_at.desc()).offset((page-1)*page_size).limit(page_size).all()


# ─── Admin: list department officers only ────────────────────
@router.get("/officers", response_model=list[UserOut])
def list_officers(
    dept_id: int    = Query(None),
    db:      Session = Depends(get_db),
    _:       User    = Depends(get_current_admin),
):
    q = db.query(User).filter(User.role == "department_officer")
    if dept_id:
        q = q.filter(User.department_id == dept_id)
    return q.all()


# ─── SuperAdmin: update role ──────────────────────────────────
@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    db:      Session = Depends(get_db),
    me:      User    = Depends(get_current_superadmin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    if user.id == me.id:
        raise HTTPException(400, "Cannot change your own role")
    user.role          = payload.role
    user.department_id = payload.department_id
    db.commit()
    return {"detail": f"{user.email} role set to {payload.role}"}


# ─── SuperAdmin: toggle active ────────────────────────────────
@router.patch("/users/{user_id}/toggle-active")
def toggle_user_active(
    user_id: int,
    db:      Session = Depends(get_db),
    me:      User    = Depends(get_current_superadmin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    if user.id == me.id:
        raise HTTPException(400, "Cannot deactivate yourself")
    user.is_active = not user.is_active
    db.commit()
    return {"detail": f"{user.email} {'activated' if user.is_active else 'deactivated'}"}


# ─── SuperAdmin: delete user ──────────────────────────────────
@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db:      Session = Depends(get_db),
    me:      User    = Depends(get_current_superadmin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "User not found")
    if user.id == me.id:
        raise HTTPException(400, "Cannot delete yourself")
    db.delete(user)
    db.commit()
    return {"detail": f"User {user.email} deleted"}
