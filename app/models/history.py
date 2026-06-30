from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base


class ComplaintHistory(Base):
    __tablename__ = "complaint_history"

    id           = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=False)
    changed_by   = Column(Integer, ForeignKey("users.id"), nullable=False)
    old_status   = Column(String(50), nullable=True)
    new_status   = Column(String(50), nullable=True)
    note         = Column(Text, nullable=True)
    created_at   = Column(DateTime, server_default=func.now())

    complaint = relationship("Complaint", back_populates="history")
    user      = relationship("User")
