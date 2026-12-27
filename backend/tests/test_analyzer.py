from datetime import datetime, timedelta, timezone

import asyncio
import httpx
import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.models import ProfileSnapshot
from app.schemas.schemas import (
    DifficultyStatistics,
    LeetCodeProfileMetadata,
    LeetCodeProfileResponse,
    LeetCodeTopicStatistic,
)
from app.main import app
from app.services.analyzer import _readiness, analyze_profile

ANALYTICS_CONFIG = Settings(_env_file=None)


def make_profile(
    *,
    total: int | None = 100,
    easy: int | None = 25,
    medium: int | None = 50,
    hard: int | None = 25,
    topics: list[LeetCodeTopicStatistic] | None = None,
    topic_stats_available: bool = False,
) -> LeetCodeProfileResponse:
    return LeetCodeProfileResponse(
        username="SampleUser",
        profile=LeetCodeProfileMetadata(username="SampleUser"),
        total_solved=total,
        difficulty=DifficultyStatistics(easy=easy, medium=medium, hard=hard),
        topic_statistics_available=topic_stats_available,
        topics=topics or [],
    )


def make_snapshot(
    snapshot_id: int,
    analyzed_at: datetime,
    total_solved: int | None,
) -> ProfileSnapshot:
    return ProfileSnapshot(
        id=snapshot_id,
        username="SampleUser",
        total_solved=total_solved,
        analyzed_at=analyzed_at,
    )


def get(path: str) -> httpx.Response:
    async def request() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await client.get(path)

    return asyncio.run(request())


def test_difficulty_analysis_calculates_distribution_and_target_progress() -> None:
    result = analyze_profile(make_profile(), [], now=datetime(2026, 12, 27, tzinfo=timezone.utc))

    assert result.difficulty.total_solved == 100
    assert result.difficulty.easy_percentage == 25
    assert result.difficulty.medium_percentage == 50
    assert result.difficulty.hard_percentage == 25
    assert result.difficulty.medium_to_easy_ratio == 2
    assert result.difficulty.easy_target_progress_percent == 33.33
    assert result.difficulty.distribution_assessment.startswith("Balanced")


def test_topic_analysis_uses_only_returned_topics_and_unique_coverage() -> None:
    profile = make_profile(
        total=20,
        topics=[
            LeetCodeTopicStatistic(
                topic_name="Array",
                topic_slug="array",
                category="basic",
                problems_solved=10,
            ),
            LeetCodeTopicStatistic(
                topic_name="Dynamic Programming",
                topic_slug="dynamic-programming",
                category="advanced",
                problems_solved=2,
            ),
        ],
        topic_stats_available=True,
    )

    result = analyze_profile(profile, [], now=datetime(2026, 12, 27, tzinfo=timezone.utc))

    assert len(result.topics) == 2
    assert {topic.topic_name for topic in result.topics} == {"Arrays", "Dynamic Programming"}
    array_topic = next(topic for topic in result.topics if topic.topic_name == "Arrays")
    assert array_topic.problems_solved == 10
    assert array_topic.share_of_total_solved_percent == 50
    assert array_topic.mastery_percent == 100
    assert array_topic.classification == "Strong"
    assert result.covered_benchmark_topics == 2
    assert result.topic_coverage_percent == pytest.approx(13.33, abs=0.01)
    assert "Queue" not in {topic.topic_name for topic in result.topics}
    assert len(result.weakest_topics) == 2
    assert result.weakest_topics[0].topic_name == "Dynamic Programming"
    assert "illustrative target" in result.weakest_topics[0].reason


def test_unavailable_topic_statistics_are_not_scored_as_zero() -> None:
    result = analyze_profile(
        make_profile(topic_stats_available=False),
        [],
        now=datetime(2026, 12, 27, tzinfo=timezone.utc),
    )

    assert result.topic_coverage_percent is None
    assert result.covered_benchmark_topics is None
    assert result.topics == []
    assert result.weakest_topics == []
    topic_component = next(
        component for component in result.readiness.components if component.name == "Topic coverage"
    )
    assert not topic_component.available
    assert topic_component.points_earned is None


def test_readiness_redistributes_weight_when_recent_history_is_unavailable() -> None:
    result = analyze_profile(
        make_profile(topic_stats_available=True),
        [make_snapshot(1, datetime(2026, 12, 27, tzinfo=timezone.utc), 100)],
        now=datetime(2026, 12, 27, tzinfo=timezone.utc),
    )

    components = {component.name: component for component in result.readiness.components}
    assert result.readiness.score is not None
    assert components["Recent consistency"].available is False
    assert components["Recent consistency"].effective_weight == 0
    assert components["Problem-solving progress"].effective_weight == pytest.approx(31.25)
    assert components["Difficulty balance"].effective_weight == pytest.approx(37.5)
    assert components["Topic coverage"].effective_weight == pytest.approx(31.25)
    assert "redistributed proportionally" in result.readiness.explanation


def test_benchmarks_and_weights_are_configurable() -> None:
    config = Settings(
        _env_file=None,
        benchmark_total_solved=50,
        readiness_weight_total_progress=100,
        readiness_weight_difficulty_balance=0,
        readiness_weight_topic_coverage=0,
        readiness_weight_recent_consistency=0,
    )

    result = analyze_profile(
        make_profile(total=25, easy=None, medium=None, hard=None),
        [],
        config=config,
        now=datetime(2026, 12, 27, tzinfo=timezone.utc),
    )

    assert result.benchmarks.total_solved == 50
    assert result.readiness.score == 50
    assert result.readiness.classification == "Service-Ready"


def test_recent_consistency_uses_distinct_recent_analysis_dates() -> None:
    now = datetime(2026, 12, 27, tzinfo=timezone.utc)
    snapshots = [
        make_snapshot(1, now - timedelta(days=5), 5),
        make_snapshot(2, now - timedelta(days=5) + timedelta(hours=1), 6),
        make_snapshot(3, now - timedelta(days=3), 7),
        make_snapshot(4, now - timedelta(days=2), 7),
        make_snapshot(5, now - timedelta(days=1), 8),
    ]

    result = analyze_profile(make_profile(), snapshots, now=now)
    consistency = next(
        component
        for component in result.readiness.components
        if component.name == "Recent consistency"
    )

    assert consistency.available
    assert consistency.component_score == pytest.approx(66.67, abs=0.01)
    assert "not a measure of daily activity" in consistency.reason


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (39, "Beginner"),
        (40, "Service-Ready"),
        (69, "Service-Ready"),
        (70, "Product/GCC Preparation"),
    ],
)
def test_readiness_classification_uses_configured_cutoffs(
    score: int,
    expected: str,
) -> None:
    component_scores = {
        key: (float(score), "available")
        for key in (
            "total_progress",
            "difficulty_balance",
            "topic_coverage",
            "recent_consistency",
        )
    }

    assessment = _readiness(component_scores, ANALYTICS_CONFIG)

    assert assessment.score == score
    assert assessment.classification == expected


def test_analytics_endpoint_saves_live_snapshot_and_returns_analysis(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_profile(username: str) -> LeetCodeProfileResponse:
        return make_profile(
            total=100,
            topics=[
                LeetCodeTopicStatistic(
                    topic_name="Array",
                    topic_slug="array",
                    category="basic",
                    problems_solved=10,
                )
            ],
            topic_stats_available=True,
        )

    monkeypatch.setattr("app.api.routes.fetch_leetcode_profile", fake_profile)

    response = get("/api/leetcode/analytics/SampleUser")

    assert response.status_code == 200
    body = response.json()
    assert body["profile"]["username"] == "SampleUser"
    assert body["analytics"]["username"] == "SampleUser"
    assert body["analytics"]["topic_coverage_percent"] == pytest.approx(6.67, abs=0.01)
    assert body["analytics"]["readiness"]["score"] is not None
    assert len(body["analytics"]["readiness"]["components"]) == 4
    assert db_session.query(ProfileSnapshot).count() == 1


def test_repeated_analytics_requests_append_distinct_snapshots(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_profile(username: str) -> LeetCodeProfileResponse:
        return make_profile()

    monkeypatch.setattr("app.api.routes.fetch_leetcode_profile", fake_profile)

    first = get("/api/leetcode/analytics/SampleUser")
    second = get("/api/leetcode/analytics/SampleUser")

    snapshots = db_session.query(ProfileSnapshot).order_by(ProfileSnapshot.id).all()
    assert first.status_code == second.status_code == 200
    assert len(snapshots) == 2
    assert snapshots[0].id != snapshots[1].id
