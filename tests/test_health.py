from agnishakti_ai.config import get_settings


def test_health_reports_service_and_credential_readiness(client):
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["module"] == "health"
    assert body["response"]["status"] == "ok"
    assert body["response"]["openai_configured"] is get_settings().openai_configured
