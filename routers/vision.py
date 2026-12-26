from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from agnishakti_ai.config import Settings, get_settings
from agnishakti_ai.prompts.system_prompt import build_system_prompt
from agnishakti_ai.prompts.vision_prompt import VISION_PROMPT
from agnishakti_ai.routers.dependencies import (
    get_context_service,
    get_openai_service,
    get_vision_service,
)
from agnishakti_ai.schemas.common import (
    APIEnvelope,
    AssistantResponse,
    KritaDocumentMetadata,
)
from agnishakti_ai.schemas.vision import VisionRequest
from agnishakti_ai.services.context_service import ContextService
from agnishakti_ai.services.openai_service import OpenAIService
from agnishakti_ai.services.vision_service import VisionService


router = APIRouter()


def _parse_metadata(raw: str | None) -> KritaDocumentMetadata | None:
    if raw is None:
        return None
    try:
        return KritaDocumentMetadata.model_validate_json(raw)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail="document_metadata_json must be a valid Krita document metadata object.",
        ) from exc


def _vision_request(
    project_id: str,
    prompt: str,
    metadata_json: str | None,
) -> VisionRequest:
    try:
        return VisionRequest(
            project_id=project_id,
            prompt=prompt,
            document=_parse_metadata(metadata_json),
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc


def _metadata_text(metadata: KritaDocumentMetadata | None) -> str | None:
    return metadata.model_dump_json(exclude_none=True) if metadata else None


@router.post(
    "/vision/analyze",
    response_model=APIEnvelope[AssistantResponse],
)
async def analyze_canvas(
    image: UploadFile = File(...),
    reference_images: list[UploadFile] = File(default=[]),
    project_id: str = Form(default="agnishakti"),
    prompt: str = Form(
        default="Review the canvas and provide constructive production feedback."
    ),
    document_metadata_json: str | None = Form(default=None),
    settings: Settings = Depends(get_settings),
    context_service: ContextService = Depends(get_context_service),
    ai_service: OpenAIService = Depends(get_openai_service),
    vision_service: VisionService = Depends(get_vision_service),
) -> APIEnvelope[AssistantResponse]:
    request = _vision_request(project_id, prompt, document_metadata_json)
    try:
        project = context_service.get_or_default_context(request.project_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    images = await vision_service.read_images(image, reference_images, settings)
    system_prompt = build_system_prompt(
        project,
        task_instructions=VISION_PROMPT,
        document_metadata=_metadata_text(request.document),
    )
    result = await ai_service.generate_response(
        system_prompt=system_prompt,
        user_prompt=request.prompt,
        images=images,
        vision=True,
    )
    return APIEnvelope(
        success=True,
        module="canvas_vision",
        project_id=request.project_id,
        response=result,
    )
