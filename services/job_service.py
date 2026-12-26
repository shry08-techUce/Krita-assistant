import asyncio
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Awaitable, Callable
from uuid import uuid4

from fastapi import HTTPException

from agnishakti_ai.schemas.common import JobState


PROJECT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
JobOperation = Callable[[Callable[[int], None]], Awaitable[dict[str, object]]]


class JobService:
    def __init__(self, storage_path: Path) -> None:
        self._root = storage_path.resolve()
        self._root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._cancelled: set[str] = set()
        self._tasks: dict[str, asyncio.Task[None]] = {}

    def _path(self, job_id: str) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", job_id):
            raise HTTPException(status_code=422, detail="Invalid job_id.")
        return self._root / f"{job_id}.json"

    def _read(self, job_id: str) -> JobState:
        path = self._path(job_id)
        if not path.exists():
            raise HTTPException(status_code=404, detail="Job was not found.")
        try:
            return JobState.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise HTTPException(status_code=500, detail="Unable to read job state.") from exc

    def _write(self, state: JobState) -> None:
        path = self._path(state.job_id)
        temporary: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self._root,
                prefix=".job-",
                suffix=".tmp",
                delete=False,
            ) as file:
                temporary = file.name
                file.write(state.model_dump_json())
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, path)
        except OSError as exc:
            raise HTTPException(status_code=500, detail="Unable to persist job state.") from exc
        finally:
            if temporary and os.path.exists(temporary):
                try:
                    os.unlink(temporary)
                except OSError:
                    pass

    def create(self, project_id: str, operation: str) -> JobState:
        if not PROJECT_ID_PATTERN.fullmatch(project_id):
            raise HTTPException(status_code=422, detail="Invalid project_id.")
        if not re.fullmatch(r"[A-Za-z0-9_. -]{1,128}", operation):
            raise HTTPException(status_code=422, detail="Invalid operation.")
        state = JobState(
            job_id=uuid4().hex,
            project_id=project_id,
            operation=operation,
            status="queued",
            progress=0,
        )
        with self._lock:
            self._write(state)
        return state

    def get(self, job_id: str) -> JobState:
        with self._lock:
            return self._read(job_id)

    def update(self, job_id: str, *, status: str | None = None, progress: int | None = None,
               result: dict[str, object] | None = None, error: str | None = None) -> JobState:
        with self._lock:
            state = self._read(job_id)
            updates = {}
            if status is not None:
                updates["status"] = status
            if progress is not None:
                updates["progress"] = min(100, max(0, progress))
            if result is not None:
                updates["result"] = result
            if error is not None:
                updates["error"] = error
            state = state.model_copy(update=updates)
            self._write(state)
            return state

    def cancel(self, job_id: str) -> JobState:
        state = self.get(job_id)
        if state.status in {"completed", "failed", "cancelled"}:
            return state
        self._cancelled.add(job_id)
        task = self._tasks.get(job_id)
        if task is not None:
            task.cancel()
        return self.update(job_id, status="cancelled", error="Cancelled by request.")

    def retry(self, job_id: str, operation: JobOperation) -> JobState:
        state = self.get(job_id)
        if state.status not in {"failed", "cancelled"}:
            raise HTTPException(status_code=409, detail="Only failed or cancelled jobs can be retried.")
        state = state.model_copy(update={
            "status": "queued",
            "progress": 0,
            "error": None,
            "retry_count": state.retry_count + 1,
        })
        with self._lock:
            self._write(state)
        self.start(state.job_id, operation)
        return state

    def start(self, job_id: str, operation: JobOperation) -> None:
        task = asyncio.create_task(self._run(job_id, operation))
        self._tasks[job_id] = task
        task.add_done_callback(lambda _: self._tasks.pop(job_id, None))

    async def _run(self, job_id: str, operation: JobOperation) -> None:
        if job_id in self._cancelled:
            return
        self.update(job_id, status="processing", progress=5)

        def progress(value: int) -> None:
            if job_id not in self._cancelled:
                self.update(job_id, progress=value)

        try:
            result = await operation(progress)
            if job_id not in self._cancelled:
                self.update(job_id, status="completed", progress=100, result=result)
        except asyncio.CancelledError:
            if job_id not in self._cancelled:
                self.update(job_id, status="cancelled", error="Job cancelled.")
        except Exception as exc:
            self.update(job_id, status="failed", error=str(exc)[:4000])
