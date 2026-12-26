from functools import lru_cache

from agnishakti_ai.config import get_settings
from agnishakti_ai.services.context_service import ContextService
from agnishakti_ai.services.openai_service import OpenAIService
from agnishakti_ai.services.vision_service import VisionService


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
