from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from agnishakti_ai.config import get_settings
from agnishakti_ai.routers import animation, character, chat, storyboard, vision
from agnishakti_ai.routers.dependencies import get_openai_service


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await get_openai_service().close()


app = FastAPI(
    title="Agnishakti AI API",
    description=(
        "Local animation-production assistant API for Krita. The API does not "
        "access Krita directly; the Docker must explicitly upload image data and "
        "document metadata."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(chat.router)
app.include_router(vision.router)
app.include_router(character.router)
app.include_router(animation.router)
app.include_router(storyboard.router)


@app.exception_handler(HTTPException)
async def http_exception_handler(_, exc: HTTPException) -> JSONResponse:
    message = exc.detail if isinstance(exc.detail, str) else "Request could not be completed."
    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={
            "success": False,
            "module": "error",
            "project_id": None,
            "response": {"error": message},
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {
            "location": [str(part) for part in error.get("loc", ())],
            "message": error.get("msg", "Invalid value."),
            "type": error.get("type", "validation_error"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "module": "error",
            "project_id": None,
            "response": {
                "error": "Request validation failed.",
                "details": errors,
            },
        },
    )


@app.get("/health", operation_id="health")
async def health() -> dict[str, object]:
    settings = get_settings()
    return {
        "success": True,
        "module": "health",
        "project_id": None,
        "response": {
            "status": "ok",
            "openai_configured": settings.openai_configured,
        },
    }


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "agnishakti_ai.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
    )
