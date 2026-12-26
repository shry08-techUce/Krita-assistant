import hashlib
import os
import re
import tempfile
import threading
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from agnishakti_ai.schemas.chat import ProjectContext, SessionMessage


PROJECT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class StoredProject(BaseModel):
    context: ProjectContext
    messages: list[SessionMessage] = Field(default_factory=list)


class ContextService:
    def __init__(self, storage_path: Path, max_messages: int = 40) -> None:
        self._storage_path = storage_path
        self._max_messages = max_messages
        self._lock = threading.RLock()
        self._storage_path.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def validate_project_id(project_id: str) -> str:
        if not PROJECT_ID_PATTERN.fullmatch(project_id) or project_id in {".", ".."}:
            raise ValueError("project_id must contain only letters, digits, '.', '_' or '-'")
        return project_id

    def _project_path(self, project_id: str) -> Path:
        project_id = self.validate_project_id(project_id)
        digest = hashlib.sha256(project_id.encode("utf-8")).hexdigest()
        return self._storage_path / f"{digest}.json"

    def _read(self, project_id: str) -> StoredProject | None:
        path = self._project_path(project_id)
        if not path.exists():
            return None
        try:
            return StoredProject.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, ValueError) as exc:
            raise RuntimeError(f"Unable to read project context for '{project_id}'.") from exc

    def _write(self, project_id: str, record: StoredProject) -> None:
        destination = self._project_path(project_id)
        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self._storage_path,
                prefix=".context-",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary_path = temporary.name
                temporary.write(record.model_dump_json())
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, destination)
        except OSError as exc:
            raise RuntimeError(f"Unable to save project context for '{project_id}'.") from exc
        finally:
            if temporary_path and os.path.exists(temporary_path):
                try:
                    os.unlink(temporary_path)
                except OSError:
                    pass

    def get_context(self, project_id: str) -> ProjectContext | None:
        with self._lock:
            record = self._read(project_id)
            return record.context if record else None

    def get_or_default_context(self, project_id: str) -> ProjectContext:
        self.validate_project_id(project_id)
        return self.get_context(project_id) or ProjectContext(project_id=project_id)

    def save_context(self, context: ProjectContext) -> ProjectContext:
        self.validate_project_id(context.project_id)
        with self._lock:
            existing = self._read(context.project_id)
            record = StoredProject(
                context=context,
                messages=existing.messages if existing else [],
            )
            self._write(context.project_id, record)
        return context

    def get_messages(self, project_id: str) -> list[SessionMessage]:
        with self._lock:
            record = self._read(project_id)
            return list(record.messages) if record else []

    def append_exchange(
        self,
        project_id: str,
        user_message: str,
        assistant_message: str,
    ) -> list[SessionMessage]:
        self.validate_project_id(project_id)
        with self._lock:
            record = self._read(project_id) or StoredProject(
                context=ProjectContext(project_id=project_id)
            )
            messages = [
                *record.messages,
                SessionMessage(role="user", content=user_message),
                SessionMessage(role="assistant", content=assistant_message),
            ]
            record = record.model_copy(
                update={"messages": messages[-self._max_messages :]}
            )
            self._write(project_id, record)
            return list(record.messages)

    def append_message(
        self, project_id: str, message: SessionMessage
    ) -> list[SessionMessage]:
        self.validate_project_id(project_id)
        with self._lock:
            record = self._read(project_id) or StoredProject(
                context=ProjectContext(project_id=project_id)
            )
            record = record.model_copy(
                update={
                    "messages": [
                        *record.messages,
                        message,
                    ][-self._max_messages :]
                }
            )
            self._write(project_id, record)
            return list(record.messages)

    def clear_messages(self, project_id: str) -> list[SessionMessage]:
        self.validate_project_id(project_id)
        with self._lock:
            record = self._read(project_id)
            if record:
                record = record.model_copy(update={"messages": []})
                self._write(project_id, record)
        return []

    def project_count(self) -> int:
        with self._lock:
            return sum(1 for _ in self._storage_path.glob("*.json"))
