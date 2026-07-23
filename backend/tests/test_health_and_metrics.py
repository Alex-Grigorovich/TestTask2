from __future__ import annotations


def test_health_endpoint_reports_dependencies(app_client):
    response = app_client.get("/api/health")
    assert response.status_code == 200

    body = response.json()
    assert body["status"] in {"ok", "degraded"}
    dependency_names = {dep["name"] for dep in body["dependencies"]}
    assert {"file_storage", "ai_provider", "email_smtp"}.issubset(dependency_names)

    ai_dependency = next(dep for dep in body["dependencies"] if dep["name"] == "ai_provider")
    # No OPENAI_API_KEY configured in tests.
    assert ai_dependency["status"] == "disabled"


def test_metrics_endpoint_reflects_submissions(app_client, valid_contact_payload):
    baseline = app_client.get("/api/metrics").json()
    assert baseline["successful_submissions"] == 0

    app_client.post("/api/contact", json=valid_contact_payload)

    updated = app_client.get("/api/metrics").json()
    assert updated["total_requests"] == 1
    assert updated["successful_submissions"] == 1
    assert updated["ai_calls_fallback"] == 1
    assert sum(updated["by_sentiment"].values()) == 1
    assert sum(updated["by_category"].values()) == 1
    assert updated["last_submission_at"] is not None
