def test_chat_uses_and_persists_managed_project_session(
    client,
    fake_ai_service,
):
    context_response = client.post(
        "/project/context",
        json={
            "project_id": "short-film",
            "name": "Short Film",
            "current_stage": "key_pose_creation",
            "description": "A quiet character moment.",
            "notes": ["Keep the action restrained."],
        },
    )
    assert context_response.status_code == 200

    response = client.post(
        "/chat",
        json={
            "project_id": "short-film",
            "prompt": "How can I make the turn feel hesitant?",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["module"] == "animation_chat"
    assert body["response"]["action"] == "Test response"
    assert "key_pose_creation" in fake_ai_service.last_request["system_prompt"]

    second_response = client.post(
        "/chat",
        json={
            "project_id": "short-film",
            "prompt": "And how should the shoulders settle?",
        },
    )
    assert second_response.status_code == 200
    assert len(fake_ai_service.last_request["conversation"]) == 2

    session = client.post(
        "/project/session",
        json={"project_id": "short-film", "action": "clear"},
    )
    assert session.status_code == 200
    assert session.json()["response"]["messages"] == []


def test_chat_rejects_unsafe_project_identifier(client):
    response = client.post(
        "/chat",
        json={"project_id": "../outside", "prompt": "Help with a walk cycle."},
    )

    assert response.status_code == 422
    assert response.json()["success"] is False
