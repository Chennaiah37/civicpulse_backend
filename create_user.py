"""
CivicPulse — User Creation CLI
================================
Creates any role user directly into the SQLite database.

Usage:
    python create_user.py

Roles available:
    citizen | admin | department_officer | superadmin
"""

import sys
import os

# Make sure app imports work from this directory
sys.path.insert(0, os.path.dirname(__file__))

from app.db.database import SessionLocal, create_tables
from app.models import Department, User, Complaint, ComplaintHistory, Notification  # noqa: registers all models
from app.models.user import User as UserModel
from app.models.department import Department as DeptModel
from app.core.security import get_password_hash

ROLES = ["citizen", "admin", "department_officer", "superadmin"]
VALID_COLORS = {
    "citizen":            "\033[94m",   # blue
    "admin":              "\033[93m",   # yellow
    "department_officer": "\033[96m",   # cyan
    "superadmin":         "\033[91m",   # red
}
RESET = "\033[0m"
GREEN = "\033[92m"
RED   = "\033[91m"
BOLD  = "\033[1m"


def ask(prompt, required=True, secret=False):
    import getpass
    while True:
        val = (getpass.getpass(prompt) if secret else input(prompt)).strip()
        if val or not required:
            return val
        print(f"  {RED}This field is required.{RESET}")


def pick_role():
    print(f"\n{BOLD}Select role:{RESET}")
    for i, r in enumerate(ROLES, 1):
        color = VALID_COLORS[r]
        print(f"  {i}. {color}{r}{RESET}")
    while True:
        choice = input("Enter number (1-4): ").strip()
        if choice in {"1", "2", "3", "4"}:
            return ROLES[int(choice) - 1]
        print(f"  {RED}Enter 1, 2, 3 or 4.{RESET}")


def pick_department(db):
    depts = db.query(DeptModel).filter(DeptModel.is_active == True).order_by(DeptModel.name).all()
    if not depts:
        print(f"  {RED}No departments found. Create one first via the API or add dept_id=None.{RESET}")
        return None
    print(f"\n{BOLD}Select department for this officer:{RESET}")
    for i, d in enumerate(depts, 1):
        print(f"  {i}. {d.name}")
    print(f"  0. None (assign later via admin panel)")
    while True:
        choice = input(f"Enter number (0-{len(depts)}): ").strip()
        if choice == "0":
            return None
        if choice.isdigit() and 1 <= int(choice) <= len(depts):
            return depts[int(choice) - 1].id
        print(f"  {RED}Invalid choice.{RESET}")


def main():
    print(f"\n{BOLD}{'='*50}")
    print("  CivicPulse — Create User")
    print(f"{'='*50}{RESET}")

    # Ensure tables exist
    create_tables()
    db = SessionLocal()

    try:
        role = pick_role()

        print(f"\n{BOLD}Enter details for new {VALID_COLORS[role]}{role}{RESET}{BOLD}:{RESET}")
        full_name = ask("  Full name     : ")
        email     = ask("  Email         : ").lower()
        phone     = ask("  Phone (optional, press Enter to skip): ", required=False)

        # Check duplicate email
        existing = db.query(UserModel).filter(UserModel.email == email).first()
        if existing:
            print(f"\n  {RED}A user with email '{email}' already exists (role: {existing.role}).{RESET}")
            sys.exit(1)

        password = ask("  Password      : ", secret=True)
        confirm  = ask("  Confirm pass  : ", secret=True)
        if password != confirm:
            print(f"\n  {RED}Passwords do not match.{RESET}")
            sys.exit(1)

        dept_id = None
        if role == "department_officer":
            dept_id = pick_department(db)

        user = UserModel(
            full_name=full_name,
            email=email,
            phone=phone or None,
            hashed_password=get_password_hash(password),
            role=role,
            department_id=dept_id,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        color = VALID_COLORS[role]
        print(f"\n{GREEN}{'='*50}")
        print(f"  ✅ User created successfully!")
        print(f"{'='*50}{RESET}")
        print(f"  ID       : {user.id}")
        print(f"  Name     : {user.full_name}")
        print(f"  Email    : {user.email}")
        print(f"  Role     : {color}{user.role}{RESET}")
        if dept_id:
            dept = db.query(DeptModel).filter(DeptModel.id == dept_id).first()
            print(f"  Dept     : {dept.name if dept else dept_id}")
        print()

    except KeyboardInterrupt:
        print(f"\n\n  {RED}Cancelled.{RESET}\n")
    finally:
        db.close()


if __name__ == "__main__":
    main()
