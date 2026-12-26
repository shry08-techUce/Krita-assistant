from io import BytesIO

from PIL import Image


def _png_bytes():
    image = Image.new("RGB", (8, 8), "white")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_character_pose_and_production_assist_endpoints(client):
    requests = [
        (
            "/animation/character",
            {
                "project_id": "character-project",
                "character_description": "A small courier with a heavy satchel.",
            },
            "animation_character",
        ),
        (
            "/animation/pose",
            {
                "project_id": "character-project",
                "action_description": "The courier turns around after hearing a sound.",
                "duration_frames": 24,
                "fps": 24,
            },
            "animation_pose",
        ),
        (
            "/animation/assist",
            {
                "project_id": "character-project",
                "current_stage": "in_between_planning",
                "task": "Plan spacing for a slow head turn.",
                "fps": 24,
                "frame_count": 18,
            },
            "animation_assist",
        ),
    ]

    for path, payload, expected_module in requests:
        response = client.post(path, json=payload)
        assert response.status_code == 200
        assert response.json()["module"] == expected_module
        assert response.json()["response"]["next_steps"]


def test_storyboard_endpoint_accepts_valid_image(client):
    response = client.post(
        "/storyboard/analyze",
        data={"project_id": "scene-1"},
        files={"image": ("board.png", _png_bytes(), "image/png")},
    )

    assert response.status_code == 200
    assert response.json()["module"] == "storyboard_analysis"


def test_project_context_get_and_session_append(client):
    saved = client.post(
        "/project/context",
        json={"project_id": "scene-2", "current_stage": "storyboard"},
    )
    assert saved.status_code == 200

    retrieved = client.get("/project/context/scene-2")
    assert retrieved.status_code == 200
    assert retrieved.json()["response"]["current_stage"] == "storyboard"

    session = client.post(
        "/project/session",
        json={
            "project_id": "scene-2",
            "action": "append",
            "message": {"role": "user", "content": "Hold the establishing shot longer."},
        },
    )
    assert session.status_code == 200
    assert len(session.json()["response"]["messages"]) == 1


def test_asset_upload_list_and_sequence_prepare(client):
    upload = client.post(
        "/assets/upload",
        params={"project_id": "sequence-project", "kind": "keyframe"},
        files={"image": ("frame.png", _png_bytes(), "image/png")},
    )
    assert upload.status_code == 200
    asset_id = upload.json()["response"]["asset_id"]

    assets = client.get("/assets/sequence-project")
    assert assets.status_code == 200
    assert len(assets.json()["response"]["assets"]) == 1

    prepared = client.post(
        "/animation/sequence/prepare",
        json={
            "project_id": "sequence-project",
            "scene": "scene_01",
            "shot": "shot_01",
            "fps": 24,
            "frame_asset_ids": [asset_id],
        },
    )
    assert prepared.status_code == 200
    assert prepared.json()["response"]["sequence_id"] == "scene_01_shot_01"
    assert prepared.json()["response"]["frames"][0]["frame_number"] == 1


def test_job_lifecycle(client):
    created = client.post(
        "/jobs",
        params={"project_id": "job-project", "operation": "test-operation"},
    )
    assert created.status_code == 200
    job_id = created.json()["response"]["job_id"]

    started = client.post(f"/jobs/{job_id}/start")
    assert started.status_code == 200

    cancelled = client.post(f"/jobs/{job_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["response"]["status"] in {"processing", "completed", "cancelled"}
