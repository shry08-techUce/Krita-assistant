import base64
from dataclasses import dataclass
from typing import Protocol

from fastapi import HTTPException
from openai import AsyncOpenAI

from agnishakti_ai.config import Settings


@dataclass(frozen=True)
class GeneratedImage:
    data: bytes
    mime_type: str


class ImageProvider(Protocol):
    async def generate(self, prompt: str, size: str, quality: str) -> GeneratedImage:
        ...


class OpenAIImageProvider:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: AsyncOpenAI | None = None

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None

    async def generate(self, prompt: str, size: str, quality: str) -> GeneratedImage:
        if not self._settings.openai_configured:
            raise HTTPException(status_code=503, detail="OpenAI image generation is not configured.")
        if self._client is None:
            key = self._settings.openai_api_key
            if key is None:
                raise HTTPException(status_code=503, detail="OpenAI image generation is not configured.")
            self._client = AsyncOpenAI(
                api_key=key.get_secret_value(),
                timeout=self._settings.request_timeout_seconds,
                max_retries=2,
            )
        response = await self._client.images.generate(
            model=self._settings.openai_image_model,
            prompt=prompt,
            size=size,
            quality=quality,
            response_format="b64_json",
        )
        if not response.data:
            raise HTTPException(status_code=502, detail="The image provider returned no image.")
        b64 = response.data[0].b64_json
        if not b64:
            raise HTTPException(status_code=502, detail="The image provider returned no base64 image data.")
        return GeneratedImage(data=base64.b64decode(b64), mime_type="image/png")


class LocalOpenAICompatibleImageProvider:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: AsyncOpenAI | None = None

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None

    async def generate(self, prompt: str, size: str, quality: str) -> GeneratedImage:
        if not self._settings.local_ai_base_url:
            raise HTTPException(status_code=503, detail="LOCAL_AI_BASE_URL is not configured.")
        if self._client is None:
            key = self._settings.local_ai_api_key
            self._client = AsyncOpenAI(
                api_key=key.get_secret_value() if key else "local",
                base_url=self._settings.local_ai_base_url,
                timeout=self._settings.request_timeout_seconds,
                max_retries=1,
            )
        response = await self._client.images.generate(
            model=self._settings.local_ai_model or "local-image-model",
            prompt=prompt,
            size=size,
            quality=quality,
            response_format="b64_json",
        )
        if not response.data or not response.data[0].b64_json:
            raise HTTPException(status_code=502, detail="The local image provider returned no image.")
        return GeneratedImage(
            data=base64.b64decode(response.data[0].b64_json),
            mime_type="image/png",
        )


def get_image_provider(settings: Settings) -> ImageProvider:
    provider = settings.ai_provider.strip().lower()
    if provider == "local":
        return LocalOpenAICompatibleImageProvider(settings)
    if provider != "openai":
        raise HTTPException(status_code=503, detail=f"Unsupported AI_PROVIDER: {provider}")
    return OpenAIImageProvider(settings)

