from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, event
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime, timezone
import enum
from app.db.database import Base


class ComplaintCategory(str, enum.Enum):
    garbage          = "Garbage"
    pothole          = "Pothole"
    water_leakage    = "Water Leakage"
    streetlight      = "Streetlight"
    sewage           = "Sewage"
    road_damage      = "Road Damage"
    noise_pollution  = "Noise Pollution"
    other            = "Other"


class Priority(str, enum.Enum):
    low    = "Low"
    medium = "Medium"
    high   = "High"


class ComplaintStatus(str, enum.Enum):
    pending     = "Pending"
    assigned    = "Assigned"
    in_progress = "In Progress"
    resolved    = "Resolved"
    rejected    = "Rejected"


class Complaint(Base):
    __tablename__ = "complaints"

    id          = Column(Integer, primary_key=True, index=True)
    title       = Column(String(300), nullable=False)
    description = Column(Text, nullable=False)

    # Location
    address   = Column(String(500), nullable=True)
    latitude  = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    ward      = Column(String(100), nullable=True)
    city      = Column(String(100), nullable=True)

    # ML
    category              = Column(String(100), nullable=True)
    priority              = Column(String(20), default=Priority.medium)
    ml_confidence         = Column(Float, nullable=True)
    image_analysis_result = Column(Text, nullable=True)

    # File
    image_path = Column(String(500), nullable=True)

    # Workflow
    status        = Column(String(50), default=ComplaintStatus.pending)
    department    = Column(String(200), nullable=True)
    dept_id       = Column(Integer, ForeignKey("departments.id"), nullable=True)
    admin_note    = Column(Text, nullable=True)
    progress_note = Column(Text, nullable=True)

    # Assignments
    citizen_id  = Column(Integer, ForeignKey("users.id"), nullable=False)
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    officer_id  = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Timestamps
    created_at  = Column(DateTime, server_default=func.now())
    updated_at  = Column(DateTime, server_default=func.now())
    resolved_at = Column(DateTime, nullable=True)

    # Relationships
    citizen    = relationship("User", back_populates="complaints", foreign_keys=[citizen_id])
    admin      = relationship("User", foreign_keys=[assigned_by])
    officer    = relationship("User", back_populates="assigned_complaints", foreign_keys=[officer_id])
    dept_obj   = relationship("Department", back_populates="complaints")
    notifications = relationship("Notification", back_populates="complaint")
    history    = relationship("ComplaintHistory", back_populates="complaint", order_by="ComplaintHistory.id")


# SQLite-compatible updated_at auto-update via SQLAlchemy ORM event
@event.listens_for(Complaint, "before_update")
def update_complaint_timestamp(mapper, connection, target):
    target.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
