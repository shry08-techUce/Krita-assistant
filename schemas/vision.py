from pydantic import BaseModel, ConfigDict, Field

from .common import KritaDocumentMetadata


class VisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(default="agnishakti", min_length=1, max_length=64)
    prompt: str = Field(
        default="Review the canvas and provide constructive production feedback.",
        min_length=1,
        max_length=8_000,
    )
    document: KritaDocumentMetadata | None = None
