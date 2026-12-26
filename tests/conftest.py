from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agnishakti_ai.config import Settings
from agnishakti_ai.main import app
from agnishakti_ai.routers.dependencies import (
    get_context_service,
    get_openai_service,
    get_vision_service,
)
from agnishakti_ai.services.context_service import ContextService
from agnishakti_ai.services.vision_service import VisionService


class FakeOpenAIService:
    async def generate_response(self, **kwargs):
        from agnishakti_ai.schemas.common import AssistantResponse

        self.last_request = kwargs
        return AssistantResponse(
            action="Test response",
            message="A clear silhouette will improve the pose.",
            observations=["The request was received."],
            suggestions=["Clarify the line of action."],
            animation_notes=["Keep the center of gravity readable."],
            next_steps=["Review the key pose."],
        )

    async def close(self):
        pass


@pytest.fixture
def fake_ai_service():
    return FakeOpenAIService()


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        context_storage_path=tmp_path / "projects",
        max_upload_bytes=1024 * 1024,
        max_total_upload_bytes=2 * 1024 * 1024,
        max_image_dimension=1024,
        max_image_pixels=1_000_000,
        max_reference_images=2,
    )


@pytest.fixture
def client(test_settings: Settings, fake_ai_service: FakeOpenAIService):
    context_service = ContextService(
        test_settings.context_storage_path,
        max_messages=test_settings.max_session_messages,
    )
    app.dependency_overrides[get_openai_service] = lambda: fake_ai_service
    app.dependency_overrides[get_context_service] = lambda: context_service
    app.dependency_overrides[get_vision_service] = lambda: VisionService()
    from agnishakti_ai.config import get_settings

    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
