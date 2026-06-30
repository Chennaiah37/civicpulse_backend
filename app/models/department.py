from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base


class Department(Base):
    __tablename__ = "departments"

    id          = Column(Integer, primary_key=True, index=True)
    name        = Column(String(200), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    head_name   = Column(String(200), nullable=True)
    email       = Column(String(255), nullable=True)
    phone       = Column(String(20), nullable=True)
    is_active   = Column(Boolean, default=True)
    created_at  = Column(DateTime, server_default=func.now())

    # Relationships
    officers    = relationship("User", back_populates="department")
    complaints  = relationship("Complaint", back_populates="dept_obj")
