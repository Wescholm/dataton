from pydantic import BaseModel
from typing import Any, Optional
from datetime import datetime
from enum import Enum


class WSMessageType(str, Enum):
    # Connection
    CONNECTED = "connected"
    HEARTBEAT = "heartbeat"

    # Workflow events
    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_FAILED = "workflow_failed"
    WORKFLOW_CANCELLED = "workflow_cancelled"

    # Task events
    TASK_STARTED = "task_started"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    TASK_RETRYING = "task_retrying"

    # Process events
    PROCESS_OUTPUT = "process_output"
    PROCESS_METRICS = "process_metrics"

    # System events
    SYSTEM_STATUS = "system_status"
    ERROR = "error"


class WSMessage(BaseModel):
    type: WSMessageType
    timestamp: datetime = None
    workflow_run_id: Optional[int] = None
    task_run_id: Optional[int] = None
    data: Any = None

    def __init__(self, **data):
        if data.get("timestamp") is None:
            data["timestamp"] = datetime.utcnow()
        super().__init__(**data)
