import asyncio
import subprocess
import psutil
import os
import signal
from typing import Dict, Optional, Callable, Any
from datetime import datetime
from dataclasses import dataclass, field
from collections import deque
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ProcessInfo:
    pid: int
    task_run_id: int
    process: asyncio.subprocess.Process
    started_at: datetime
    stdout_buffer: deque = field(default_factory=lambda: deque(maxlen=settings.LOG_BUFFER_SIZE))
    stderr_buffer: deque = field(default_factory=lambda: deque(maxlen=settings.LOG_BUFFER_SIZE))
    cpu_percent: float = 0.0
    memory_mb: float = 0.0


class ProcessManager:
    def __init__(self):
        self._processes: Dict[int, ProcessInfo] = {}  # task_run_id -> ProcessInfo
        self._output_callbacks: Dict[int, Callable] = {}
        self._metrics_task: Optional[asyncio.Task] = None
        self._running = False

    async def start(self):
        """Start the process manager and metrics collection."""
        self._running = True
        self._metrics_task = asyncio.create_task(self._collect_metrics())
        logger.info("Process manager started")

    async def stop(self):
        """Stop all processes and cleanup."""
        self._running = False
        if self._metrics_task:
            self._metrics_task.cancel()
            try:
                await self._metrics_task
            except asyncio.CancelledError:
                pass

        # Kill all running processes
        for task_run_id in list(self._processes.keys()):
            await self.kill_process(task_run_id)

        logger.info("Process manager stopped")

    async def run_process(
        self,
        task_run_id: int,
        command: str,
        working_dir: Optional[str] = None,
        env_vars: Optional[Dict[str, str]] = None,
        timeout: Optional[int] = None,
        output_callback: Optional[Callable] = None
    ) -> tuple[int, Optional[str]]:
        """
        Run a process and return (exit_code, error_message).
        """
        if len(self._processes) >= settings.MAX_CONCURRENT_PROCESSES:
            return -1, f"Max concurrent processes ({settings.MAX_CONCURRENT_PROCESSES}) reached"

        # Prepare environment
        env = os.environ.copy()
        if env_vars:
            env.update(env_vars)

        # Set working directory
        cwd = working_dir or os.getcwd()

        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                env=env,
                preexec_fn=os.setsid if os.name != 'nt' else None
            )

            proc_info = ProcessInfo(
                pid=process.pid,
                task_run_id=task_run_id,
                process=process,
                started_at=datetime.utcnow()
            )
            self._processes[task_run_id] = proc_info

            if output_callback:
                self._output_callbacks[task_run_id] = output_callback

            logger.info(f"Started process {process.pid} for task_run {task_run_id}")

            # Read output streams
            stdout_task = asyncio.create_task(
                self._read_stream(task_run_id, process.stdout, "stdout")
            )
            stderr_task = asyncio.create_task(
                self._read_stream(task_run_id, process.stderr, "stderr")
            )

            try:
                exit_code = await asyncio.wait_for(
                    process.wait(),
                    timeout=timeout or settings.MAX_CONCURRENT_PROCESSES * 60
                )
            except asyncio.TimeoutError:
                await self.kill_process(task_run_id)
                return -1, f"Process timed out after {timeout} seconds"

            # Wait for output streams to finish
            await asyncio.gather(stdout_task, stderr_task)

            error_message = None
            if exit_code != 0:
                # Get last stderr lines as error message
                proc_info = self._processes.get(task_run_id)
                if proc_info and proc_info.stderr_buffer:
                    error_message = "\n".join(list(proc_info.stderr_buffer)[-10:])

            return exit_code, error_message

        except Exception as e:
            logger.exception(f"Error running process for task_run {task_run_id}")
            return -1, str(e)
        finally:
            self._cleanup_process(task_run_id)

    async def _read_stream(self, task_run_id: int, stream, stream_name: str):
        """Read from a stream and buffer the output."""
        proc_info = self._processes.get(task_run_id)
        if not proc_info:
            return

        buffer = proc_info.stdout_buffer if stream_name == "stdout" else proc_info.stderr_buffer
        callback = self._output_callbacks.get(task_run_id)

        try:
            async for line in stream:
                decoded = line.decode('utf-8', errors='replace').rstrip()
                buffer.append(decoded)

                if callback:
                    await callback(task_run_id, stream_name, decoded)
        except Exception as e:
            logger.error(f"Error reading {stream_name} for task_run {task_run_id}: {e}")

    async def kill_process(self, task_run_id: int) -> bool:
        """Kill a running process."""
        proc_info = self._processes.get(task_run_id)
        if not proc_info:
            return False

        try:
            if os.name != 'nt':
                # Kill process group on Unix
                os.killpg(os.getpgid(proc_info.pid), signal.SIGTERM)
                await asyncio.sleep(0.5)
                try:
                    os.killpg(os.getpgid(proc_info.pid), signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                proc_info.process.terminate()
                await asyncio.sleep(0.5)
                proc_info.process.kill()

            logger.info(f"Killed process {proc_info.pid} for task_run {task_run_id}")
            return True
        except ProcessLookupError:
            return True
        except Exception as e:
            logger.error(f"Error killing process for task_run {task_run_id}: {e}")
            return False
        finally:
            self._cleanup_process(task_run_id)

    def _cleanup_process(self, task_run_id: int):
        """Clean up process tracking data."""
        self._processes.pop(task_run_id, None)
        self._output_callbacks.pop(task_run_id, None)

    async def _collect_metrics(self):
        """Periodically collect CPU and memory metrics for running processes."""
        while self._running:
            try:
                for task_run_id, proc_info in list(self._processes.items()):
                    try:
                        ps_proc = psutil.Process(proc_info.pid)
                        proc_info.cpu_percent = ps_proc.cpu_percent()
                        proc_info.memory_mb = ps_proc.memory_info().rss / (1024 * 1024)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            except Exception as e:
                logger.error(f"Error collecting metrics: {e}")

            await asyncio.sleep(1)

    def get_process_info(self, task_run_id: int) -> Optional[ProcessInfo]:
        """Get info about a running process."""
        return self._processes.get(task_run_id)

    def get_all_processes(self) -> Dict[int, ProcessInfo]:
        """Get all running processes."""
        return self._processes.copy()

    def get_output(self, task_run_id: int, stream: str = "stdout", lines: int = 100) -> list[str]:
        """Get buffered output for a process."""
        proc_info = self._processes.get(task_run_id)
        if not proc_info:
            return []

        buffer = proc_info.stdout_buffer if stream == "stdout" else proc_info.stderr_buffer
        return list(buffer)[-lines:]

    @property
    def active_count(self) -> int:
        """Number of currently running processes."""
        return len(self._processes)


# Singleton instance
process_manager = ProcessManager()
