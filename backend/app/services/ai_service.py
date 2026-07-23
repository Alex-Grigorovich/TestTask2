"""
AI integration: analyses an incoming comment to produce a sentiment label
and a request category using the OpenAI API.

Design goals (per the task's "graceful fallback" requirement):
  * If no API key is configured, the OpenAI SDK is never even called.
  * Any failure (network error, timeout, rate limit, malformed response)
    is caught here and never propagates - the caller always gets a valid
    `AIAnalysisResult`, just with `used_fallback=True`.
  * A single OpenAI call produces both the sentiment AND the category, to
    keep latency/cost down instead of issuing two separate requests.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

from openai import APIConnectionError, APIError, APITimeoutError, OpenAI, RateLimitError

from app.core.config import Settings
from app.schemas.contact import RequestCategory, Sentiment

logger = logging.getLogger("app.ai")

_SYSTEM_PROMPT = (
    "You are a backend classification service for a developer's portfolio "
    "contact form. Given a visitor's comment, analyse it and respond with "
    "ONLY a compact JSON object (no markdown, no commentary) matching this "
    "schema exactly:\n"
    '{"sentiment": "positive"|"neutral"|"negative", '
    '"category": "question"|"complaint"|"proposal"|"praise"|"other", '
    '"confidence": <number 0..1>, '
    '"summary": "<one short sentence (max 20 words) summarising the message, in the same language as the message>"}\n'
    "Definitions: 'question' = asking about services/pricing/availability, "
    "'complaint' = expressing a problem or dissatisfaction, "
    "'proposal' = job offer / collaboration / project proposal, "
    "'praise' = pure compliment with no ask, 'other' = anything else."
)


@dataclass(frozen=True)
class AIAnalysisResult:
    sentiment: Sentiment
    category: RequestCategory
    confidence: float
    used_fallback: bool
    summary: str | None = None

    def to_dict(self) -> dict:
        return {
            "sentiment": self.sentiment.value,
            "category": self.category.value,
            "confidence": self.confidence,
            "used_fallback": self.used_fallback,
            "summary": self.summary,
        }


_POSITIVE_WORDS = {
    "great", "awesome", "excellent", "amazing", "love", "good", "impressive", "nice",
    "thanks", "thank", "cool", "perfect", "wonderful", "fantastic", "happy",
    "отлично", "прекрасно", "супер", "класс", "спасибо", "нравится", "круто", "хорошо",
    "восторге", "здорово",
}
_NEGATIVE_WORDS = {
    "bad", "terrible", "awful", "broken", "hate", "worst", "problem", "issue",
    "disappointed", "angry", "not working", "scam", "bug", "error", "poor",
    "плохо", "ужасно", "проблема", "ошибка", "недоволен", "разочарован", "не работает",
    "обман", "жалоба",
}
_COMPLAINT_WORDS = {
    "problem", "issue", "broken", "not working", "bug", "error", "complaint", "refund",
    "проблема", "ошибка", "не работает", "жалоба", "возврат", "недоволен",
}
_PROPOSAL_WORDS = {
    "project", "collaborate", "collaboration", "hire", "job", "offer", "partnership",
    "freelance", "contract", "proposal", "budget", "vacancy",
    "проект", "сотрудничество", "вакансия", "предложение", "заказ", "бюджет", "фриланс",
}
_QUESTION_WORDS = {
    "price", "cost", "how much", "available", "availability", "when", "how", "?",
    "цена", "стоимость", "сколько", "когда", "как", "доступны",
}
_PRAISE_WORDS = {"great job", "well done", "congratulations", "поздравляю", "молодец"}


class AIService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: OpenAI | None = None
        if settings.ai_enabled:
            self._client = OpenAI(
                api_key=settings.openai_api_key,
                timeout=settings.openai_timeout_seconds,
                max_retries=settings.openai_max_retries,
            )

    def analyze(self, comment: str) -> AIAnalysisResult:
        if self._client is not None:
            try:
                return self._analyze_with_openai(comment)
            except (APIConnectionError, APITimeoutError, RateLimitError, APIError) as exc:
                logger.warning("OpenAI call failed (%s), falling back to heuristic analysis.", exc.__class__.__name__)
            except Exception:
                logger.exception("Unexpected error calling OpenAI, falling back to heuristic analysis.")
        else:
            logger.info("OPENAI_API_KEY not configured, using heuristic analysis.")

        return self._analyze_with_heuristic(comment)

    def _analyze_with_openai(self, comment: str) -> AIAnalysisResult:
        assert self._client is not None
        response = self._client.chat.completions.create(
            model=self._settings.openai_model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": comment[:2000]},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=200,
        )
        raw_content = response.choices[0].message.content or "{}"
        payload = json.loads(raw_content)

        sentiment = Sentiment(str(payload.get("sentiment", "neutral")).lower())
        category = RequestCategory(str(payload.get("category", "other")).lower())
        confidence = float(payload.get("confidence", 0.5))
        confidence = max(0.0, min(1.0, confidence))
        summary = payload.get("summary")

        logger.info(
            "AI analysis succeeded: sentiment=%s category=%s confidence=%.2f",
            sentiment.value,
            category.value,
            confidence,
        )
        return AIAnalysisResult(
            sentiment=sentiment,
            category=category,
            confidence=confidence,
            used_fallback=False,
            summary=summary,
        )

    @staticmethod
    def _analyze_with_heuristic(comment: str) -> AIAnalysisResult:
        text = comment.lower()
        words = set(re.findall(r"[\w']+", text, flags=re.UNICODE))

        positive_hits = len(words & _POSITIVE_WORDS)
        negative_hits = len(words & _NEGATIVE_WORDS)

        if negative_hits > positive_hits:
            sentiment = Sentiment.NEGATIVE
        elif positive_hits > negative_hits:
            sentiment = Sentiment.POSITIVE
        else:
            sentiment = Sentiment.NEUTRAL

        category = RequestCategory.OTHER
        if any(phrase in text for phrase in _COMPLAINT_WORDS):
            category = RequestCategory.COMPLAINT
        elif any(phrase in text for phrase in _PROPOSAL_WORDS):
            category = RequestCategory.PROPOSAL
        elif any(phrase in text for phrase in _PRAISE_WORDS):
            category = RequestCategory.PRAISE
        elif any(phrase in text for phrase in _QUESTION_WORDS) or "?" in comment:
            category = RequestCategory.QUESTION

        logger.info(
            "Heuristic fallback analysis: sentiment=%s category=%s",
            sentiment.value,
            category.value,
        )
        return AIAnalysisResult(
            sentiment=sentiment,
            category=category,
            confidence=0.5,
            used_fallback=True,
            summary=None,
        )
