from enum import Enum
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field


class ProductionStage(str, Enum):
    PROJECT_SETUP = "project_setup"
    STORY_DEVELOPMENT = "story_development"
    CHARACTER_DESIGN = "character_design"
    CHARACTER_MODEL_SHEETS = "character_model_sheets"
    ENVIRONMENT_DESIGN = "environment_design"
    STORYBOARD = "storyboard"
    SHOT_PLANNING = "shot_planning"
    KEY_POSE_CREATION = "key_pose_creation"
    IN_BETWEEN_PLANNING = "in_between_planning"
    CLEANUP = "cleanup"
    COLORING = "coloring"
    COMPOSITING = "compositing"
    FINAL_REVIEW = "final_review"


class KritaDocumentMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_name: str | None = Field(default=None, max_length=255)
    width: int | None = Field(default=None, ge=1, le=100_000)
    height: int | None = Field(default=None, ge=1, le=100_000)
    resolution_dpi: float | None = Field(default=None, gt=0, le=10_000)
    color_model: str | None = Field(default=None, max_length=64)
    color_depth: str | None = Field(default=None, max_length=64)
    layer_names: list[str] = Field(default_factory=list, max_length=500)


class AssistantResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(max_length=500)
    message: str = Field(max_length=20_000)
    observations: list[str] = Field(max_length=100)
    suggestions: list[str] = Field(max_length=100)
    animation_notes: list[str] = Field(max_length=100)
    next_steps: list[str] = Field(max_length=100)


ResponseT = TypeVar("ResponseT")


class APIEnvelope(BaseModel, Generic[ResponseT]):
    success: bool
    module: str
    project_id: str | None = None
    response: ResponseT


class JobState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: str
    project_id: str
    operation: str
    status: str
    progress: int = Field(default=0, ge=0, le=100)
    result: dict[str, object] | None = None
    error: str | None = None
    retry_count: int = Field(default=0, ge=0)


class AssetMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str
    project_id: str
    filename: str
    content_type: str
    size_bytes: int = Field(ge=0)
