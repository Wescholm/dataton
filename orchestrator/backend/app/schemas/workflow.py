from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class TaskType(str, Enum):
    PYTHON_SCRIPT = "python_script"
    PYTHON_FUNCTION = "python_function"
    SHELL_COMMAND = "shell_command"
    HTTP_REQUEST = "http_request"


class TaskDependencyCreate(BaseModel):
    depends_on_id: int


class TaskBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    task_type: TaskType = TaskType.PYTHON_SCRIPT
    command: Optional[str] = None
    script_path: Optional[str] = None
    function_name: Optional[str] = None
    working_dir: Optional[str] = None
    env_vars: Dict[str, str] = Field(default_factory=dict)
    args: List[str] = Field(default_factory=list)
    kwargs: Dict[str, Any] = Field(default_factory=dict)
    timeout: int = 3600
    max_retries: int = 3
    retry_delay: int = 60
    position_x: int = 0
    position_y: int = 0


class TaskCreate(TaskBase):
    dependency_ids: List[int] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    task_type: Optional[TaskType] = None
    command: Optional[str] = None
    script_path: Optional[str] = None
    function_name: Optional[str] = None
    working_dir: Optional[str] = None
    env_vars: Optional[Dict[str, str]] = None
    args: Optional[List[str]] = None
    kwargs: Optional[Dict[str, Any]] = None
    timeout: Optional[int] = None
    max_retries: Optional[int] = None
    retry_delay: Optional[int] = None
    position_x: Optional[int] = None
    position_y: Optional[int] = None
    dependency_ids: Optional[List[int]] = None


class TaskResponse(TaskBase):
    id: int
    workflow_id: int
    dependency_ids: List[int] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WorkflowBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    is_active: bool = True
    max_retries: int = 3
    retry_delay: int = 60
    timeout: int = 3600
    config: Dict[str, Any] = Field(default_factory=dict)


class WorkflowCreate(WorkflowBase):
    tasks: List[TaskCreate] = Field(default_factory=list)


class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    max_retries: Optional[int] = None
    retry_delay: Optional[int] = None
    timeout: Optional[int] = None
    config: Optional[Dict[str, Any]] = None


class WorkflowResponse(WorkflowBase):
    id: int
    tasks: List[TaskResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WorkflowListResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    is_active: bool
    task_count: int = 0
    last_run_status: Optional[str] = None
    last_run_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
