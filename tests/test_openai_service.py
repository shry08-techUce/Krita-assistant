import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import SecretStr

from agnishakti_ai.config import Settings
from agnishakti_ai.schemas.common import AssistantResponse
from agnishakti_ai.services.openai_service import OpenAIService
from agnishakti_ai.services.vision_service import ValidatedImage


def test_openai_service_explains_missing_api_key():
    service = OpenAIService(Settings(_env_file=None, openai_api_key=None))

    with pytest.raises(HTTPException) as error:
        asyncio.run(
            service.generate_response(
                system_prompt="Animation assistant.",
                user_prompt="Help plan a pose.",
            )
        )

    assert error.value.status_code == 503
    assert "OPENAI_API_KEY" in error.value.detail


def test_structured_response_schema_requires_all_response_fields():
    schema = AssistantResponse.model_json_schema()

    assert set(schema["required"]) == {
        "action",
        "message",
        "observations",
        "suggestions",
        "animation_notes",
        "next_steps",
    }
    assert schema["additionalProperties"] is False


def test_openai_service_builds_structured_responses_without_network(monkeypatch):
    class FakeResponses:
        def __init__(self):
            self.arguments = None

        async def create(self, **kwargs):
            self.arguments = kwargs
            return SimpleNamespace(
                output_text=json.dumps(
                    {
                        "action": "Pose review",
                        "message": "Keep the silhouette clear.",
                        "observations": [],
                        "suggestions": [],
                        "animation_notes": ["Hold the anticipation."],
                        "next_steps": [],
                    }
                )
            )

    responses = FakeResponses()
    fake_client = SimpleNamespace(responses=responses)
    settings = Settings(
        _env_file=None,
        openai_api_key=SecretStr("test-only-key"),
        openai_model="configured-text-model",
        openai_vision_model="configured-vision-model",
    )
    service = OpenAIService(settings)
    monkeypatch.setattr(service, "_get_client", lambda: fake_client)
    image = ValidatedImage(
        data=b"png",
        mime_type="image/png",
        filename="private-local-name.png",
    )

    result = asyncio.run(
        service.generate_response(
            system_prompt="Animation assistant.",
            user_prompt="Review this canvas.",
            images=[image],
            vision=True,
        )
    )

    assert result.action == "Pose review"
    assert responses.arguments["model"] == "configured-vision-model"
    content = responses.arguments["input"][-1]["content"]
    assert content[-1]["image_url"] == "data:image/png;base64,cG5n"
    assert "private-local-name" not in str(content)
    assert responses.arguments["text"]["format"]["strict"] is True
