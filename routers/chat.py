from fastapi import APIRouter, Depends, HTTPException

from agnishakti_ai.prompts.system_prompt import build_system_prompt
from agnishakti_ai.routers.dependencies import get_context_service, get_openai_service
from agnishakti_ai.schemas.chat import (
    ChatRequest,
    ProjectContext,
    ProjectSessionRequest,
    ProjectSessionState,
)
from agnishakti_ai.schemas.common import APIEnvelope, AssistantResponse
from agnishakti_ai.services.context_service import ContextService
from agnishakti_ai.services.openai_service import OpenAIService


router = APIRouter()


def _document_metadata(request: ChatRequest) -> str | None:
    if request.document is None:
        return None
    return request.document.model_dump_json(exclude_none=True)


@router.post(
    "/chat",
    response_model=APIEnvelope[AssistantResponse],
    operation_id="chat",
)
async def chat(
    request: ChatRequest,
    context_service: ContextService = Depends(get_context_service),
    ai_service: OpenAIService = Depends(get_openai_service),
) -> APIEnvelope[AssistantResponse]:
    try:
        project = context_service.get_or_default_context(request.project_id)
        messages = context_service.get_messages(request.project_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    system_prompt = build_system_prompt(
        project,
        task_instructions=(
            "Answer the user's animation or production question directly. "
            "If a request is underspecified, state a useful assumption and ask "
            "a concise follow-up only when it is essential."
        ),
        document_metadata=_document_metadata(request),
    )
    user_prompt = request.prompt
    if request.scene_context:
        user_prompt = f"Scene context: {request.scene_context}\n\nRequest: {user_prompt}"

    result = await ai_service.generate_response(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        conversation=[(message.role, message.content) for message in messages],
    )
    try:
        context_service.append_exchange(
            request.project_id,
            request.prompt,
            result.message,
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"AI response was generated, but project session could not be saved: {exc}",
        ) from exc
    return APIEnvelope(
        success=True,
        module="animation_chat",
        project_id=request.project_id,
        response=result,
    )


@router.post("/project/context", response_model=APIEnvelope[ProjectContext])
async def save_project_context(
    context: ProjectContext,
    context_service: ContextService = Depends(get_context_service),
) -> APIEnvelope[ProjectContext]:
    try:
        saved = context_service.save_context(context)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return APIEnvelope(
        success=True,
        module="project_context",
        project_id=saved.project_id,
        response=saved,
    )


@router.get(
    "/project/context/{project_id}",
    response_model=APIEnvelope[ProjectContext],
)
async def get_project_context(
    project_id: str,
    context_service: ContextService = Depends(get_context_service),
) -> APIEnvelope[ProjectContext]:
    try:
        context = context_service.get_context(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    if context is None:
        raise HTTPException(status_code=404, detail="Project context was not found.")
    return APIEnvelope(
        success=True,
        module="project_context",
        project_id=project_id,
        response=context,
    )


@router.post(
    "/project/session",
    response_model=APIEnvelope[ProjectSessionState],
)
async def update_project_session(
    request: ProjectSessionRequest,
    context_service: ContextService = Depends(get_context_service),
) -> APIEnvelope[ProjectSessionState]:
    try:
        if request.action == "clear":
            messages = context_service.clear_messages(request.project_id)
        else:
            assert request.message is not None
            messages = context_service.append_message(
                request.project_id,
                request.message,
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    state = ProjectSessionState(project_id=request.project_id, messages=messages)
    return APIEnvelope(
        success=True,
        module="project_session",
        project_id=request.project_id,
        response=state,
    )
