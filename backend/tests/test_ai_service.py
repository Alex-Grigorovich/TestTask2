from __future__ import annotations

from app.core.config import Settings
from app.schemas.contact import RequestCategory, Sentiment
from app.services.ai_service import AIService


def _service_without_api_key() -> AIService:
    settings = Settings(openai_api_key=None, _env_file=None)
    return AIService(settings)


def test_no_api_key_uses_fallback_immediately():
    service = _service_without_api_key()
    result = service.analyze("This is a neutral message with no strong opinion.")
    assert result.used_fallback is True


def test_heuristic_detects_positive_sentiment():
    service = _service_without_api_key()
    result = service.analyze("This is awesome, I love your work, great job!")
    assert result.sentiment == Sentiment.POSITIVE


def test_heuristic_detects_negative_sentiment():
    service = _service_without_api_key()
    result = service.analyze("This is terrible, the site is broken and I hate it.")
    assert result.sentiment == Sentiment.NEGATIVE


def test_heuristic_detects_complaint_category():
    service = _service_without_api_key()
    result = service.analyze("I have a problem, your service is not working and I need a refund.")
    assert result.category == RequestCategory.COMPLAINT


def test_heuristic_detects_proposal_category():
    service = _service_without_api_key()
    result = service.analyze("We have a project and would like to hire you for a freelance contract.")
    assert result.category == RequestCategory.PROPOSAL


def test_heuristic_detects_question_category():
    service = _service_without_api_key()
    result = service.analyze("How much does it cost and when are you available?")
    assert result.category == RequestCategory.QUESTION
