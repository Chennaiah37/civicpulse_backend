from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, event
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime, timezone
import enum
from app.db.database import Base


class UserRole(str, enum.Enum):
    citizen            = "citizen"
    admin              = "admin"
    department_officer = "department_officer"
    superadmin         = "superadmin"


class User(Base):
    __tablename__ = "users"

    id              = Column(Integer, primary_key=True, index=True)
    full_name       = Column(String(200), nullable=False)
    email           = Column(String(255), unique=True, index=True, nullable=False)
    phone           = Column(String(20), nullable=True)
    hashed_password = Column(String(255), nullable=False)
    role            = Column(String(50), default=UserRole.citizen, nullable=False)
    department_id   = Column(Integer, ForeignKey("departments.id"), nullable=True)
    is_active       = Column(Boolean, default=True)
    created_at      = Column(DateTime, server_default=func.now())
    updated_at      = Column(DateTime, server_default=func.now())

    # Relationships
    complaints          = relationship("Complaint", back_populates="citizen", foreign_keys="Complaint.citizen_id")
    assigned_complaints = relationship("Complaint", back_populates="officer", foreign_keys="Complaint.officer_id")
    notifications       = relationship("Notification", back_populates="user")
    department          = relationship("Department", back_populates="officers")


@event.listens_for(User, "before_update")
def update_user_timestamp(mapper, connection, target):
    target.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
