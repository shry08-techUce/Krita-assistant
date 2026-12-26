from fastapi import APIRouter, Depends, HTTPException

from agnishakti_ai.prompts.animation_prompt import POSE_PROMPT, assist_prompt
from agnishakti_ai.prompts.system_prompt import build_system_prompt
from agnishakti_ai.routers.dependencies import get_context_service, get_openai_service
from agnishakti_ai.schemas.animation import (
    AnimationAssistRequest,
    PoseRequest,
)
from agnishakti_ai.schemas.common import APIEnvelope, AssistantResponse
from agnishakti_ai.services.context_service import ContextService
from agnishakti_ai.services.openai_service import OpenAIService


router = APIRouter()


@router.post(
    "/animation/pose",
    response_model=APIEnvelope[AssistantResponse],
)
async def assist_pose(
    request: PoseRequest,
    context_service: ContextService = Depends(get_context_service),
    ai_service: OpenAIService = Depends(get_openai_service),
) -> APIEnvelope[AssistantResponse]:
    try:
        project = context_service.get_or_default_context(request.project_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    constraints = [
        f"Action: {request.action_description}",
        f"Duration (frames): {request.duration_frames or 'not specified'}",
        f"Frame rate (FPS): {request.fps or 'not specified'}",
    ]
    if request.style_notes:
        constraints.append(f"Style notes: {request.style_notes}")
    result = await ai_service.generate_response(
        system_prompt=build_system_prompt(
            project,
            task_instructions=POSE_PROMPT,
        ),
        user_prompt="\n".join(constraints),
    )
    return APIEnvelope(
        success=True,
        module="animation_pose",
        project_id=request.project_id,
        response=result,
    )


@router.post(
    "/animation/assist",
    response_model=APIEnvelope[AssistantResponse],
)
async def assist_animation(
    request: AnimationAssistRequest,
    context_service: ContextService = Depends(get_context_service),
    ai_service: OpenAIService = Depends(get_openai_service),
) -> APIEnvelope[AssistantResponse]:
    try:
        project = context_service.get_or_default_context(request.project_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    stage = request.current_stage or project.current_stage
    details = [
        f"Task: {request.task}",
        f"FPS: {request.fps or 'not specified'}",
        f"Frame count: {request.frame_count or 'not specified'}",
    ]
    if request.document:
        details.append(f"Krita document: {request.document.model_dump_json(exclude_none=True)}")
    result = await ai_service.generate_response(
        system_prompt=build_system_prompt(
            project,
            task_instructions=assist_prompt(stage),
        ),
        user_prompt="\n".join(details),
    )
    return APIEnvelope(
        success=True,
        module="animation_assist",
        project_id=request.project_id,
        response=result,
    )
