from functools import lru_cache

from agnishakti_ai.config import get_settings
from agnishakti_ai.services.context_service import ContextService
from agnishakti_ai.services.openai_service import OpenAIService
from agnishakti_ai.services.vision_service import VisionService
from agnishakti_ai.services.asset_service import AssetService
from agnishakti_ai.services.job_service import JobService
from agnishakti_ai.services.animation_service import AnimationService
from agnishakti_ai.services.ai_provider import get_image_provider


@lru_cache
def get_openai_service() -> OpenAIService:
    return OpenAIService(get_settings())


@lru_cache
def get_context_service() -> ContextService:
    settings = get_settings()
    return ContextService(
        storage_path=settings.context_storage_path,
        max_messages=settings.max_session_messages,
    )


@lru_cache
def get_vision_service() -> VisionService:
    return VisionService()


@lru_cache
def get_asset_service() -> AssetService:
    settings = get_settings()
    return AssetService(settings.asset_storage_path, settings)


@lru_cache
def get_job_service() -> JobService:
    return JobService(get_settings().job_storage_path)


@lru_cache
def get_animation_service() -> AnimationService:
    return AnimationService(get_settings(), get_asset_service())
