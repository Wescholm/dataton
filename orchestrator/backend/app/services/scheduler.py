import asyncio
from datetime import datetime
from typing import Dict, Optional
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import async_session
from app.models import Schedule, Workflow, WorkflowRun
from app.models.execution import RunStatus

logger = logging.getLogger(__name__)


class SchedulerService:
    def __init__(self):
        self._scheduler = AsyncIOScheduler()
        self._job_ids: Dict[int, str] = {}  # schedule_id -> job_id
        self._running = False

    async def start(self):
        """Start the scheduler service."""
        self._running = True
        self._scheduler.start()
        await self._load_schedules()
        logger.info("Scheduler service started")

    async def stop(self):
        """Stop the scheduler service."""
        self._running = False
        self._scheduler.shutdown(wait=False)
        logger.info("Scheduler service stopped")

    async def _load_schedules(self):
        """Load all active schedules from database."""
        async with async_session() as db:
            result = await db.execute(
                select(Schedule)
                .options(selectinload(Schedule.workflow))
                .where(Schedule.is_active == True)
            )
            schedules = result.scalars().all()

            for schedule in schedules:
                await self.add_schedule(schedule)

    async def add_schedule(self, schedule: Schedule):
        """Add a schedule to the scheduler."""
        job_id = f"schedule_{schedule.id}"

        # Remove existing job if any
        if schedule.id in self._job_ids:
            await self.remove_schedule(schedule.id)

        try:
            if schedule.schedule_type == "cron" and schedule.cron_expression:
                trigger = CronTrigger.from_crontab(
                    schedule.cron_expression,
                    timezone=schedule.timezone
                )
            elif schedule.schedule_type == "interval" and schedule.interval_seconds:
                trigger = IntervalTrigger(seconds=schedule.interval_seconds)
            else:
                logger.warning(f"Invalid schedule configuration for schedule {schedule.id}")
                return

            self._scheduler.add_job(
                self._run_scheduled_workflow,
                trigger=trigger,
                id=job_id,
                args=[schedule.id],
                name=f"Workflow: {schedule.workflow.name} - {schedule.name}",
                replace_existing=True
            )

            self._job_ids[schedule.id] = job_id

            # Update next run time
            job = self._scheduler.get_job(job_id)
            if job and job.next_run_time:
                async with async_session() as db:
                    sched = await db.get(Schedule, schedule.id)
                    if sched:
                        sched.next_run_at = job.next_run_time
                        await db.commit()

            logger.info(f"Added schedule {schedule.id} for workflow {schedule.workflow_id}")

        except Exception as e:
            logger.error(f"Error adding schedule {schedule.id}: {e}")

    async def remove_schedule(self, schedule_id: int):
        """Remove a schedule from the scheduler."""
        job_id = self._job_ids.pop(schedule_id, None)
        if job_id:
            try:
                self._scheduler.remove_job(job_id)
                logger.info(f"Removed schedule {schedule_id}")
            except Exception as e:
                logger.error(f"Error removing schedule {schedule_id}: {e}")

    async def update_schedule(self, schedule: Schedule):
        """Update an existing schedule."""
        await self.add_schedule(schedule)

    async def _run_scheduled_workflow(self, schedule_id: int):
        """Execute a workflow from a schedule."""
        from app.services.workflow_executor import WorkflowExecutor

        async with async_session() as db:
            # Get schedule
            schedule = await db.get(Schedule, schedule_id)
            if not schedule or not schedule.is_active:
                return

            # Update last run time
            schedule.last_run_at = datetime.utcnow()

            # Get next run time
            job_id = self._job_ids.get(schedule_id)
            if job_id:
                job = self._scheduler.get_job(job_id)
                if job and job.next_run_time:
                    schedule.next_run_at = job.next_run_time

            # Create workflow run
            workflow_run = WorkflowRun(
                workflow_id=schedule.workflow_id,
                triggered_by="schedule",
                config=schedule.config or {}
            )
            db.add(workflow_run)
            await db.commit()
            await db.refresh(workflow_run)

            logger.info(f"Scheduled run {workflow_run.id} for workflow {schedule.workflow_id}")

            # Execute workflow in background
            executor = WorkflowExecutor(db)
            asyncio.create_task(executor.execute_workflow(workflow_run))

    def get_next_run_time(self, schedule_id: int) -> Optional[datetime]:
        """Get the next scheduled run time."""
        job_id = self._job_ids.get(schedule_id)
        if job_id:
            job = self._scheduler.get_job(job_id)
            if job:
                return job.next_run_time
        return None

    def get_all_jobs(self) -> list:
        """Get all scheduled jobs."""
        return self._scheduler.get_jobs()


# Singleton instance
scheduler_service = SchedulerService()
