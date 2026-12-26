import asyncio

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect

from agnishakti_ai.prompts.animation_prompt import POSE_PROMPT, assist_prompt
from agnishakti_ai.prompts.system_prompt import build_system_prompt
from agnishakti_ai.routers.dependencies import (
    get_animation_service,
    get_asset_service,
    get_context_service,
    get_job_service,
    get_openai_service,
)
from agnishakti_ai.schemas.animation import (
    AnimationAssistRequest,
    ExportRequest,
    ImageGenerateRequest,
    PoseRequest,
    PrepareSequenceRequest,
)
from agnishakti_ai.schemas.common import APIEnvelope, AssistantResponse, AssetMetadata, JobState
from agnishakti_ai.services.context_service import ContextService
from agnishakti_ai.services.openai_service import OpenAIService
from agnishakti_ai.services.asset_service import AssetService
from agnishakti_ai.services.job_service import JobService
from agnishakti_ai.services.animation_service import AnimationService
from agnishakti_ai.services.ai_provider import get_image_provider
from agnishakti_ai.config import get_settings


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


@router.post("/assets/upload", response_model=APIEnvelope[AssetMetadata])
async def upload_asset(
    project_id: str = "agnishakti",
    kind: str = "reference",
    confirm_overwrite: bool = False,
    image: UploadFile = File(...),
    assets: AssetService = Depends(get_asset_service),
) -> APIEnvelope[AssetMetadata]:
    if kind not in {"reference", "pose", "keyframe", "inbetween", "background", "export"}:
        raise HTTPException(status_code=422, detail="Invalid asset kind.")
    metadata = await assets.store_upload(
        project_id,
        kind,
        image,
        confirm_overwrite=confirm_overwrite,
    )
    return APIEnvelope(
        success=True,
        module="asset_storage",
        project_id=project_id,
        response=metadata,
    )


@router.get("/assets/{project_id}")
async def list_assets(
    project_id: str,
    assets: AssetService = Depends(get_asset_service),
) -> dict[str, object]:
    return {
        "success": True,
        "module": "asset_storage",
        "project_id": project_id,
        "response": {"assets": assets.list_assets(project_id)},
    }


@router.post("/animation/image")
async def generate_image(
    request: ImageGenerateRequest,
    assets: AssetService = Depends(get_asset_service),
) -> dict[str, object]:
    provider = get_image_provider(get_settings())
    prompt = request.prompt
    if request.style:
        prompt = f"{request.prompt}\nStyle: {request.style}"

    async def operation(progress):
        progress(20)
        generated = await provider.generate(prompt, request.size, request.quality)
        progress(80)
        metadata = assets.store_generated(
            request.project_id,
            "generated",
            generated.data,
            "generated.png",
            confirm_overwrite=request.confirm_overwrite,
        )
        return {
            "asset": metadata.model_dump(),
            "provider": get_settings().ai_provider,
            "mime_type": generated.mime_type,
        }

    return {
        "success": True,
        "module": "image_generation",
        "project_id": request.project_id,
        "response": await operation(lambda _: None),
    }


@router.post("/animation/sequence/prepare")
async def prepare_sequence(
    request: PrepareSequenceRequest,
    animation: AnimationService = Depends(get_animation_service),
) -> dict[str, object]:
    result = animation.prepare_sequence(
        request.project_id,
        request.scene,
        request.shot,
        request.fps,
        request.frame_asset_ids,
        request.confirm_overwrite,
    )
    return {
        "success": True,
        "module": "animation_sequence",
        "project_id": request.project_id,
        "response": result,
    }


@router.get("/animation/sequence/{project_id}/{sequence_id}")
async def get_sequence(
    project_id: str,
    sequence_id: str,
    animation: AnimationService = Depends(get_animation_service),
) -> dict[str, object]:
    result = animation.get_sequence(project_id, sequence_id)
    return {
        "success": True,
        "module": "animation_sequence",
        "project_id": project_id,
        "response": result,
    }


@router.post("/animation/export")
async def export_sequence(
    request: ExportRequest,
    animation: AnimationService = Depends(get_animation_service),
) -> dict[str, object]:
    result = await animation.export_sequence(
        request.project_id,
        request.sequence_id,
        request.format,
        request.confirm_overwrite,
    )
    return {
        "success": True,
        "module": "animation_export",
        "project_id": request.project_id,
        "response": result,
    }


@router.post("/jobs", response_model=APIEnvelope[JobState])
async def create_job(
    project_id: str,
    operation: str,
    jobs: JobService = Depends(get_job_service),
) -> APIEnvelope[JobState]:
    state = jobs.create(project_id, operation)
    return APIEnvelope(
        success=True,
        module="job_management",
        project_id=project_id,
        response=state,
    )


@router.get("/jobs/{job_id}", response_model=APIEnvelope[JobState])
async def get_job(
    job_id: str,
    jobs: JobService = Depends(get_job_service),
) -> APIEnvelope[JobState]:
    state = jobs.get(job_id)
    return APIEnvelope(
        success=True,
        module="job_management",
        project_id=state.project_id,
        response=state,
    )


@router.post("/jobs/{job_id}/cancel", response_model=APIEnvelope[JobState])
async def cancel_job(
    job_id: str,
    jobs: JobService = Depends(get_job_service),
) -> APIEnvelope[JobState]:
    state = jobs.cancel(job_id)
    return APIEnvelope(
        success=True,
        module="job_management",
        project_id=state.project_id,
        response=state,
    )


@router.post("/jobs/{job_id}/start", response_model=APIEnvelope[JobState])
async def start_job(
    job_id: str,
    jobs: JobService = Depends(get_job_service),
) -> APIEnvelope[JobState]:
    state = jobs.get(job_id)
    if state.status not in {"queued", "cancelled"}:
        raise HTTPException(status_code=409, detail="Job is not in a startable state.")

    async def operation(progress):
        for value in (20, 40, 60, 80):
            progress(value)
            await asyncio.sleep(0.05)
        return {"operation": state.operation, "completed": True}

    jobs.start(job_id, operation)
    state = jobs.get(job_id)
    return APIEnvelope(
        success=True,
        module="job_management",
        project_id=state.project_id,
        response=state,
    )


@router.post("/jobs/{job_id}/retry", response_model=APIEnvelope[JobState])
async def retry_job(
    job_id: str,
    jobs: JobService = Depends(get_job_service),
) -> APIEnvelope[JobState]:
    state = jobs.get(job_id)
    async def operation(progress):
        progress(50)
        await asyncio.sleep(0.05)
        progress(100)
        return {"operation": state.operation, "retried": True}

    retried = jobs.retry(job_id, operation)
    return APIEnvelope(
        success=True,
        module="job_management",
        project_id=state.project_id,
        response=retried,
    )


@router.websocket("/jobs/ws/{job_id}")
async def job_progress(websocket: WebSocket, job_id: str) -> None:
    await websocket.accept()
    jobs = get_job_service()
    try:
        while True:
            state = jobs.get(job_id)
            await websocket.send_json(state.model_dump())
            if state.status in {"completed", "failed", "cancelled"}:
                break
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        return
