import base64
import logging
from typing import Sequence

from fastapi import HTTPException
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    RateLimitError,
)
from pydantic import ValidationError

from agnishakti_ai.config import Settings
from agnishakti_ai.schemas.common import AssistantResponse
from agnishakti_ai.services.vision_service import ValidatedImage


logger = logging.getLogger(__name__)


class OpenAIService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: AsyncOpenAI | None = None

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None

    async def generate_response(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        conversation: Sequence[tuple[str, str]] = (),
        images: Sequence[ValidatedImage] = (),
        vision: bool = False,
    ) -> AssistantResponse:
        if not self._settings.openai_configured:
            raise HTTPException(
                status_code=503,
                detail="OpenAI is not configured. Set OPENAI_API_KEY in agnishakti_ai\\.env.",
            )

        client = self._get_client()
        model = (
            self._settings.openai_vision_model
            if vision
            else self._settings.openai_model
        )
        input_messages: list[dict[str, object]] = [
            {
                "role": "system",
                "content": [{"type": "input_text", "text": system_prompt}],
            }
        ]
        for role, content in conversation:
            input_messages.append(
                {
                    "role": role,
                    "content": [{"type": "input_text", "text": content}],
                }
            )

        user_content: list[dict[str, object]] = [
            {"type": "input_text", "text": user_prompt}
        ]
        for index, image in enumerate(images):
            image_label = "Canvas image" if index == 0 else f"Reference image {index}"
            user_content.append({"type": "input_text", "text": image_label})
            encoded = base64.b64encode(image.data).decode("ascii")
            user_content.append(
                {
                    "type": "input_image",
                    "image_url": f"data:{image.mime_type};base64,{encoded}",
                    "detail": "auto",
                }
            )
        input_messages.append({"role": "user", "content": user_content})

        try:
            response = await client.responses.create(
                model=model,
                input=input_messages,
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "agnishakti_assistant_response",
                        "schema": AssistantResponse.model_json_schema(),
                        "strict": True,
                    }
                },
            )
        except RateLimitError as exc:
            raise HTTPException(
                status_code=429,
                detail="The OpenAI rate limit was reached. Please retry shortly.",
            ) from exc
        except APITimeoutError as exc:
            raise HTTPException(
                status_code=504,
                detail="The OpenAI request timed out. Please retry.",
            ) from exc
        except APIConnectionError as exc:
            raise HTTPException(
                status_code=502,
                detail="Could not connect to OpenAI. Check network connectivity and retry.",
            ) from exc
        except AuthenticationError as exc:
            raise HTTPException(
                status_code=502,
                detail="OpenAI rejected the configured API key. Check OPENAI_API_KEY.",
            ) from exc
        except APIStatusError as exc:
            logger.warning("OpenAI returned HTTP status %s.", exc.status_code)
            raise HTTPException(
                status_code=502,
                detail="OpenAI could not complete the request. Check model configuration and retry.",
            ) from exc

        output_text = response.output_text
        if not output_text:
            raise HTTPException(
                status_code=502,
                detail="OpenAI returned an empty response.",
            )
        try:
            return AssistantResponse.model_validate_json(output_text)
        except ValidationError as exc:
            logger.error("OpenAI returned output that did not match the response schema.")
            raise HTTPException(
                status_code=502,
                detail="OpenAI returned a response that did not match the required schema.",
            ) from exc

    def _get_client(self) -> AsyncOpenAI:
        if self._client is None:
            api_key = self._settings.openai_api_key
            if api_key is None:
                raise HTTPException(status_code=503, detail="OpenAI is not configured.")
            self._client = AsyncOpenAI(
                api_key=api_key.get_secret_value(),
                timeout=self._settings.request_timeout_seconds,
                max_retries=2,
            )
        return self._client
