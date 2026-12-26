from dataclasses import dataclass
from io import BytesIO

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from agnishakti_ai.config import Settings


@dataclass(frozen=True)
class ValidatedImage:
    data: bytes
    mime_type: str
    filename: str


class VisionService:
    async def read_images(
        self,
        primary: UploadFile,
        references: list[UploadFile],
        settings: Settings,
    ) -> list[ValidatedImage]:
        if len(references) > settings.max_reference_images:
            await self._close_all([primary, *references])
            raise HTTPException(
                status_code=413,
                detail=f"A maximum of {settings.max_reference_images} reference images is allowed.",
            )

        uploads = [primary, *references]
        images: list[ValidatedImage] = []
        total_size = 0
        try:
            for upload in uploads:
                content = await upload.read(settings.max_upload_bytes + 1)
                if len(content) > settings.max_upload_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Each image must be no larger than {settings.max_upload_bytes} bytes.",
                    )
                total_size += len(content)
                if total_size > settings.max_total_upload_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Combined image uploads must be no larger than {settings.max_total_upload_bytes} bytes.",
                    )
                images.append(self._validate_image(content, upload.filename or "image", settings))
        finally:
            await self._close_all(uploads)
        return images

    @staticmethod
    async def _close_all(uploads: list[UploadFile]) -> None:
        for upload in uploads:
            await upload.close()

    @staticmethod
    def _validate_image(
        content: bytes,
        filename: str,
        settings: Settings,
    ) -> ValidatedImage:
        if not content:
            raise HTTPException(status_code=422, detail="The uploaded image is empty.")
        try:
            with Image.open(BytesIO(content)) as image:
                image_format = image.format
                width, height = image.size
                if image_format not in {"PNG", "JPEG"}:
                    raise HTTPException(
                        status_code=415,
                        detail="Only PNG and JPEG images are supported.",
                    )
                if (
                    width > settings.max_image_dimension
                    or height > settings.max_image_dimension
                    or width * height > settings.max_image_pixels
                ):
                    raise HTTPException(
                        status_code=413,
                        detail="The image exceeds the configured dimension or pixel limit.",
                    )
                image.verify()
            with Image.open(BytesIO(content)) as decoded:
                decoded.load()
        except HTTPException:
            raise
        except (
            UnidentifiedImageError,
            OSError,
            Image.DecompressionBombError,
            SyntaxError,
            ValueError,
        ) as exc:
            raise HTTPException(
                status_code=422,
                detail="The uploaded file is not a valid PNG or JPEG image.",
            ) from exc

        mime_type = "image/png" if image_format == "PNG" else "image/jpeg"
        return ValidatedImage(data=content, mime_type=mime_type, filename=filename)
