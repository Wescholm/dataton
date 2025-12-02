from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime


class ScheduleBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    schedule_type: str = "cron"
    cron_expression: Optional[str] = None
    interval_seconds: Optional[int] = None
    is_active: bool = True
    timezone: str = "UTC"
    config: Dict[str, Any] = Field(default_factory=dict)


class ScheduleCreate(ScheduleBase):
    workflow_id: int


class ScheduleUpdate(BaseModel):
    name: Optional[str] = None
    schedule_type: Optional[str] = None
    cron_expression: Optional[str] = None
    interval_seconds: Optional[int] = None
    is_active: Optional[bool] = None
    timezone: Optional[str] = None
    config: Optional[Dict[str, Any]] = None


class ScheduleResponse(ScheduleBase):
    id: int
    workflow_id: int
    workflow_name: str = ""
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
