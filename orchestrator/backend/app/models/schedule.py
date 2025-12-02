from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime

from app.core.database import Base


class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id"), nullable=False)
    name = Column(String(255), nullable=False)

    # Cron expression or interval
    schedule_type = Column(String(20), default="cron")  # cron, interval
    cron_expression = Column(String(100), nullable=True)  # e.g., "0 9 * * *"
    interval_seconds = Column(Integer, nullable=True)  # For interval type

    is_active = Column(Boolean, default=True)
    timezone = Column(String(50), default="UTC")

    # Last run info
    last_run_at = Column(DateTime, nullable=True)
    next_run_at = Column(DateTime, nullable=True)

    # Config overrides for scheduled runs
    config = Column(JSON, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    workflow = relationship("Workflow", back_populates="schedules")
