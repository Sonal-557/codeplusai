import asyncio
import json
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from google.genai import errors
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import ProfileSnapshot
from app.schemas.schemas import (
    DSAAnalyticsResponse,
    DifficultyStatistics,
    LeetCodeProfileMetadata,
    LeetCodeProfileResponse,
    LeetCodeTopicStatistic,
)
from app.main import app
from app.services.analyzer import analyze_profile
from app.services.study_plans import StudyPlanServiceError, generate_study_plan


def make_profile(*, topics_available: bool = True) -> LeetCodeProfileResponse:
    topics = (
        [
            LeetCodeTopicStatistic(
                topic_name="Dynamic Programming",
                topic_slug="dynamic-programming",
                category="advanced",
                problems_solved=3,
            ),
            LeetCodeTopicStatistic(
                topic_name="Array",
                topic_slug="array",
                category="basic",
                problems_solved=20,
            ),
        ]
        if topics_available
        else []
    )
    return LeetCodeProfileResponse(
        username="PlanUser",
        profile=LeetCodeProfileMetadata(username="PlanUser"),
        total_solved=40,
        difficulty=DifficultyStatistics(easy=20, medium=18, hard=2),
        topic_statistics_available=topics_available,
        topics=topics,
    )


def make_plan_json() -> str:
    return json.dumps(
        {
            "topic_selection_explanation": (
                "The plan emphasizes weaker returned topics while maintaining balanced practice."
            ),
            "days": [
                {
                    "day_number": day,
                    "focus_topic": "Dynamic Programming",
                    "objectives": ["Review core recurrence patterns."],
                    "tasks": ["Trace a recurrence by hand.", "Solve two practice problems."],
                    "suggested_difficulty": "Medium",
                    "estimated_study_minutes": 75,
                }
                for day in range(1, 8)
            ],
        }
    )


class FakeModels:
    def __init__(self, result: Any) -> None:
        self.result = result
        self.call: dict[str, Any] | None = None

    async def generate_content(self, **kwargs: Any) -> Any:
        self.call = kwargs
        if isinstance(self.result, Exception):
            raise self.result
        return SimpleNamespace(text=self.result)


class FakeAsyncClient:
    def __init__(self, result: Any) -> None:
        self.models = FakeModels(result)

    async def __aenter__(self) -> "FakeAsyncClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None


def set_fake_gemini(
    monkeypatch: pytest.MonkeyPatch,
    result: Any,
) -> FakeAsyncClient:
    fake_client = FakeAsyncClient(result)
    monkeypatch.setattr(settings, "gemini_api_key", "test-api-key")
    monkeypatch.setattr(
        "app.services.study_plans.genai.Client",
        lambda **kwargs: SimpleNamespace(aio=fake_client),
    )
    return fake_client


def request_study_plan(path: str) -> httpx.Response:
    async def request() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await client.post(path)

    return asyncio.run(request())


def test_study_plan_endpoint_generates_validated_plan_and_saves_profile(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_profile(username: str) -> LeetCodeProfileResponse:
        return make_profile()

    monkeypatch.setattr("app.api.routes.fetch_leetcode_profile", fake_profile)
    fake_client = set_fake_gemini(monkeypatch, make_plan_json())

    response = request_study_plan("/api/leetcode/study-plan/PlanUser")

    assert response.status_code == 200
    payload = response.json()
    assert payload["username"] == "PlanUser"
    assert len(payload["days"]) == 7
    assert payload["days"][0]["day_number"] == 1
    assert payload["days"][0]["suggested_difficulty"] == "Medium"
    assert "topic and difficulty statistics" in payload["data_basis_note"]
    assert "PlanUser" not in fake_client.models.call["contents"]
    assert fake_client.models.call["config"].response_mime_type == "application/json"
    assert db_session.query(ProfileSnapshot).count() == 1


def test_missing_api_key_returns_503_before_fetching_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "")

    async def unexpected_profile_fetch(username: str) -> LeetCodeProfileResponse:
        raise AssertionError("LeetCode should not be fetched without Gemini configuration.")

    monkeypatch.setattr("app.api.routes.fetch_leetcode_profile", unexpected_profile_fetch)
    response = request_study_plan("/api/leetcode/study-plan/PlanUser")

    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]


@pytest.mark.parametrize(
    ("response_text", "message"),
    [
        ("{not json", "invalid study plan"),
        (
            json.dumps(
                {
                    "topic_selection_explanation": "This explanation is long enough to validate.",
                    "days": [{"day_number": 1}],
                }
            ),
            "invalid study plan",
        ),
    ],
)
def test_malformed_or_invalid_plan_response_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
    response_text: str,
    message: str,
) -> None:
    set_fake_gemini(monkeypatch, response_text)
    profile = make_profile()

    with pytest.raises(StudyPlanServiceError) as error:
        asyncio.run(
            generate_study_plan(
                profile,
                analyze_profile(profile, []),
                [],
            )
        )

    assert error.value.status_code == 502
    assert message in error.value.message


def test_gemini_rate_limit_is_reported_without_provider_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_fake_gemini(monkeypatch, errors.APIError(429, {"message": "sensitive provider detail"}))
    profile = make_profile()

    with pytest.raises(StudyPlanServiceError) as error:
        asyncio.run(
            generate_study_plan(
                profile,
                analyze_profile(profile, []),
                [],
            )
        )

    assert error.value.status_code == 429
    assert "sensitive provider detail" not in error.value.message


def test_gemini_provider_failure_is_reported_without_provider_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_fake_gemini(monkeypatch, errors.APIError(503, {"message": "provider internals"}))
    profile = make_profile()

    with pytest.raises(StudyPlanServiceError) as error:
        asyncio.run(
            generate_study_plan(
                profile,
                analyze_profile(profile, []),
                [],
            )
        )

    assert error.value.status_code == 503
    assert "provider internals" not in error.value.message


def test_gemini_timeout_is_reported_as_gateway_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_fake_gemini(monkeypatch, TimeoutError("provider detail"))
    profile = make_profile()

    with pytest.raises(StudyPlanServiceError) as error:
        asyncio.run(
            generate_study_plan(
                profile,
                analyze_profile(profile, []),
                [],
            )
        )

    assert error.value.status_code == 504


def test_plan_explains_when_topic_analytics_are_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_client = set_fake_gemini(monkeypatch, make_plan_json())
    profile = make_profile(topics_available=False)
    analytics: DSAAnalyticsResponse = analyze_profile(profile, [])

    result = asyncio.run(generate_study_plan(profile, analytics, []))

    assert "Topic analytics are unavailable" in result.data_basis_note
    assert '"topics":null' in fake_client.models.call["contents"]

