from pydantic import BaseModel, ConfigDict, Field, model_validator

from .common import KritaDocumentMetadata, ProductionStage


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=1, max_length=12_000)
    project_id: str = Field(default="agnishakti", min_length=1, max_length=64)
    scene_context: str | None = Field(default=None, max_length=8_000)
    document: KritaDocumentMetadata | None = None


class ProjectContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(min_length=1, max_length=64)
    name: str | None = Field(default=None, max_length=255)
    current_stage: ProductionStage = ProductionStage.STORY_DEVELOPMENT
    description: str | None = Field(default=None, max_length=8_000)
    notes: list[str] = Field(default_factory=list, max_length=200)


class SessionMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=20_000)


class ProjectSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(min_length=1, max_length=64)
    action: str = Field(default="append", pattern="^(append|clear)$")
    message: SessionMessage | None = None

    @model_validator(mode="after")
    def validate_action_message(self) -> "ProjectSessionRequest":
        if self.action == "append" and self.message is None:
            raise ValueError("message is required when action is append")
        if self.action == "clear" and self.message is not None:
            raise ValueError("message must be omitted when action is clear")
        return self


class ProjectSessionState(BaseModel):
    project_id: str
    messages: list[SessionMessage]
