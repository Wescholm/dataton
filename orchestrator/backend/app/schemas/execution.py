from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"
    RETRYING = "retrying"


class WorkflowRunCreate(BaseModel):
    config: Dict[str, Any] = Field(default_factory=dict)


class ProcessLogResponse(BaseModel):
    id: int
    timestamp: datetime
    level: str
    stream: str
    message: str

    class Config:
        from_attributes = True


class TaskRunResponse(BaseModel):
    id: int
    task_id: int
    task_name: str
    status: RunStatus
    attempt: int
    pid: Optional[int] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration: Optional[float] = None
    exit_code: Optional[int] = None
    error_message: Optional[str] = None
    cpu_percent: Optional[float] = None
    memory_mb: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True


class WorkflowRunResponse(BaseModel):
    id: int
    workflow_id: int
    workflow_name: str
    status: RunStatus
    triggered_by: str
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration: Optional[float] = None
    error_message: Optional[str] = None
    config: Dict[str, Any] = Field(default_factory=dict)
    task_runs: List[TaskRunResponse] = Field(default_factory=list)
    created_at: datetime

    class Config:
        from_attributes = True


class WorkflowRunListResponse(BaseModel):
    id: int
    workflow_id: int
    workflow_name: str
    status: RunStatus
    triggered_by: str
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration: Optional[float] = None
    task_count: int = 0
    tasks_completed: int = 0
    tasks_failed: int = 0
    created_at: datetime

    class Config:
        from_attributes = True
