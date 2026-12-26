from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from agnishakti_ai.config import Settings, get_settings
from agnishakti_ai.prompts.system_prompt import build_system_prompt
from agnishakti_ai.prompts.vision_prompt import STORYBOARD_PROMPT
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
from agnishakti_ai.schemas.storyboard import StoryboardRequest
from agnishakti_ai.services.context_service import ContextService
from agnishakti_ai.services.openai_service import OpenAIService
from agnishakti_ai.services.vision_service import VisionService
from agnishakti_ai.routers.vision import _metadata_text


router = APIRouter()


@router.post(
    "/storyboard/analyze",
    response_model=APIEnvelope[AssistantResponse],
)
async def analyze_storyboard(
    image: UploadFile = File(...),
    project_id: str = Form(default="agnishakti"),
    prompt: str = Form(
        default="Analyze the storyboard for shot clarity and continuity."
    ),
    document_metadata_json: str | None = Form(default=None),
    settings: Settings = Depends(get_settings),
    context_service: ContextService = Depends(get_context_service),
    ai_service: OpenAIService = Depends(get_openai_service),
    vision_service: VisionService = Depends(get_vision_service),
) -> APIEnvelope[AssistantResponse]:
    document: KritaDocumentMetadata | None = None
    if document_metadata_json is not None:
        try:
            document = KritaDocumentMetadata.model_validate_json(document_metadata_json)
        except ValidationError as exc:
            raise HTTPException(
                status_code=422,
                detail="document_metadata_json must be a valid Krita document metadata object.",
            ) from exc
    try:
        request = StoryboardRequest(
            project_id=project_id,
            prompt=prompt,
            document=document,
        )
        project = context_service.get_or_default_context(request.project_id)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    images = await vision_service.read_images(image, [], settings)
    result = await ai_service.generate_response(
        system_prompt=build_system_prompt(
            project,
            task_instructions=STORYBOARD_PROMPT,
            document_metadata=_metadata_text(request.document),
        ),
        user_prompt=request.prompt,
        images=images,
        vision=True,
    )
    return APIEnvelope(
        success=True,
        module="storyboard_analysis",
        project_id=request.project_id,
        response=result,
    )
