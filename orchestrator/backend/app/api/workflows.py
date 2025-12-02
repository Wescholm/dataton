from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from typing import List, Optional
import asyncio

from app.core.database import get_db
from app.models import Workflow, Task, TaskDependency, WorkflowRun
from app.models.execution import RunStatus
from app.schemas.workflow import (
    WorkflowCreate, WorkflowUpdate, WorkflowResponse, WorkflowListResponse,
    TaskCreate, TaskUpdate, TaskResponse
)
from app.schemas.execution import WorkflowRunCreate, WorkflowRunResponse
from app.services.workflow_executor import WorkflowExecutor

router = APIRouter()


@router.get("", response_model=List[WorkflowListResponse])
async def list_workflows(
    skip: int = 0,
    limit: int = 100,
    is_active: Optional[bool] = None,
    db: AsyncSession = Depends(get_db)
):
    """List all workflows."""
    query = select(Workflow).options(selectinload(Workflow.tasks), selectinload(Workflow.runs))

    if is_active is not None:
        query = query.where(Workflow.is_active == is_active)

    query = query.offset(skip).limit(limit).order_by(Workflow.updated_at.desc())
    result = await db.execute(query)
    workflows = result.scalars().all()

    response = []
    for wf in workflows:
        last_run = None
        if wf.runs:
            last_run = max(wf.runs, key=lambda r: r.created_at)

        response.append(WorkflowListResponse(
            id=wf.id,
            name=wf.name,
            description=wf.description,
            is_active=wf.is_active,
            task_count=len(wf.tasks),
            last_run_status=last_run.status.value if last_run else None,
            last_run_at=last_run.created_at if last_run else None,
            created_at=wf.created_at,
            updated_at=wf.updated_at
        ))

    return response


@router.post("", response_model=WorkflowResponse)
async def create_workflow(
    workflow_in: WorkflowCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new workflow with tasks."""
    # Check for duplicate name
    existing = await db.execute(select(Workflow).where(Workflow.name == workflow_in.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Workflow with this name already exists")

    workflow = Workflow(
        name=workflow_in.name,
        description=workflow_in.description,
        is_active=workflow_in.is_active,
        max_retries=workflow_in.max_retries,
        retry_delay=workflow_in.retry_delay,
        timeout=workflow_in.timeout,
        config=workflow_in.config
    )
    db.add(workflow)
    await db.flush()

    # Create tasks
    task_map = {}  # temp_index -> task
    for i, task_in in enumerate(workflow_in.tasks):
        task = Task(
            workflow_id=workflow.id,
            name=task_in.name,
            description=task_in.description,
            task_type=task_in.task_type.value,
            command=task_in.command,
            script_path=task_in.script_path,
            function_name=task_in.function_name,
            working_dir=task_in.working_dir,
            env_vars=task_in.env_vars,
            args=task_in.args,
            kwargs=task_in.kwargs,
            timeout=task_in.timeout,
            max_retries=task_in.max_retries,
            retry_delay=task_in.retry_delay,
            position_x=task_in.position_x,
            position_y=task_in.position_y
        )
        db.add(task)
        await db.flush()
        task_map[i] = task

    # Create dependencies (using indices as temporary IDs)
    for i, task_in in enumerate(workflow_in.tasks):
        for dep_idx in task_in.dependency_ids:
            if dep_idx < len(task_map):
                dep = TaskDependency(
                    task_id=task_map[i].id,
                    depends_on_id=task_map[dep_idx].id
                )
                db.add(dep)

    await db.commit()
    await db.refresh(workflow)

    return await get_workflow(workflow.id, db)


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a workflow by ID."""
    result = await db.execute(
        select(Workflow)
        .options(selectinload(Workflow.tasks).selectinload(Task.dependencies))
        .where(Workflow.id == workflow_id)
    )
    workflow = result.scalar_one_or_none()

    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Build response with dependency IDs
    tasks = []
    for task in workflow.tasks:
        dep_ids = [dep.depends_on_id for dep in task.dependencies]
        tasks.append(TaskResponse(
            id=task.id,
            workflow_id=task.workflow_id,
            name=task.name,
            description=task.description,
            task_type=task.task_type,
            command=task.command,
            script_path=task.script_path,
            function_name=task.function_name,
            working_dir=task.working_dir,
            env_vars=task.env_vars or {},
            args=task.args or [],
            kwargs=task.kwargs or {},
            timeout=task.timeout,
            max_retries=task.max_retries,
            retry_delay=task.retry_delay,
            position_x=task.position_x,
            position_y=task.position_y,
            dependency_ids=dep_ids,
            created_at=task.created_at,
            updated_at=task.updated_at
        ))

    return WorkflowResponse(
        id=workflow.id,
        name=workflow.name,
        description=workflow.description,
        is_active=workflow.is_active,
        max_retries=workflow.max_retries,
        retry_delay=workflow.retry_delay,
        timeout=workflow.timeout,
        config=workflow.config or {},
        tasks=tasks,
        created_at=workflow.created_at,
        updated_at=workflow.updated_at
    )


@router.put("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: int,
    workflow_in: WorkflowUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update a workflow."""
    workflow = await db.get(Workflow, workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    update_data = workflow_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(workflow, field, value)

    await db.commit()
    return await get_workflow(workflow_id, db)


@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a workflow."""
    workflow = await db.get(Workflow, workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    await db.delete(workflow)
    await db.commit()
    return {"message": "Workflow deleted"}


# Task endpoints
@router.post("/{workflow_id}/tasks", response_model=TaskResponse)
async def create_task(
    workflow_id: int,
    task_in: TaskCreate,
    db: AsyncSession = Depends(get_db)
):
    """Add a task to a workflow."""
    workflow = await db.get(Workflow, workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    task = Task(
        workflow_id=workflow_id,
        name=task_in.name,
        description=task_in.description,
        task_type=task_in.task_type.value,
        command=task_in.command,
        script_path=task_in.script_path,
        function_name=task_in.function_name,
        working_dir=task_in.working_dir,
        env_vars=task_in.env_vars,
        args=task_in.args,
        kwargs=task_in.kwargs,
        timeout=task_in.timeout,
        max_retries=task_in.max_retries,
        retry_delay=task_in.retry_delay,
        position_x=task_in.position_x,
        position_y=task_in.position_y
    )
    db.add(task)
    await db.flush()

    # Add dependencies
    for dep_id in task_in.dependency_ids:
        dep_task = await db.get(Task, dep_id)
        if dep_task and dep_task.workflow_id == workflow_id:
            dep = TaskDependency(task_id=task.id, depends_on_id=dep_id)
            db.add(dep)

    await db.commit()
    await db.refresh(task)

    return TaskResponse(
        id=task.id,
        workflow_id=task.workflow_id,
        name=task.name,
        description=task.description,
        task_type=task.task_type,
        command=task.command,
        script_path=task.script_path,
        function_name=task.function_name,
        working_dir=task.working_dir,
        env_vars=task.env_vars or {},
        args=task.args or [],
        kwargs=task.kwargs or {},
        timeout=task.timeout,
        max_retries=task.max_retries,
        retry_delay=task.retry_delay,
        position_x=task.position_x,
        position_y=task.position_y,
        dependency_ids=task_in.dependency_ids,
        created_at=task.created_at,
        updated_at=task.updated_at
    )


@router.put("/{workflow_id}/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    workflow_id: int,
    task_id: int,
    task_in: TaskUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update a task."""
    result = await db.execute(
        select(Task)
        .options(selectinload(Task.dependencies))
        .where(Task.id == task_id, Task.workflow_id == workflow_id)
    )
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    update_data = task_in.model_dump(exclude_unset=True)

    # Handle dependency updates
    if "dependency_ids" in update_data:
        dep_ids = update_data.pop("dependency_ids")
        # Remove old dependencies
        for dep in task.dependencies:
            await db.delete(dep)
        # Add new dependencies
        for dep_id in dep_ids:
            dep = TaskDependency(task_id=task.id, depends_on_id=dep_id)
            db.add(dep)

    for field, value in update_data.items():
        if value is not None:
            setattr(task, field, value)

    await db.commit()
    await db.refresh(task)

    dep_ids = [d.depends_on_id for d in task.dependencies]
    return TaskResponse(
        id=task.id,
        workflow_id=task.workflow_id,
        name=task.name,
        description=task.description,
        task_type=task.task_type,
        command=task.command,
        script_path=task.script_path,
        function_name=task.function_name,
        working_dir=task.working_dir,
        env_vars=task.env_vars or {},
        args=task.args or [],
        kwargs=task.kwargs or {},
        timeout=task.timeout,
        max_retries=task.max_retries,
        retry_delay=task.retry_delay,
        position_x=task.position_x,
        position_y=task.position_y,
        dependency_ids=dep_ids,
        created_at=task.created_at,
        updated_at=task.updated_at
    )


@router.delete("/{workflow_id}/tasks/{task_id}")
async def delete_task(
    workflow_id: int,
    task_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a task from a workflow."""
    task = await db.execute(
        select(Task).where(Task.id == task_id, Task.workflow_id == workflow_id)
    )
    task = task.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    await db.delete(task)
    await db.commit()
    return {"message": "Task deleted"}


# Run workflow
@router.post("/{workflow_id}/run", response_model=WorkflowRunResponse)
async def run_workflow(
    workflow_id: int,
    run_config: WorkflowRunCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Trigger a workflow run."""
    workflow = await db.execute(
        select(Workflow)
        .options(selectinload(Workflow.tasks))
        .where(Workflow.id == workflow_id)
    )
    workflow = workflow.scalar_one_or_none()

    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    if not workflow.is_active:
        raise HTTPException(status_code=400, detail="Workflow is not active")

    if not workflow.tasks:
        raise HTTPException(status_code=400, detail="Workflow has no tasks")

    # Create workflow run
    workflow_run = WorkflowRun(
        workflow_id=workflow_id,
        triggered_by="manual",
        config=run_config.config
    )
    db.add(workflow_run)
    await db.commit()
    await db.refresh(workflow_run)

    # Execute in background
    async def execute():
        async with async_session() as session:
            run = await session.get(WorkflowRun, workflow_run.id)
            executor = WorkflowExecutor(session)
            await executor.execute_workflow(run)

    from app.core.database import async_session
    asyncio.create_task(execute())

    return WorkflowRunResponse(
        id=workflow_run.id,
        workflow_id=workflow_run.workflow_id,
        workflow_name=workflow.name,
        status=workflow_run.status,
        triggered_by=workflow_run.triggered_by,
        started_at=workflow_run.started_at,
        finished_at=workflow_run.finished_at,
        duration=workflow_run.duration,
        error_message=workflow_run.error_message,
        config=workflow_run.config or {},
        task_runs=[],
        created_at=workflow_run.created_at
    )
