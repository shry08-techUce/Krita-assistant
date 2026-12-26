import asyncio
import json
import re
import shutil
from pathlib import Path

from fastapi import HTTPException
from PIL import Image

from agnishakti_ai.config import Settings
from agnishakti_ai.services.asset_service import AssetService


SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class AnimationService:
    def __init__(self, settings: Settings, assets: AssetService) -> None:
        self._settings = settings
        self._assets = assets
        self._root = settings.asset_storage_path.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def prepare_sequence(
        self,
        project_id: str,
        scene: str,
        shot: str,
        fps: float,
        frame_asset_ids: list[str],
        confirm_overwrite: bool,
    ) -> dict[str, object]:
        if not SAFE_NAME.fullmatch(scene) or not SAFE_NAME.fullmatch(shot):
            raise HTTPException(status_code=422, detail="Scene and shot names must be safe identifiers.")
        sequence_id = f"{scene}_{shot}"
        project_root = self._assets._project_root(project_id)
        sequence_dir = project_root / "sequences" / sequence_id
        if sequence_dir.exists() and not confirm_overwrite:
            raise HTTPException(status_code=409, detail="Confirmation is required before overwriting a sequence.")
        sequence_dir.mkdir(parents=True, exist_ok=True)

        ordered: list[dict[str, object]] = []
        for index, asset_id in enumerate(frame_asset_ids, start=1):
            source = self._assets.resolve_asset(project_id, asset_id)
            frame_name = f"{sequence_id}_f{index:06d}.png"
            destination = sequence_dir / frame_name
            if destination.exists() and not confirm_overwrite:
                raise HTTPException(status_code=409, detail="Confirmation is required before overwriting frames.")
            with Image.open(source) as image:
                image.convert("RGBA").save(destination, format="PNG")
            ordered.append({
                "frame_number": index,
                "filename": frame_name,
                "asset_id": asset_id,
            })

        metadata = {
            "sequence_id": sequence_id,
            "project_id": project_id,
            "scene": scene,
            "shot": shot,
            "fps": fps,
            "frames": ordered,
        }
        (sequence_dir / "sequence.json").write_text(
            json.dumps(metadata, indent=2),
            encoding="utf-8",
        )
        return metadata

    def get_sequence(self, project_id: str, sequence_id: str) -> dict[str, object]:
        if not SAFE_NAME.fullmatch(sequence_id):
            raise HTTPException(status_code=422, detail="Invalid sequence_id.")
        project_root = self._assets._project_root(project_id)
        sequence_dir = project_root / "sequences" / sequence_id
        metadata_path = sequence_dir / "sequence.json"
        if not metadata_path.exists():
            raise HTTPException(status_code=404, detail="Sequence was not found.")
        try:
            return json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=500, detail="Unable to read sequence metadata.") from exc

    async def export_sequence(
        self,
        project_id: str,
        sequence_id: str,
        output_format: str,
        confirm_overwrite: bool,
    ) -> dict[str, object]:
        metadata = self.get_sequence(project_id, sequence_id)
        project_root = self._assets._project_root(project_id)
        sequence_dir = project_root / "sequences" / sequence_id
        extension = {"mp4": ".mp4", "gif": ".gif", "webm": ".webm"}[output_format]
        output = sequence_dir / f"{sequence_id}{extension}"
        if output.exists() and not confirm_overwrite:
            raise HTTPException(status_code=409, detail="Confirmation is required before overwriting export output.")

        frame_paths = sorted(sequence_dir.glob(f"{sequence_id}_f*.png")) + sorted(sequence_dir.glob(f"{sequence_id}_f*.jpg"))
        if not frame_paths:
            raise HTTPException(status_code=404, detail="The sequence has no frames.")
        fps = float(metadata["fps"])
        ffmpeg = shutil.which(self._settings.ffmpeg_path) or self._settings.ffmpeg_path
        if shutil.which(ffmpeg) is None and not Path(ffmpeg).exists():
            raise HTTPException(status_code=503, detail="FFmpeg is not installed or FFMPEG_PATH is invalid.")

        source_pattern = str(sequence_dir / f"{sequence_id}_f%06d{frame_paths[0].suffix}")
        command = [
            ffmpeg,
            "-y" if confirm_overwrite else "-n",
            "-framerate",
            str(fps),
            "-i",
            source_pattern,
            "-an",
        ]
        if output_format == "mp4":
            command.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p"])
        elif output_format == "gif":
            command.extend(["-vf", "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse"])
        else:
            command.extend(["-c:v", "libvpx-vp9"])
        command.append(str(output))

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()
        if process.returncode != 0:
            message = stderr.decode("utf-8", errors="replace")[-4000:]
            raise HTTPException(status_code=502, detail=f"FFmpeg export failed: {message}")
        return {
            "sequence_id": sequence_id,
            "format": output_format,
            "path": str(output),
            "frame_count": len(frame_paths),
        }
