from agnishakti_ai.schemas.chat import ProjectContext, SessionMessage
from agnishakti_ai.services.context_service import ContextService


def test_project_context_and_session_survive_service_restart(tmp_path):
    storage_path = tmp_path / "projects"
    service = ContextService(storage_path, max_messages=4)
    service.save_context(
        ProjectContext(
            project_id="persisted-project",
            current_stage="storyboard",
            notes=["Maintain screen direction."],
        )
    )
    service.append_message(
        "persisted-project",
        SessionMessage(role="user", content="Keep the camera left of the axis."),
    )

    restarted_service = ContextService(storage_path, max_messages=4)

    assert restarted_service.get_context("persisted-project").current_stage == "storyboard"
    assert restarted_service.get_messages("persisted-project")[0].content == (
        "Keep the camera left of the axis."
    )
