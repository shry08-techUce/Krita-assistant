from io import BytesIO

from PIL import Image


def _png_bytes(color=(255, 0, 0, 255)):
    image = Image.new("RGBA", (16, 16), color)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_vision_accepts_canvas_and_optional_reference_images(
    client,
    fake_ai_service,
):
    response = client.post(
        "/vision/analyze",
        data={
            "project_id": "walk-cycle",
            "prompt": "Check the silhouette against this reference.",
            "document_metadata_json": '{"width": 1920, "height": 1080}',
        },
        files=[
            ("image", ("canvas.png", _png_bytes(), "image/png")),
            ("reference_images", ("reference.png", _png_bytes((0, 0, 255, 255)), "image/png")),
        ],
    )

    assert response.status_code == 200
    assert response.json()["module"] == "canvas_vision"
    assert len(fake_ai_service.last_request["images"]) == 2
    assert fake_ai_service.last_request["vision"] is True


def test_vision_rejects_non_image_upload(client):
    response = client.post(
        "/vision/analyze",
        data={"project_id": "walk-cycle"},
        files={"image": ("notes.txt", b"not an image", "text/plain")},
    )

    assert response.status_code == 422
    assert response.json()["success"] is False


def test_vision_rejects_unsupported_decoded_image_format(client):
    output = BytesIO()
    Image.new("RGB", (4, 4), "white").save(output, format="BMP")
    response = client.post(
        "/vision/analyze",
        files={"image": ("canvas.bmp", output.getvalue(), "image/bmp")},
    )

    assert response.status_code == 415


def test_vision_rejects_upload_larger_than_configured_limit(client):
    response = client.post(
        "/vision/analyze",
        files={"image": ("large.png", b"x" * (1024 * 1024 + 1), "image/png")},
    )

    assert response.status_code == 413
