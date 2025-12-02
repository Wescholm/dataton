from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import List

from app.core.database import get_db
from app.models import Schedule, Workflow
from app.schemas.schedule import ScheduleCreate, ScheduleUpdate, ScheduleResponse
from app.services.scheduler import scheduler_service

router = APIRouter()


@router.get("", response_model=List[ScheduleResponse])
async def list_schedules(
    workflow_id: int = None,
    is_active: bool = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """List all schedules."""
    query = select(Schedule).options(selectinload(Schedule.workflow))

    if workflow_id:
        query = query.where(Schedule.workflow_id == workflow_id)
    if is_active is not None:
        query = query.where(Schedule.is_active == is_active)

    query = query.offset(skip).limit(limit).order_by(Schedule.created_at.desc())

    result = await db.execute(query)
    schedules = result.scalars().all()

    return [
        ScheduleResponse(
            id=s.id,
            workflow_id=s.workflow_id,
            workflow_name=s.workflow.name,
            name=s.name,
            schedule_type=s.schedule_type,
            cron_expression=s.cron_expression,
            interval_seconds=s.interval_seconds,
            is_active=s.is_active,
            timezone=s.timezone,
            config=s.config or {},
            last_run_at=s.last_run_at,
            next_run_at=scheduler_service.get_next_run_time(s.id) or s.next_run_at,
            created_at=s.created_at,
            updated_at=s.updated_at
        )
        for s in schedules
    ]


@router.post("", response_model=ScheduleResponse)
async def create_schedule(
    schedule_in: ScheduleCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new schedule."""
    # Verify workflow exists
    workflow = await db.get(Workflow, schedule_in.workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Validate schedule config
    if schedule_in.schedule_type == "cron" and not schedule_in.cron_expression:
        raise HTTPException(status_code=400, detail="Cron expression required for cron schedules")
    if schedule_in.schedule_type == "interval" and not schedule_in.interval_seconds:
        raise HTTPException(status_code=400, detail="Interval seconds required for interval schedules")

    schedule = Schedule(
        workflow_id=schedule_in.workflow_id,
        name=schedule_in.name,
        schedule_type=schedule_in.schedule_type,
        cron_expression=schedule_in.cron_expression,
        interval_seconds=schedule_in.interval_seconds,
        is_active=schedule_in.is_active,
        timezone=schedule_in.timezone,
        config=schedule_in.config
    )
    db.add(schedule)
    await db.commit()
    await db.refresh(schedule)

    # Add to scheduler
    schedule.workflow = workflow
    await scheduler_service.add_schedule(schedule)

    return ScheduleResponse(
        id=schedule.id,
        workflow_id=schedule.workflow_id,
        workflow_name=workflow.name,
        name=schedule.name,
        schedule_type=schedule.schedule_type,
        cron_expression=schedule.cron_expression,
        interval_seconds=schedule.interval_seconds,
        is_active=schedule.is_active,
        timezone=schedule.timezone,
        config=schedule.config or {},
        last_run_at=schedule.last_run_at,
        next_run_at=scheduler_service.get_next_run_time(schedule.id),
        created_at=schedule.created_at,
        updated_at=schedule.updated_at
    )


@router.get("/{schedule_id}", response_model=ScheduleResponse)
async def get_schedule(
    schedule_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a schedule by ID."""
    result = await db.execute(
        select(Schedule)
        .options(selectinload(Schedule.workflow))
        .where(Schedule.id == schedule_id)
    )
    schedule = result.scalar_one_or_none()

    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")

    return ScheduleResponse(
        id=schedule.id,
        workflow_id=schedule.workflow_id,
        workflow_name=schedule.workflow.name,
        name=schedule.name,
        schedule_type=schedule.schedule_type,
        cron_expression=schedule.cron_expression,
        interval_seconds=schedule.interval_seconds,
        is_active=schedule.is_active,
        timezone=schedule.timezone,
        config=schedule.config or {},
        last_run_at=schedule.last_run_at,
        next_run_at=scheduler_service.get_next_run_time(schedule.id) or schedule.next_run_at,
        created_at=schedule.created_at,
        updated_at=schedule.updated_at
    )


@router.put("/{schedule_id}", response_model=ScheduleResponse)
async def update_schedule(
    schedule_id: int,
    schedule_in: ScheduleUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update a schedule."""
    result = await db.execute(
        select(Schedule)
        .options(selectinload(Schedule.workflow))
        .where(Schedule.id == schedule_id)
    )
    schedule = result.scalar_one_or_none()

    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")

    update_data = schedule_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(schedule, field, value)

    await db.commit()
    await db.refresh(schedule)

    # Update in scheduler
    await scheduler_service.update_schedule(schedule)

    return ScheduleResponse(
        id=schedule.id,
        workflow_id=schedule.workflow_id,
        workflow_name=schedule.workflow.name,
        name=schedule.name,
        schedule_type=schedule.schedule_type,
        cron_expression=schedule.cron_expression,
        interval_seconds=schedule.interval_seconds,
        is_active=schedule.is_active,
        timezone=schedule.timezone,
        config=schedule.config or {},
        last_run_at=schedule.last_run_at,
        next_run_at=scheduler_service.get_next_run_time(schedule.id),
        created_at=schedule.created_at,
        updated_at=schedule.updated_at
    )


@router.delete("/{schedule_id}")
async def delete_schedule(
    schedule_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a schedule."""
    schedule = await db.get(Schedule, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")

    # Remove from scheduler
    await scheduler_service.remove_schedule(schedule_id)

    await db.delete(schedule)
    await db.commit()
    return {"message": "Schedule deleted"}


@router.post("/{schedule_id}/toggle")
async def toggle_schedule(
    schedule_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Toggle a schedule's active status."""
    result = await db.execute(
        select(Schedule)
        .options(selectinload(Schedule.workflow))
        .where(Schedule.id == schedule_id)
    )
    schedule = result.scalar_one_or_none()

    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")

    schedule.is_active = not schedule.is_active
    await db.commit()

    if schedule.is_active:
        await scheduler_service.add_schedule(schedule)
    else:
        await scheduler_service.remove_schedule(schedule_id)

    return {"is_active": schedule.is_active}
