from fastapi import APIRouter, Depends, HTTPException

from agnishakti_ai.prompts.animation_prompt import CHARACTER_PROMPT
from agnishakti_ai.prompts.system_prompt import build_system_prompt
from agnishakti_ai.routers.dependencies import get_context_service, get_openai_service
from agnishakti_ai.schemas.animation import CharacterRequest
from agnishakti_ai.schemas.common import APIEnvelope, AssistantResponse
from agnishakti_ai.services.context_service import ContextService
from agnishakti_ai.services.openai_service import OpenAIService


router = APIRouter()


@router.post(
    "/animation/character",
    response_model=APIEnvelope[AssistantResponse],
)
async def assist_character(
    request: CharacterRequest,
    context_service: ContextService = Depends(get_context_service),
    ai_service: OpenAIService = Depends(get_openai_service),
) -> APIEnvelope[AssistantResponse]:
    try:
        project = context_service.get_or_default_context(request.project_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    details = [
        f"Character: {request.character_description}",
        f"Goal: {request.goal}",
    ]
    if request.reference_notes:
        details.append(f"Reference notes: {request.reference_notes}")
    if request.document:
        details.append(f"Krita document: {request.document.model_dump_json(exclude_none=True)}")

    result = await ai_service.generate_response(
        system_prompt=build_system_prompt(
            project,
            task_instructions=CHARACTER_PROMPT,
        ),
        user_prompt="\n".join(details),
    )
    return APIEnvelope(
        success=True,
        module="animation_character",
        project_id=request.project_id,
        response=result,
    )
