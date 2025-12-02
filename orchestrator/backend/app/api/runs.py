from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from typing import List, Optional
from datetime import datetime, timedelta

from app.core.database import get_db
from app.models import WorkflowRun, TaskRun, ProcessLog, Workflow, Task
from app.models.execution import RunStatus
from app.schemas.execution import (
    WorkflowRunResponse, WorkflowRunListResponse,
    TaskRunResponse, ProcessLogResponse
)
from app.services.process_manager import process_manager

router = APIRouter()


@router.get("", response_model=List[WorkflowRunListResponse])
async def list_runs(
    workflow_id: Optional[int] = None,
    status: Optional[RunStatus] = None,
    triggered_by: Optional[str] = None,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """List workflow runs with filters."""
    query = select(WorkflowRun).options(
        selectinload(WorkflowRun.workflow),
        selectinload(WorkflowRun.task_runs)
    )

    if workflow_id:
        query = query.where(WorkflowRun.workflow_id == workflow_id)
    if status:
        query = query.where(WorkflowRun.status == status)
    if triggered_by:
        query = query.where(WorkflowRun.triggered_by == triggered_by)
    if from_date:
        query = query.where(WorkflowRun.created_at >= from_date)
    if to_date:
        query = query.where(WorkflowRun.created_at <= to_date)

    query = query.offset(skip).limit(limit).order_by(WorkflowRun.created_at.desc())

    result = await db.execute(query)
    runs = result.scalars().all()

    response = []
    for run in runs:
        completed = sum(1 for tr in run.task_runs if tr.status == RunStatus.SUCCESS)
        failed = sum(1 for tr in run.task_runs if tr.status == RunStatus.FAILED)

        response.append(WorkflowRunListResponse(
            id=run.id,
            workflow_id=run.workflow_id,
            workflow_name=run.workflow.name,
            status=run.status,
            triggered_by=run.triggered_by,
            started_at=run.started_at,
            finished_at=run.finished_at,
            duration=run.duration,
            task_count=len(run.task_runs),
            tasks_completed=completed,
            tasks_failed=failed,
            created_at=run.created_at
        ))

    return response


@router.get("/{run_id}", response_model=WorkflowRunResponse)
async def get_run(
    run_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a workflow run by ID with all task runs."""
    result = await db.execute(
        select(WorkflowRun)
        .options(
            selectinload(WorkflowRun.workflow),
            selectinload(WorkflowRun.task_runs).selectinload(TaskRun.task)
        )
        .where(WorkflowRun.id == run_id)
    )
    run = result.scalar_one_or_none()

    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    task_runs = [
        TaskRunResponse(
            id=tr.id,
            task_id=tr.task_id,
            task_name=tr.task.name,
            status=tr.status,
            attempt=tr.attempt,
            pid=tr.pid,
            started_at=tr.started_at,
            finished_at=tr.finished_at,
            duration=tr.duration,
            exit_code=tr.exit_code,
            error_message=tr.error_message,
            cpu_percent=tr.cpu_percent,
            memory_mb=tr.memory_mb,
            created_at=tr.created_at
        )
        for tr in run.task_runs
    ]

    return WorkflowRunResponse(
        id=run.id,
        workflow_id=run.workflow_id,
        workflow_name=run.workflow.name,
        status=run.status,
        triggered_by=run.triggered_by,
        started_at=run.started_at,
        finished_at=run.finished_at,
        duration=run.duration,
        error_message=run.error_message,
        config=run.config or {},
        task_runs=task_runs,
        created_at=run.created_at
    )


@router.post("/{run_id}/cancel")
async def cancel_run(
    run_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Cancel a running workflow."""
    run = await db.get(WorkflowRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    if run.status not in [RunStatus.PENDING, RunStatus.RUNNING]:
        raise HTTPException(status_code=400, detail="Run is not active")

    # Kill all running processes
    result = await db.execute(
        select(TaskRun).where(
            TaskRun.workflow_run_id == run_id,
            TaskRun.status == RunStatus.RUNNING
        )
    )
    task_runs = result.scalars().all()

    for task_run in task_runs:
        await process_manager.kill_process(task_run.id)
        task_run.status = RunStatus.CANCELLED
        task_run.finished_at = datetime.utcnow()

    run.status = RunStatus.CANCELLED
    run.finished_at = datetime.utcnow()
    if run.started_at:
        run.duration = (run.finished_at - run.started_at).total_seconds()

    await db.commit()
    return {"message": "Run cancelled"}


@router.get("/{run_id}/tasks/{task_run_id}/logs", response_model=List[ProcessLogResponse])
async def get_task_logs(
    run_id: int,
    task_run_id: int,
    stream: Optional[str] = None,
    level: Optional[str] = None,
    skip: int = 0,
    limit: int = 1000,
    db: AsyncSession = Depends(get_db)
):
    """Get logs for a task run."""
    # Verify task run exists and belongs to the run
    task_run = await db.execute(
        select(TaskRun).where(
            TaskRun.id == task_run_id,
            TaskRun.workflow_run_id == run_id
        )
    )
    task_run = task_run.scalar_one_or_none()

    if not task_run:
        raise HTTPException(status_code=404, detail="Task run not found")

    query = select(ProcessLog).where(ProcessLog.task_run_id == task_run_id)

    if stream:
        query = query.where(ProcessLog.stream == stream)
    if level:
        query = query.where(ProcessLog.level == level)

    query = query.offset(skip).limit(limit).order_by(ProcessLog.timestamp)

    result = await db.execute(query)
    logs = result.scalars().all()

    return [
        ProcessLogResponse(
            id=log.id,
            timestamp=log.timestamp,
            level=log.level,
            stream=log.stream,
            message=log.message
        )
        for log in logs
    ]


@router.get("/stats/summary")
async def get_run_stats(
    days: int = 7,
    db: AsyncSession = Depends(get_db)
):
    """Get run statistics for the last N days."""
    from_date = datetime.utcnow() - timedelta(days=days)

    # Total runs by status
    result = await db.execute(
        select(WorkflowRun.status, func.count(WorkflowRun.id))
        .where(WorkflowRun.created_at >= from_date)
        .group_by(WorkflowRun.status)
    )
    status_counts = dict(result.all())

    # Average duration by workflow
    result = await db.execute(
        select(Workflow.name, func.avg(WorkflowRun.duration))
        .join(WorkflowRun.workflow)
        .where(WorkflowRun.created_at >= from_date, WorkflowRun.duration.isnot(None))
        .group_by(Workflow.id)
    )
    avg_durations = dict(result.all())

    # Runs per day
    result = await db.execute(
        select(
            func.date(WorkflowRun.created_at),
            func.count(WorkflowRun.id)
        )
        .where(WorkflowRun.created_at >= from_date)
        .group_by(func.date(WorkflowRun.created_at))
    )
    runs_per_day = {str(date): count for date, count in result.all()}

    return {
        "status_counts": {k.value if hasattr(k, 'value') else k: v for k, v in status_counts.items()},
        "average_durations": avg_durations,
        "runs_per_day": runs_per_day,
        "total_runs": sum(status_counts.values()),
        "success_rate": status_counts.get(RunStatus.SUCCESS, 0) / max(sum(status_counts.values()), 1) * 100
    }
