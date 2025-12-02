from sqlalchemy import Column, Integer, String, Text, DateTime, Float, ForeignKey, JSON, Enum as SQLEnum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.core.database import Base


class RunStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"
    RETRYING = "retrying"


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id"), nullable=False)
    status = Column(SQLEnum(RunStatus), default=RunStatus.PENDING)
    triggered_by = Column(String(50), default="manual")  # manual, schedule, api

    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    duration = Column(Float, nullable=True)  # seconds

    error_message = Column(Text, nullable=True)
    config = Column(JSON, default=dict)  # Runtime config overrides

    created_at = Column(DateTime, default=datetime.utcnow)

    workflow = relationship("Workflow", back_populates="runs")
    task_runs = relationship("TaskRun", back_populates="workflow_run", cascade="all, delete-orphan")


class TaskRun(Base):
    __tablename__ = "task_runs"

    id = Column(Integer, primary_key=True, index=True)
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id"), nullable=False)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)

    status = Column(SQLEnum(RunStatus), default=RunStatus.PENDING)
    attempt = Column(Integer, default=1)
    pid = Column(Integer, nullable=True)  # Process ID when running

    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    duration = Column(Float, nullable=True)

    exit_code = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)

    # Resource usage
    cpu_percent = Column(Float, nullable=True)
    memory_mb = Column(Float, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    workflow_run = relationship("WorkflowRun", back_populates="task_runs")
    task = relationship("Task", back_populates="runs")
    logs = relationship("ProcessLog", back_populates="task_run", cascade="all, delete-orphan")


class ProcessLog(Base):
    __tablename__ = "process_logs"

    id = Column(Integer, primary_key=True, index=True)
    task_run_id = Column(Integer, ForeignKey("task_runs.id"), nullable=False)

    timestamp = Column(DateTime, default=datetime.utcnow)
    level = Column(String(20), default="INFO")  # INFO, WARNING, ERROR, DEBUG
    stream = Column(String(10), default="stdout")  # stdout, stderr
    message = Column(Text, nullable=False)

    task_run = relationship("TaskRun", back_populates="logs")
