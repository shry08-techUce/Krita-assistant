import hashlib
import re
import threading
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from agnishakti_ai.config import Settings
from agnishakti_ai.schemas.common import AssetMetadata


PROJECT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class AssetService:
    def __init__(self, storage_path: Path, settings: Settings) -> None:
        self._root = storage_path.resolve()
        self._settings = settings
        self._lock = threading.RLock()
        self._root.mkdir(parents=True, exist_ok=True)

    def _project_root(self, project_id: str) -> Path:
        if not PROJECT_ID_PATTERN.fullmatch(project_id):
            raise HTTPException(status_code=422, detail="Invalid project_id.")
        root = (self._root / hashlib.sha256(project_id.encode("utf-8")).hexdigest()).resolve()
        if root.parent != self._root:
            raise HTTPException(status_code=422, detail="Invalid project_id.")
        root.mkdir(parents=True, exist_ok=True)
        return root

    async def store_upload(
        self,
        project_id: str,
        kind: str,
        upload: UploadFile,
        *,
        confirm_overwrite: bool = False,
    ) -> AssetMetadata:
        root = self._project_root(project_id)
        kind_root = (root / kind).resolve()
        if kind_root.parent != root:
            raise HTTPException(status_code=422, detail="Invalid asset kind.")
        kind_root.mkdir(parents=True, exist_ok=True)

        content = await upload.read(self._settings.max_upload_bytes + 1)
        await upload.close()
        if not content:
            raise HTTPException(status_code=422, detail="The uploaded asset is empty.")
        if len(content) > self._settings.max_upload_bytes:
            raise HTTPException(status_code=413, detail="The uploaded asset is too large.")
        try:
            with Image.open(BytesIO(content)) as image:
                image_format = image.format
                width, height = image.size
                if image_format not in {"PNG", "JPEG"}:
                    raise HTTPException(status_code=415, detail="Only PNG and JPEG assets are supported.")
                if width * height > self._settings.max_image_pixels:
                    raise HTTPException(status_code=413, detail="The uploaded asset exceeds the pixel limit.")
                image.verify()
        except HTTPException:
            raise
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="The uploaded file is not a valid PNG or JPEG.") from exc

        asset_id = uuid4().hex
        extension = ".png" if image_format == "PNG" else ".jpg"
        destination = kind_root / f"{asset_id}{extension}"
        with self._lock:
            if destination.exists() and not confirm_overwrite:
                raise HTTPException(status_code=409, detail="Confirmation is required before overwriting an asset.")
            destination.write_bytes(content)
        mime = "image/png" if extension == ".png" else "image/jpeg"
        safe_name = (upload.filename or destination.name).replace("/", "_").replace("\\", "_")
        return AssetMetadata(
            asset_id=asset_id,
            project_id=project_id,
            filename=safe_name,
            content_type=mime,
            size_bytes=len(content),
        )

    def list_assets(self, project_id: str) -> list[dict[str, object]]:
        root = self._project_root(project_id)
        return [
            {
                "asset_id": path.stem,
                "kind": path.parent.name,
                "filename": path.name,
                "size_bytes": path.stat().st_size,
            }
            for path in sorted(root.glob("*/*")) if path.is_file()
        ]

    def store_generated(
        self,
        project_id: str,
        kind: str,
        data: bytes,
        filename: str,
        confirm_overwrite: bool = False,
    ) -> AssetMetadata:
        root = self._project_root(project_id)
        kind_root = root / kind
        kind_root.mkdir(parents=True, exist_ok=True)
        if len(data) > self._settings.max_upload_bytes:
            raise HTTPException(status_code=413, detail="The generated asset is too large.")
        asset_id = uuid4().hex
        destination = kind_root / f"{asset_id}.png"
        with self._lock:
            if destination.exists() and not confirm_overwrite:
                raise HTTPException(status_code=409, detail="Confirmation is required before overwriting an asset.")
            destination.write_bytes(data)
        return AssetMetadata(
            asset_id=asset_id,
            project_id=project_id,
            filename=filename,
            content_type="image/png",
            size_bytes=len(data),
        )

    def resolve_asset(self, project_id: str, asset_id: str) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", asset_id):
            raise HTTPException(status_code=422, detail="Invalid asset_id.")
        root = self._project_root(project_id)
        matches = [path for path in root.glob("*/*") if path.is_file() and path.stem == asset_id]
        if not matches:
            raise HTTPException(status_code=404, detail="Asset was not found.")
        resolved = matches[0].resolve()
        if not resolved.is_relative_to(root.resolve()):
            raise HTTPException(status_code=422, detail="Asset path is outside the project.")
        return resolved
