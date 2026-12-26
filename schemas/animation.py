from pydantic import BaseModel, ConfigDict, Field

from .common import KritaDocumentMetadata, ProductionStage


class CharacterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(default="agnishakti", min_length=1, max_length=64)
    character_description: str = Field(min_length=1, max_length=8_000)
    goal: str = Field(
        default="Plan a consistent production-ready character design.",
        max_length=4_000,
    )
    reference_notes: str | None = Field(default=None, max_length=8_000)
    document: KritaDocumentMetadata | None = None


class PoseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(default="agnishakti", min_length=1, max_length=64)
    action_description: str = Field(min_length=1, max_length=8_000)
    duration_frames: int | None = Field(default=None, ge=1, le=100_000)
    fps: float | None = Field(default=None, gt=0, le=120)
    style_notes: str | None = Field(default=None, max_length=4_000)


class AnimationAssistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(default="agnishakti", min_length=1, max_length=64)
    task: str = Field(min_length=1, max_length=8_000)
    current_stage: ProductionStage | None = None
    fps: float | None = Field(default=None, gt=0, le=120)
    frame_count: int | None = Field(default=None, ge=1, le=100_000)
    document: KritaDocumentMetadata | None = None


class ImageGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(default="agnishakti", min_length=1, max_length=64)
    prompt: str = Field(min_length=1, max_length=12_000)
    size: str = Field(default="1024x1024", pattern=r"^(1024x1024|1024x1536|1536x1024|512x512)$")
    quality: str = Field(default="medium", pattern=r"^(low|medium|high|auto)$")
    style: str | None = Field(default=None, max_length=4_000)
    confirm_overwrite: bool = False


class PrepareSequenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(default="agnishakti", min_length=1, max_length=64)
    scene: str = Field(default="scene", min_length=1, max_length=128)
    shot: str = Field(default="shot", min_length=1, max_length=128)
    fps: float = Field(default=24, gt=0, le=120)
    frame_asset_ids: list[str] = Field(min_length=1, max_length=10_000)
    confirm_overwrite: bool = False


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(min_length=1, max_length=64)
    sequence_id: str = Field(min_length=1, max_length=128)
    format: str = Field(default="mp4", pattern=r"^(mp4|gif|webm)$")
    confirm_overwrite: bool = False
