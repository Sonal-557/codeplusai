import asyncio
from datetime import datetime, timezone

import httpx
import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.models import ProfileSnapshot
from app.main import app
from app.schemas.schemas import (
    DifficultyStatistics,
    LeetCodeProfileMetadata,
    LeetCodeProfileResponse,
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


def add_snapshot(
    db: Session,
    *,
    username: str = "SampleUser",
    total_solved: int | None = 6,
    easy_solved: int | None = 2,
    medium_solved: int | None = 3,
    hard_solved: int | None = 1,
    analyzed_at: datetime = datetime(2025, 1, 1, tzinfo=timezone.utc),
) -> ProfileSnapshot:
    snapshot = ProfileSnapshot(
        username=username,
        total_solved=total_solved,
        easy_solved=easy_solved,
        medium_solved=medium_solved,
        hard_solved=hard_solved,
        analyzed_at=analyzed_at,
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def test_successful_analysis_saves_snapshot(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_profile(username: str) -> LeetCodeProfileResponse:
        return LeetCodeProfileResponse(
            username=username,
            profile=LeetCodeProfileMetadata(username=username, ranking=1234),
            total_solved=6,
            difficulty=DifficultyStatistics(easy=2, medium=3, hard=1),
            total_submissions=15,
            acceptance_rate=60,
        )

    monkeypatch.setattr("app.api.routes.fetch_leetcode_profile", fake_profile)

    response = get("/api/leetcode/profile/SampleUser")

    snapshot = db_session.query(ProfileSnapshot).one()
    assert response.status_code == 200
    assert snapshot.username == "SampleUser"
    assert snapshot.total_solved == 6
    assert snapshot.easy_solved == 2
    assert snapshot.ranking == 1234
    assert snapshot.acceptance_rate == 60
    assert snapshot.analyzed_at is not None


def test_missing_profile_statistics_remain_null(db_session: Session) -> None:
    add_snapshot(
        db_session,
        total_solved=None,
        easy_solved=None,
        medium_solved=None,
        hard_solved=None,
    )

    response = get("/api/leetcode/history/SampleUser/latest")

    assert response.status_code == 200
    assert response.json()["total_solved"] is None
    assert response.json()["easy_solved"] is None


def test_history_returns_newest_first_with_pagination(db_session: Session) -> None:
    add_snapshot(db_session, total_solved=4, analyzed_at=datetime(2025, 1, 1))
    add_snapshot(db_session, total_solved=8, analyzed_at=datetime(2025, 1, 2))

    response = get("/api/leetcode/history/SampleUser?limit=1")

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["snapshots"][0]["total_solved"] == 8


def test_latest_snapshot_endpoint_returns_most_recent(db_session: Session) -> None:
    add_snapshot(db_session, total_solved=4, analyzed_at=datetime(2025, 1, 1))
    add_snapshot(db_session, total_solved=8, analyzed_at=datetime(2025, 1, 2))

    response = get("/api/leetcode/history/SampleUser/latest")

    assert response.status_code == 200
    assert response.json()["total_solved"] == 8


def test_empty_history_and_progress(db_session: Session) -> None:
    history = get("/api/leetcode/history/SampleUser")
    progress = get("/api/leetcode/history/SampleUser/progress")
    latest = get("/api/leetcode/history/SampleUser/latest")

    assert history.status_code == 200
    assert history.json()["total"] == 0
    assert history.json()["snapshots"] == []
    assert progress.status_code == 200
    assert progress.json()["total_analyses"] == 0
    assert progress.json()["points"] == []
    assert latest.status_code == 404


def test_progress_returns_chronological_difficulty_points(db_session: Session) -> None:
    add_snapshot(
        db_session,
        total_solved=8,
        easy_solved=3,
        medium_solved=4,
        hard_solved=1,
        analyzed_at=datetime(2025, 1, 2),
    )
    add_snapshot(
        db_session,
        total_solved=6,
        easy_solved=2,
        medium_solved=3,
        hard_solved=1,
        analyzed_at=datetime(2025, 1, 1),
    )

    response = get("/api/leetcode/history/SampleUser/progress")

    assert response.status_code == 200
    body = response.json()
    assert body["total_analyses"] == 2
    assert [point["total_solved"] for point in body["points"]] == [6, 8]
    assert body["points"][0]["easy_solved"] == 2
    assert "analyzed_at" in body["points"][0]


def test_database_error_is_reported_without_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_profile(username: str) -> LeetCodeProfileResponse:
        return LeetCodeProfileResponse(
            username=username,
            profile=LeetCodeProfileMetadata(username=username),
            total_solved=1,
            difficulty=DifficultyStatistics(easy=1, medium=0, hard=0),
        )

    def fail_save(*args: object, **kwargs: object) -> ProfileSnapshot:
        raise SQLAlchemyError("database unavailable")

    monkeypatch.setattr("app.api.routes.fetch_leetcode_profile", fake_profile)
    monkeypatch.setattr("app.api.routes.save_profile_snapshot", fail_save)

    response = get("/api/leetcode/profile/SampleUser")

    assert response.status_code == 503
    assert "could not be saved" in response.json()["detail"]
