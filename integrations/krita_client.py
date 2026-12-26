import json
import mimetypes
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen


class KritaAPIError(RuntimeError):
    """Raised when the local Agnishakti API cannot complete a request."""


class KritaAPIClient:
    """Small standard-library-only bridge for a Krita plugin or helper script."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8001",
        timeout_seconds: float = 60.0,
    ) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme != "http" or parsed.hostname not in {
            "127.0.0.1",
            "localhost",
            "::1",
        }:
            raise ValueError("The Krita bridge only permits an HTTP loopback API URL.")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("The Krita bridge URL must not include credentials or query data.")
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def health(self) -> dict[str, object]:
        return self._request_json("GET", "/health")

    def chat(self, payload: dict[str, object]) -> dict[str, object]:
        return self._request_json("POST", "/chat", payload)

    def save_project_context(self, payload: dict[str, object]) -> dict[str, object]:
        return self._request_json("POST", "/project/context", payload)

    def get_project_context(self, project_id: str) -> dict[str, object]:
        return self._request_json("GET", f"/project/context/{project_id}")

    def create_job(self, project_id: str, operation: str) -> dict[str, object]:
        return self._request_json(
            "POST",
            f"/jobs?project_id={quote(project_id, safe='')}&operation={quote(operation, safe='')}",
        )

    def get_job(self, job_id: str) -> dict[str, object]:
        return self._request_json("GET", f"/jobs/{job_id}")

    def cancel_job(self, job_id: str) -> dict[str, object]:
        return self._request_json("POST", f"/jobs/{job_id}/cancel")

    def analyze_storyboard(
        self,
        image_path: str | Path,
        *,
        project_id: str = "agnishakti",
        prompt: str = "Analyze the storyboard for shot clarity and continuity.",
        document_metadata: dict[str, object] | None = None,
    ) -> dict[str, object]:
        return self._multipart_image(
            "/storyboard/analyze",
            image_path,
            project_id=project_id,
            prompt=prompt,
            document_metadata=document_metadata,
        )

    def analyze_canvas(
        self,
        image_path: str | Path,
        *,
        project_id: str = "agnishakti",
        prompt: str = "Review the canvas and provide constructive production feedback.",
        document_metadata: dict[str, object] | None = None,
    ) -> dict[str, object]:
        return self._multipart_image(
            "/vision/analyze",
            image_path,
            project_id=project_id,
            prompt=prompt,
            document_metadata=document_metadata,
        )

    def _multipart_image(
        self,
        endpoint: str,
        image_path: str | Path,
        *,
        project_id: str,
        prompt: str,
        document_metadata: dict[str, object] | None,
    ) -> dict[str, object]:
        path = Path(image_path)
        try:
            image_data = path.read_bytes()
        except OSError as exc:
            raise KritaAPIError(f"Could not read the exported canvas image: {exc}") from exc
        mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        boundary = uuid.uuid4().hex
        body = bytearray()
        self._add_field(body, boundary, "project_id", project_id)
        self._add_field(body, boundary, "prompt", prompt)
        if document_metadata is not None:
            self._add_field(
                body,
                boundary,
                "document_metadata_json",
                json.dumps(document_metadata),
            )
        body.extend(f"--{boundary}\r\n".encode("ascii"))
        body.extend(
            (
                f'Content-Disposition: form-data; name="image"; '
                f'filename="{path.name.replace(chr(34), "_")}"\r\n'
            ).encode("utf-8")
        )
        body.extend(f"Content-Type: {mime_type}\r\n\r\n".encode("ascii"))
        body.extend(image_data)
        body.extend(b"\r\n")
        body.extend(f"--{boundary}--\r\n".encode("ascii"))
        return self._request(
            "POST",
            endpoint,
            bytes(body),
            content_type=f"multipart/form-data; boundary={boundary}",
        )

    def _request_json(
        self,
        method: str,
        endpoint: str,
        payload: dict[str, object] | None = None,
    ) -> dict[str, object]:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        return self._request(
            method,
            endpoint,
            body,
            content_type="application/json" if body is not None else None,
        )

    def _request(
        self,
        method: str,
        endpoint: str,
        body: bytes | None,
        *,
        content_type: str | None,
    ) -> dict[str, object]:
        headers = {"Accept": "application/json"}
        if content_type:
            headers["Content-Type"] = content_type
        request = Request(
            f"{self._base_url}{endpoint}",
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                error = json.loads(exc.read().decode("utf-8"))
                message = error.get("response", {}).get("error", str(exc))
            except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
                message = str(exc)
            raise KritaAPIError(f"Agnishakti API returned HTTP {exc.code}: {message}") from exc
        except (
            URLError,
            TimeoutError,
            UnicodeDecodeError,
            json.JSONDecodeError,
        ) as exc:
            raise KritaAPIError(f"Could not communicate with the Agnishakti API: {exc}") from exc
        if not isinstance(result, dict):
            raise KritaAPIError("The Agnishakti API returned an unexpected response.")
        return result

    @staticmethod
    def _add_field(body: bytearray, boundary: str, name: str, value: str) -> None:
        body.extend(f"--{boundary}\r\n".encode("ascii"))
        body.extend(
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("ascii")
        )
        body.extend(value.encode("utf-8"))
        body.extend(b"\r\n")
