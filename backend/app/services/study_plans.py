import asyncio
import json

import httpx
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.schemas import (
    DSAAnalyticsResponse,
    LeetCodeProfileResponse,
    ProfileProgressPoint,
    StudyPlanDraft,
    StudyPlanResponse,
)


class StudyPlanServiceError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _study_context(
    profile: LeetCodeProfileResponse,
    analytics: DSAAnalyticsResponse,
    recent_progress: list[ProfileProgressPoint],
) -> dict[str, object]:
    topics: dict[str, object] | None = None
    if analytics.topic_analysis_available:
        strongest = sorted(
            analytics.topics,
            key=lambda topic: (-topic.mastery_percent, topic.topic_name.lower()),
        )[:3]
        topics = {
            "weakest_returned": [
                {
                    "name": topic.topic_name,
                    "solved": topic.problems_solved,
                    "benchmark_target": topic.benchmark_target,
                    "mastery_percent": topic.mastery_percent,
                }
                for topic in analytics.weakest_topics
            ],
            "strongest_returned": [
                {
                    "name": topic.topic_name,
                    "solved": topic.problems_solved,
                    "mastery_percent": topic.mastery_percent,
                }
                for topic in strongest
            ],
            "coverage_percent": analytics.topic_coverage_percent,
        }

    return {
        "profile": {
            "total_solved": profile.total_solved,
            "difficulty_solved": profile.difficulty.model_dump(),
        },
        "difficulty_analysis": analytics.difficulty.model_dump(),
        "readiness": {
            "score": analytics.readiness.score,
            "classification": analytics.readiness.classification,
            "components": [
                {
                    "name": component.name,
                    "score": component.component_score,
                    "effective_weight": component.effective_weight,
                    "available": component.available,
                }
                for component in analytics.readiness.components
            ],
        },
        "topic_analysis_available": analytics.topic_analysis_available,
        "topics": topics,
        "recent_progress": [
            {
                "analyzed_at": point.analyzed_at.isoformat(),
                "total_solved": point.total_solved,
                "easy_solved": point.easy_solved,
                "medium_solved": point.medium_solved,
                "hard_solved": point.hard_solved,
            }
            for point in recent_progress
        ],
    }


def _build_prompt(context: dict[str, object]) -> str:
    return (
        "Create a realistic seven-day DSA revision plan for a student preparing for "
        "software placement assessments. Use only the supplied CodePulse profile data.\n"
        "Return only JSON matching the provided schema. Include exactly days 1 through 7 "
        "in order. Each day needs 1-4 concise objectives, 2-3 practical problem-solving "
        "targets, one suggested difficulty (Easy, Medium, Hard, or Mixed), and a realistic "
        "study duration between 20 and 180 minutes. Make tasks suggestions, never claim "
        "that the user has already solved a problem. Do not invent counts, topics, progress, "
        "or outcomes. Prioritize the weakest returned topics while revisiting strengths. "
        "If topic analysis is unavailable, base the plan on the available difficulty, "
        "readiness, and recent progress data; do not infer topic weaknesses. Do not promise "
        "interview or hiring outcomes. The explanation must be grounded in these inputs.\n\n"
        "CodePulse data:\n"
        f"{json.dumps(context, ensure_ascii=True, separators=(',', ':'))}"
    )


async def generate_study_plan(
    profile: LeetCodeProfileResponse,
    analytics: DSAAnalyticsResponse,
    recent_progress: list[ProfileProgressPoint],
) -> StudyPlanResponse:
    if not settings.gemini_api_key.strip():
        raise StudyPlanServiceError(
            503,
            "Study-plan generation is not configured. Set GEMINI_API_KEY in backend/.env.",
        )

    context = _study_context(profile, analytics, recent_progress)
    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(
            timeout=int(settings.gemini_timeout_seconds * 1000)
        ),
    )
    try:
        async with client.aio as ai_client:
            response = await ai_client.models.generate_content(
                model=settings.gemini_model,
                contents=_build_prompt(context),
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=StudyPlanDraft,
                    temperature=0.4,
                    max_output_tokens=7000,
                ),
            )
    except (TimeoutError, asyncio.TimeoutError, httpx.TimeoutException) as exc:
        raise StudyPlanServiceError(
            504,
            "Gemini took too long to generate a study plan. Please try again.",
        ) from exc
    except errors.APIError as exc:
        if exc.code == 429:
            raise StudyPlanServiceError(
                429,
                "Gemini is rate limiting requests. Please try again later.",
            ) from exc
        status_code = 503 if exc.code >= 500 else 502
        raise StudyPlanServiceError(
            status_code,
            "Gemini could not generate a study plan right now. Please try again later.",
        ) from exc
    except httpx.RequestError as exc:
        raise StudyPlanServiceError(
            502,
            "Could not reach Gemini to generate a study plan.",
        ) from exc

    try:
        if not response.text:
            raise ValueError("Gemini returned an empty response.")
        draft = StudyPlanDraft.model_validate_json(response.text)
    except (ValidationError, ValueError) as exc:
        raise StudyPlanServiceError(
            502,
            "Gemini returned an incomplete or invalid study plan. Please try again.",
        ) from exc

    if analytics.topic_analysis_available:
        data_basis_note = (
            "This plan uses the available LeetCode topic and difficulty statistics, "
            "readiness breakdown, and saved progress history when available."
        )
    else:
        data_basis_note = (
            "Topic analytics are unavailable; this plan uses the available profile and "
            "difficulty statistics and readiness breakdown, plus saved progress history "
            "when available."
        )
    return StudyPlanResponse(
        username=profile.username,
        topic_selection_explanation=draft.topic_selection_explanation,
        data_basis_note=data_basis_note,
        disclaimer=(
            "This is an AI-generated study suggestion based on returned public data, "
            "not a placement prediction or guarantee."
        ),
        days=draft.days,
    )
