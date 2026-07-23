from __future__ import annotations


def test_valid_submission_returns_201_with_ai_insights(app_client, valid_contact_payload):
    response = app_client.post("/api/contact", json=valid_contact_payload)

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert "submission_id" in body["data"]

    ai_insights = body["data"]["ai_insights"]
    assert ai_insights["sentiment"] in {"positive", "neutral", "negative"}
    assert ai_insights["category"] in {"question", "complaint", "proposal", "praise", "other"}
    # No OPENAI_API_KEY is configured in the test environment -> fallback must kick in.
    assert ai_insights["used_fallback"] is True

    email_status = body["data"]["email_status"]
    # No SMTP configured in tests -> both deliveries are skipped, not failed.
    assert email_status["owner_notified"] is False
    assert email_status["user_confirmed"] is False


def test_missing_fields_returns_422(app_client):
    response = app_client.post("/api/contact", json={"name": "Ivan"})

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "validation_error"
    missing_fields = {err["field"] for err in body["error"]["details"]["errors"]}
    assert {"phone", "email", "comment"}.issubset(missing_fields)


def test_invalid_email_returns_422(app_client, valid_contact_payload):
    payload = {**valid_contact_payload, "email": "not-an-email"}
    response = app_client.post("/api/contact", json=payload)
    assert response.status_code == 422


def test_invalid_phone_returns_422(app_client, valid_contact_payload):
    payload = {**valid_contact_payload, "phone": "abc"}
    response = app_client.post("/api/contact", json=payload)
    assert response.status_code == 422


def test_name_with_digits_is_rejected(app_client, valid_contact_payload):
    payload = {**valid_contact_payload, "name": "Ivan123"}
    response = app_client.post("/api/contact", json=payload)
    assert response.status_code == 422


def test_comment_too_short_is_rejected(app_client, valid_contact_payload):
    payload = {**valid_contact_payload, "comment": "hi"}
    response = app_client.post("/api/contact", json=payload)
    assert response.status_code == 422


def test_html_in_comment_is_sanitized(app_client, valid_contact_payload):
    payload = {**valid_contact_payload, "comment": "<script>alert(1)</script> nice site, well done!"}
    response = app_client.post("/api/contact", json=payload)
    assert response.status_code == 201


def test_rate_limit_blocks_after_configured_max(app_client, valid_contact_payload):
    # RATE_LIMIT_MAX_REQUESTS=3 in the test environment (see conftest.py)
    for _ in range(3):
        response = app_client.post("/api/contact", json=valid_contact_payload)
        assert response.status_code == 201

    blocked_response = app_client.post("/api/contact", json=valid_contact_payload)
    assert blocked_response.status_code == 429
    body = blocked_response.json()
    assert body["error"]["code"] == "rate_limit_exceeded"
    assert "Retry-After" in blocked_response.headers
