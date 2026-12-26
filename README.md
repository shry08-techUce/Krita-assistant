# Agnishakti AI API

A standalone local FastAPI backend for animation-focused assistance in Krita.
It is a separate project and does not modify the existing Krita plugin or the
StudyBook backend.

## Existing Krita integration: inspected behavior

The currently installed `agnishakti_ai` Docker is read-only. It shows active
document metadata and the layer tree and can export a flattened PNG preview to
the Windows temporary directory. It does **not** make HTTP requests, upload
images, or send metadata to an AI service. The backend and optional standard
library client below provide an interface, but the currently installed Docker
is not connected to it. No end-to-end Krita integration is claimed.

The optional `integrations/krita_client.py` provides loopback-only calls that a
future plugin update can use. The plugin should call network methods from a
worker thread rather than block Krita's UI thread. The existing plugin was not
changed.

## Requirements and installation

- Windows 10/11, 64-bit
- Python 3.11 or newer
- An OpenAI API key and a model that supports the Responses API and structured
  outputs; image analysis also requires a vision-capable model

### PowerShell

Run from the workspace root (`D:\krita_api`). `py -3` selects an installed
Python 3 release; confirm it is Python 3.11 or newer:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r .\agnishakti_ai\requirements.txt
Copy-Item .\agnishakti_ai\.env.example .\agnishakti_ai\.env
# Edit .\agnishakti_ai\.env and set OPENAI_API_KEY
python -m uvicorn agnishakti_ai.main:app --host 127.0.0.1 --port 8001
```

If PowerShell blocks activation, use the commands without activation by
replacing `python` with `.\.venv\Scripts\python.exe`.

### Windows CMD

Run from `D:\krita_api`. `py -3` selects an installed Python 3 release:

```bat
py -3 -m venv .venv
.\.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r .\agnishakti_ai\requirements.txt
copy .\agnishakti_ai\.env.example .\agnishakti_ai\.env
notepad .\agnishakti_ai\.env
python -m uvicorn agnishakti_ai.main:app --host 127.0.0.1 --port 8001
```

The API binds to `127.0.0.1:8001` by default. Configuration is read from
`agnishakti_ai\.env`; environment variables override that file. Keep `.env`
private and do not send the OpenAI API key from Krita. The API key remains on
the backend.

Asset files, sequence metadata, and job state are stored locally under
`storage/assets`, `storage/assets/<project>/sequences`, and `storage/jobs`.
Original Krita artwork is never overwritten by backend asset operations.

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `OPENAI_API_KEY` | unset | Required for AI requests; never returned by the API |
| `OPENAI_MODEL` | `gpt-4.1-mini` | Text model name |
| `OPENAI_VISION_MODEL` | `gpt-4.1-mini` | Vision-capable model name |
| `API_HOST` | `127.0.0.1` | Bind address; keep loopback for local use |
| `API_PORT` | `8001` | Local API port |
| `REQUEST_TIMEOUT_SECONDS` | `60` | OpenAI request timeout |
| `MAX_UPLOAD_BYTES` | `10485760` | Maximum size for each image |
| `MAX_TOTAL_UPLOAD_BYTES` | `20971520` | Combined image limit per request |
| `MAX_IMAGE_DIMENSION` | `8192` | Maximum image width or height |
| `MAX_IMAGE_PIXELS` | `25000000` | Maximum decoded image pixel count |
| `MAX_REFERENCE_IMAGES` | `3` | Maximum reference images per vision request |
| `MAX_SESSION_MESSAGES` | `40` | Bounded stored conversation history |
| `CONTEXT_STORAGE_PATH` | `agnishakti_ai/storage/projects` | Local JSON context directory |
| `ASSET_STORAGE_PATH` | `agnishakti_ai/storage/assets` | Character, pose, generated, and sequence assets |
| `JOB_STORAGE_PATH` | `agnishakti_ai/storage/jobs` | Persisted asynchronous job state |
| `AI_PROVIDER` | `openai` | `openai` or an OpenAI-compatible `local` image provider |
| `OPENAI_IMAGE_MODEL` | `gpt-image-1` | OpenAI image-generation model |
| `LOCAL_AI_BASE_URL` | unset | OpenAI-compatible local provider base URL |
| `LOCAL_AI_API_KEY` | unset | Optional local provider API key |
| `LOCAL_AI_MODEL` | unset | Optional local image-generation model |
| `FFMPEG_PATH` | `ffmpeg` | Executable name or absolute FFmpeg path |
| `BLENDER_PATH` | unset | Reserved optional Blender executable path |
| `ALLOW_DESTRUCTIVE_OPERATIONS` | `false` | Enables destructive-operation policy checks |

Model defaults are centralized in configuration and can be changed without
editing application code. Select models available to your OpenAI account.

## API

Swagger UI: `http://127.0.0.1:8001/docs`

Every successful endpoint returns `success`, `module`, `project_id`, and a
Pydantic-validated `response`. Errors use the same envelope with
`success: false` and an `error` field under `response`.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Readiness and whether an API key is configured |
| `POST /chat` | Animation chat with managed project history |
| `POST /vision/analyze` | Review a canvas image and optional references |
| `POST /animation/character` | Character sheets and consistency planning |
| `POST /animation/pose` | Key-pose and action-beat planning |
| `POST /animation/assist` | Production-stage-aware workflow assistance |
| `POST /storyboard/analyze` | Storyboard and shot-continuity analysis |
| `POST /project/context` | Create or replace explicit project context |
| `GET /project/context/{project_id}` | Retrieve saved project context |
| `POST /project/session` | Append one message or clear saved session history |
| `POST /assets/upload` | Store a validated PNG/JPEG character or animation asset |
| `GET /assets/{project_id}` | List stored project assets |
| `POST /animation/image` | Generate an image through OpenAI or an OpenAI-compatible local provider |
| `POST /animation/sequence/prepare` | Normalize ordered assets into a numbered Krita-import sequence |
| `GET /animation/sequence/{project_id}/{sequence_id}` | Retrieve sequence frame metadata |
| `POST /animation/export` | Export MP4, GIF, or WebM with FFmpeg |
| `POST /jobs` | Create a persistent background job |
| `POST /jobs/{job_id}/start` | Start a job and record progress |
| `GET /jobs/{job_id}` | Retrieve job status and result |
| `POST /jobs/{job_id}/cancel` | Cancel a job |
| `POST /jobs/{job_id}/retry` | Retry a failed or cancelled job |
| `WS /jobs/ws/{job_id}` | Stream persisted job progress |

### JSON examples

```json
{
  "project_id": "walk-cycle",
  "prompt": "Plan a 24-frame walk cycle with a clear passing pose."
}
```

```json
{
  "project_id": "walk-cycle",
  "current_stage": "key_pose_creation",
  "task": "Plan a hesitant character turn.",
  "fps": 24,
  "frame_count": 36
}
```

Project context example:

```json
{
  "project_id": "walk-cycle",
  "name": "Mira's First Walk",
  "current_stage": "key_pose_creation",
  "description": "A short hand-drawn character animation.",
  "notes": ["Keep the timing restrained."]
}
```

To clear history, call `POST /project/session` with
`{"project_id":"walk-cycle","action":"clear"}`. To append one explicitly
managed message, use `action: "append"` and a `message` object with role
`user` or `assistant`. Chat requests automatically save the user prompt and
assistant response after a successful AI response. History is capped by
`MAX_SESSION_MESSAGES`.

### Image requests

`POST /vision/analyze` and `POST /storyboard/analyze` accept
`multipart/form-data`. Both require an `image` PNG/JPEG file. Canvas analysis
also accepts up to `MAX_REFERENCE_IMAGES` repeated `reference_images` parts.
Other fields are `project_id`, `prompt`, and optional
`document_metadata_json` (a JSON string containing document name, dimensions,
resolution, color model/depth, and layer names). The API verifies decoded image
format, size, dimensions, and pixel count. Images are processed in memory,
forwarded to OpenAI, and not saved as artwork.

Example PowerShell request:

```powershell
curl.exe -X POST "http://127.0.0.1:8001/vision/analyze" `
  -F "project_id=walk-cycle" `
  -F "prompt=Review the pose silhouette" `
  -F "document_metadata_json={`"width`":1920,`"height`":1080}" `
  -F "image=@D:\art\preview.png;type=image/png"
```

Example Python use by a future Krita plugin/helper:

```python
from agnishakti_ai.integrations.krita_client import KritaAPIClient

client = KritaAPIClient()
health = client.health()
result = client.analyze_canvas(
    r"C:\Users\Artist\AppData\Local\Temp\canvas-preview.png",
    project_id="walk-cycle",
    document_metadata={"width": 1920, "height": 1080},
)
```

The bridge client accepts loopback HTTP URLs only. Use it from a background
worker in a GUI plugin. The current Docker does not call this client.

### Image generation providers

OpenAI image generation requires `OPENAI_API_KEY` and an available image model
(default `gpt-image-1`). Set `AI_PROVIDER=local` and `LOCAL_AI_BASE_URL` to use
an OpenAI-compatible local image endpoint. The local endpoint must implement
`POST /v1/images/generations` and return base64 image data. No external provider
is called by the test suite.

## Testing

The test suite uses a fake AI service; it does not make billable OpenAI calls.
From `D:\krita_api`:

```powershell
python -m pytest .\agnishakti_ai\tests -q
```

Check syntax without running the server:

```powershell
python -m compileall .\agnishakti_ai
```

After startup, verify:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
```

## Troubleshooting

- **503, OpenAI not configured:** Set `OPENAI_API_KEY` in
  `agnishakti_ai\.env`, then restart the API process.
- **502, key rejected or request failed:** Verify the key, model availability,
  network access, and Responses API support. The server does not expose the key
  in responses or logs.
- **429:** OpenAI rate limiting; retry after a short delay.
- **504:** Request timeout; retry or increase `REQUEST_TIMEOUT_SECONDS`.
- **413 / 415 / 422 on image upload:** Check file size, PNG/JPEG format,
  dimensions, pixel count, and optional metadata JSON.
- **Krita cannot connect:** Confirm the API is running on
  `127.0.0.1:8001`. The installed Docker currently has no network calls, so it
  will not connect until a plugin-side update is separately implemented and
  tested.
- **Context write error:** Ensure the configured `CONTEXT_STORAGE_PATH` is
  writable. Project context and bounded chat history are stored as local JSON;
  canvas images are not persisted.

## Privacy and operational notes

- The API is local-only by default and has no permissive browser CORS policy.
- OpenAI credentials are only read by the backend from `.env` or environment
  variables.
- Images are validated in memory and sent to the configured OpenAI model; the
  API does not archive uploads.
- Explicit project context and chat history are stored locally under
  `storage/projects`; clear session history with the project-session endpoint.
- OpenAI requests are asynchronous, bounded by a configurable timeout, and
  use the official OpenAI Python SDK Responses API with a strict JSON schema.
- No local AI model, GPU, Docker replacement, or background worker is started.
# Krita-assistant
