from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
import psutil
from datetime import datetime

from app.core.database import get_db
from app.core.config import settings
from app.models import Workflow, WorkflowRun, Schedule
from app.models.execution import RunStatus
from app.services.process_manager import process_manager
from app.services.websocket_manager import ws_manager
from app.services.scheduler import scheduler_service

router = APIRouter()


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.APP_VERSION
    }


@router.get("/status")
async def system_status(db: AsyncSession = Depends(get_db)):
    """Get overall system status."""
    # Database stats
    workflow_count = await db.execute(select(func.count(Workflow.id)))
    workflow_count = workflow_count.scalar()

    active_runs = await db.execute(
        select(func.count(WorkflowRun.id)).where(
            WorkflowRun.status.in_([RunStatus.PENDING, RunStatus.RUNNING])
        )
    )
    active_runs = active_runs.scalar()

    active_schedules = await db.execute(
        select(func.count(Schedule.id)).where(Schedule.is_active == True)
    )
    active_schedules = active_schedules.scalar()

    # System resources
    cpu_percent = psutil.cpu_percent()
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')

    return {
        "orchestrator": {
            "workflows": workflow_count,
            "active_runs": active_runs,
            "active_schedules": active_schedules,
            "running_processes": process_manager.active_count,
            "max_processes": settings.MAX_CONCURRENT_PROCESSES,
            "websocket_connections": ws_manager.connection_count
        },
        "system": {
            "cpu_percent": cpu_percent,
            "memory": {
                "total_gb": round(memory.total / (1024**3), 2),
                "used_gb": round(memory.used / (1024**3), 2),
                "percent": memory.percent
            },
            "disk": {
                "total_gb": round(disk.total / (1024**3), 2),
                "used_gb": round(disk.used / (1024**3), 2),
                "percent": round(disk.percent, 1)
            }
        },
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/processes")
async def list_processes():
    """List all running processes."""
    processes = process_manager.get_all_processes()
    return [
        {
            "task_run_id": info.task_run_id,
            "pid": info.pid,
            "started_at": info.started_at.isoformat(),
            "cpu_percent": info.cpu_percent,
            "memory_mb": info.memory_mb,
            "stdout_lines": len(info.stdout_buffer),
            "stderr_lines": len(info.stderr_buffer)
        }
        for info in processes.values()
    ]


@router.post("/processes/{task_run_id}/kill")
async def kill_process(task_run_id: int):
    """Kill a specific process."""
    success = await process_manager.kill_process(task_run_id)
    if success:
        return {"message": f"Process for task run {task_run_id} killed"}
    else:
        return {"message": f"Process for task run {task_run_id} not found or already stopped"}


@router.get("/scheduled-jobs")
async def list_scheduled_jobs():
    """List all scheduled jobs."""
    jobs = scheduler_service.get_all_jobs()
    return [
        {
            "id": job.id,
            "name": job.name,
            "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
            "trigger": str(job.trigger)
        }
        for job in jobs
    ]
