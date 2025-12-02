import asyncio
from typing import Dict, List, Set, Optional, Any
from datetime import datetime
from collections import defaultdict
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Workflow, Task, TaskDependency, WorkflowRun, TaskRun, ProcessLog
from app.models.execution import RunStatus
from app.services.process_manager import process_manager
from app.services.websocket_manager import ws_manager
from app.schemas.websocket import WSMessage, WSMessageType

logger = logging.getLogger(__name__)


class WorkflowExecutor:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._cancelled_runs: Set[int] = set()

    async def execute_workflow(self, workflow_run: WorkflowRun) -> bool:
        """
        Execute a workflow run. Returns True if successful, False otherwise.
        """
        workflow_run_id = workflow_run.id
        logger.info(f"Starting workflow run {workflow_run_id}")

        try:
            # Update run status
            workflow_run.status = RunStatus.RUNNING
            workflow_run.started_at = datetime.utcnow()
            await self.db.commit()

            # Notify via WebSocket
            await ws_manager.broadcast(WSMessage(
                type=WSMessageType.WORKFLOW_STARTED,
                workflow_run_id=workflow_run_id,
                data={"workflow_id": workflow_run.workflow_id}
            ))

            # Load workflow with tasks
            workflow = await self.db.execute(
                select(Workflow)
                .options(selectinload(Workflow.tasks).selectinload(Task.dependencies))
                .where(Workflow.id == workflow_run.workflow_id)
            )
            workflow = workflow.scalar_one()

            # Build task dependency graph
            tasks = {task.id: task for task in workflow.tasks}
            dependencies = defaultdict(set)  # task_id -> set of dependency task_ids
            dependents = defaultdict(set)  # task_id -> set of dependent task_ids

            for task in workflow.tasks:
                for dep in task.dependencies:
                    dependencies[task.id].add(dep.depends_on_id)
                    dependents[dep.depends_on_id].add(task.id)

            # Create task runs
            task_runs: Dict[int, TaskRun] = {}
            for task in workflow.tasks:
                task_run = TaskRun(
                    workflow_run_id=workflow_run_id,
                    task_id=task.id,
                    status=RunStatus.PENDING
                )
                self.db.add(task_run)
                await self.db.flush()
                task_runs[task.id] = task_run

            await self.db.commit()

            # Execute tasks in topological order
            completed: Set[int] = set()
            failed: Set[int] = set()
            running: Dict[int, asyncio.Task] = {}

            # Find tasks with no dependencies (entry points)
            ready = [tid for tid in tasks if not dependencies[tid]]

            while ready or running:
                # Check for cancellation
                if workflow_run_id in self._cancelled_runs:
                    await self._cancel_running_tasks(running, task_runs)
                    workflow_run.status = RunStatus.CANCELLED
                    break

                # Start ready tasks
                while ready and len(running) < 10:  # Max 10 parallel tasks per workflow
                    task_id = ready.pop(0)
                    if task_id not in completed and task_id not in failed:
                        task = tasks[task_id]
                        task_run = task_runs[task_id]

                        running[task_id] = asyncio.create_task(
                            self._execute_task(workflow_run_id, task, task_run)
                        )

                if not running:
                    break

                # Wait for any task to complete
                done, pending = await asyncio.wait(
                    running.values(),
                    return_when=asyncio.FIRST_COMPLETED
                )

                # Process completed tasks
                for task_id, task_future in list(running.items()):
                    if task_future in done:
                        del running[task_id]
                        success = await task_future

                        if success:
                            completed.add(task_id)
                            # Add dependents to ready queue if all their dependencies are met
                            for dependent_id in dependents[task_id]:
                                if dependencies[dependent_id].issubset(completed):
                                    ready.append(dependent_id)
                        else:
                            failed.add(task_id)
                            # Skip dependents of failed tasks
                            await self._skip_dependents(dependent_id, dependents, task_runs, failed)

            # Determine final status
            if workflow_run_id in self._cancelled_runs:
                self._cancelled_runs.discard(workflow_run_id)
            elif failed:
                workflow_run.status = RunStatus.FAILED
                workflow_run.error_message = f"Tasks failed: {', '.join(tasks[tid].name for tid in failed)}"
            elif len(completed) == len(tasks):
                workflow_run.status = RunStatus.SUCCESS
            else:
                workflow_run.status = RunStatus.FAILED
                workflow_run.error_message = "Not all tasks completed"

            workflow_run.finished_at = datetime.utcnow()
            workflow_run.duration = (workflow_run.finished_at - workflow_run.started_at).total_seconds()
            await self.db.commit()

            # Notify completion
            msg_type = WSMessageType.WORKFLOW_COMPLETED if workflow_run.status == RunStatus.SUCCESS else WSMessageType.WORKFLOW_FAILED
            await ws_manager.broadcast(WSMessage(
                type=msg_type,
                workflow_run_id=workflow_run_id,
                data={
                    "status": workflow_run.status.value,
                    "duration": workflow_run.duration
                }
            ))

            return workflow_run.status == RunStatus.SUCCESS

        except Exception as e:
            logger.exception(f"Error executing workflow run {workflow_run_id}")
            workflow_run.status = RunStatus.FAILED
            workflow_run.error_message = str(e)
            workflow_run.finished_at = datetime.utcnow()
            if workflow_run.started_at:
                workflow_run.duration = (workflow_run.finished_at - workflow_run.started_at).total_seconds()
            await self.db.commit()

            await ws_manager.broadcast(WSMessage(
                type=WSMessageType.WORKFLOW_FAILED,
                workflow_run_id=workflow_run_id,
                data={"error": str(e)}
            ))
            return False

    async def _execute_task(self, workflow_run_id: int, task: Task, task_run: TaskRun) -> bool:
        """Execute a single task. Returns True if successful."""
        logger.info(f"Starting task {task.name} (run {task_run.id})")

        task_run.status = RunStatus.RUNNING
        task_run.started_at = datetime.utcnow()
        await self.db.commit()

        await ws_manager.broadcast_to_workflow(workflow_run_id, WSMessage(
            type=WSMessageType.TASK_STARTED,
            task_run_id=task_run.id,
            data={"task_name": task.name}
        ))

        # Build command based on task type
        command = self._build_command(task)
        if not command:
            task_run.status = RunStatus.FAILED
            task_run.error_message = "Invalid task configuration"
            await self.db.commit()
            return False

        # Output callback for real-time logs
        async def output_callback(task_run_id: int, stream: str, message: str):
            # Store log in database
            log = ProcessLog(
                task_run_id=task_run_id,
                stream=stream,
                message=message,
                level="ERROR" if stream == "stderr" else "INFO"
            )
            self.db.add(log)
            # Don't commit every line, batch them

            # Send to WebSocket
            await ws_manager.send_task_output(workflow_run_id, task_run_id, stream, message)

        # Execute with retries
        for attempt in range(1, task.max_retries + 1):
            task_run.attempt = attempt

            exit_code, error_message = await process_manager.run_process(
                task_run_id=task_run.id,
                command=command,
                working_dir=task.working_dir,
                env_vars=task.env_vars,
                timeout=task.timeout,
                output_callback=output_callback
            )

            if exit_code == 0:
                task_run.status = RunStatus.SUCCESS
                task_run.exit_code = 0
                break
            elif attempt < task.max_retries:
                task_run.status = RunStatus.RETRYING
                await ws_manager.broadcast_to_workflow(workflow_run_id, WSMessage(
                    type=WSMessageType.TASK_RETRYING,
                    task_run_id=task_run.id,
                    data={"attempt": attempt + 1, "max_retries": task.max_retries}
                ))
                await asyncio.sleep(task.retry_delay)
            else:
                task_run.status = RunStatus.FAILED
                task_run.exit_code = exit_code
                task_run.error_message = error_message

        task_run.finished_at = datetime.utcnow()
        task_run.duration = (task_run.finished_at - task_run.started_at).total_seconds()

        # Get final metrics
        proc_info = process_manager.get_process_info(task_run.id)
        if proc_info:
            task_run.cpu_percent = proc_info.cpu_percent
            task_run.memory_mb = proc_info.memory_mb

        await self.db.commit()

        msg_type = WSMessageType.TASK_COMPLETED if task_run.status == RunStatus.SUCCESS else WSMessageType.TASK_FAILED
        await ws_manager.broadcast_to_workflow(workflow_run_id, WSMessage(
            type=msg_type,
            task_run_id=task_run.id,
            data={
                "status": task_run.status.value,
                "duration": task_run.duration,
                "exit_code": task_run.exit_code
            }
        ))

        return task_run.status == RunStatus.SUCCESS

    def _build_command(self, task: Task) -> Optional[str]:
        """Build the shell command for a task."""
        from app.models.workflow import TaskType

        if task.task_type == TaskType.SHELL_COMMAND:
            return task.command

        elif task.task_type == TaskType.PYTHON_SCRIPT:
            if not task.script_path:
                return None
            args = " ".join(task.args) if task.args else ""
            return f"python {task.script_path} {args}".strip()

        elif task.task_type == TaskType.PYTHON_FUNCTION:
            if not task.script_path or not task.function_name:
                return None
            # Create a wrapper to call the function
            kwargs_str = ", ".join(f"{k}={repr(v)}" for k, v in (task.kwargs or {}).items())
            args_str = ", ".join(repr(a) for a in (task.args or []))
            all_args = ", ".join(filter(None, [args_str, kwargs_str]))
            return f'python -c "from {task.script_path.replace("/", ".").replace(".py", "")} import {task.function_name}; {task.function_name}({all_args})"'

        return None

    async def _skip_dependents(self, task_id: int, dependents: Dict, task_runs: Dict, skipped: Set):
        """Recursively skip all dependent tasks."""
        for dependent_id in dependents[task_id]:
            if dependent_id not in skipped:
                skipped.add(dependent_id)
                task_run = task_runs[dependent_id]
                task_run.status = RunStatus.SKIPPED
                await self._skip_dependents(dependent_id, dependents, task_runs, skipped)

    async def _cancel_running_tasks(self, running: Dict[int, asyncio.Task], task_runs: Dict):
        """Cancel all running tasks."""
        for task_id, future in running.items():
            future.cancel()
            task_run = task_runs[task_id]
            await process_manager.kill_process(task_run.id)
            task_run.status = RunStatus.CANCELLED
            task_run.finished_at = datetime.utcnow()

    def cancel_workflow(self, workflow_run_id: int):
        """Mark a workflow run for cancellation."""
        self._cancelled_runs.add(workflow_run_id)
