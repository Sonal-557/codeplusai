from typing import Annotated
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import ProfileSnapshot
from app.core.config import settings
from app.schemas.schemas import (
    LeetCodeAnalyticsResponse,
    LeetCodeProfileResponse,
    ProfileHistoryResponse,
    ProfileProgressPoint,
    ProfileProgressResponse,
    ProfileSnapshotResponse,
    StudyPlanResponse,
)
from app.services.analyzer import analyze_profile
from app.services.leetcode import LeetCodeServiceError, fetch_leetcode_profile
from app.services.snapshots import save_profile_snapshot
from app.services.study_plans import StudyPlanServiceError, generate_study_plan

router = APIRouter()
UsernamePath = Annotated[
    str,
    Path(
        min_length=1,
        max_length=30,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Public LeetCode username.",
    ),
]
MAX_HISTORY_LIMIT = 100


def _database_unavailable(
    message: str = "Profile history is temporarily unavailable. Check database configuration and availability.",
) -> HTTPException:
    return HTTPException(
        status_code=503,
        detail=message,
    )


def _snapshot_query(db: Session, username: str):
    return db.query(ProfileSnapshot).filter(
        func.lower(ProfileSnapshot.username) == username.lower()
    )


async def _fetch_and_save_profile(
    username: str,
    db: Session,
) -> LeetCodeProfileResponse:
    try:
        profile = await fetch_leetcode_profile(username)
    except LeetCodeServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    try:
        save_profile_snapshot(db, profile)
    except SQLAlchemyError as exc:
        db.rollback()
        raise _database_unavailable(
            "LeetCode profile was fetched but could not be saved to history. "
            "Check database configuration and availability."
        ) from exc
    return profile


async def _fetch_profile_analytics(
    username: str,
    db: Session,
) -> LeetCodeAnalyticsResponse:
    profile = await _fetch_and_save_profile(username, db)
    cutoff = datetime.now(timezone.utc) - timedelta(
        days=settings.readiness_consistency_lookback_days
    )
    try:
        snapshots = (
            _snapshot_query(db, profile.username)
            .filter(ProfileSnapshot.analyzed_at >= cutoff)
            .order_by(ProfileSnapshot.analyzed_at.desc(), ProfileSnapshot.id.desc())
            .limit(settings.readiness_consistency_query_limit)
            .all()
        )
    except SQLAlchemyError as exc:
        raise _database_unavailable() from exc

    analytics = analyze_profile(profile, snapshots)
    recent_progress = [
        ProfileProgressPoint.model_validate(snapshot)
        for snapshot in reversed(snapshots[:7])
    ]
    return LeetCodeAnalyticsResponse(
        profile=profile,
        analytics=analytics,
        recent_progress=recent_progress,
    )


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/leetcode/profile/")
async def leetcode_profile_empty_username() -> None:
    raise HTTPException(status_code=422, detail="LeetCode username cannot be empty.")


@router.get(
    "/leetcode/profile/{username}",
    response_model=LeetCodeProfileResponse,
)
async def leetcode_profile(
    username: UsernamePath,
    db: Annotated[Session, Depends(get_db)],
) -> LeetCodeProfileResponse:
    return await _fetch_and_save_profile(username, db)


@router.get(
    "/leetcode/analytics/{username}",
    response_model=LeetCodeAnalyticsResponse,
)
async def leetcode_analytics(
    username: UsernamePath,
    db: Annotated[Session, Depends(get_db)],
) -> LeetCodeAnalyticsResponse:
    return await _fetch_profile_analytics(username, db)


@router.post(
    "/leetcode/study-plan/{username}",
    response_model=StudyPlanResponse,
)
async def leetcode_study_plan(
    username: UsernamePath,
    db: Annotated[Session, Depends(get_db)],
) -> StudyPlanResponse:
    if not settings.gemini_api_key.strip():
        raise HTTPException(
            status_code=503,
            detail="Study-plan generation is not configured. Set GEMINI_API_KEY in backend/.env.",
        )

    result = await _fetch_profile_analytics(username, db)
    try:
        return await generate_study_plan(
            result.profile,
            result.analytics,
            result.recent_progress,
        )
    except StudyPlanServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "/leetcode/history/{username}",
    response_model=ProfileHistoryResponse,
)
def leetcode_history(
    username: UsernamePath,
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=MAX_HISTORY_LIMIT)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ProfileHistoryResponse:
    try:
        query = _snapshot_query(db, username)
        total = query.count()
        snapshots = (
            query.order_by(ProfileSnapshot.analyzed_at.desc(), ProfileSnapshot.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return ProfileHistoryResponse(
            username=username,
            total=total,
            limit=limit,
            offset=offset,
            snapshots=snapshots,
        )
    except SQLAlchemyError as exc:
        raise _database_unavailable() from exc


@router.get(
    "/leetcode/history/{username}/progress",
    response_model=ProfileProgressResponse,
)
def leetcode_progress(
    username: UsernamePath,
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=MAX_HISTORY_LIMIT)] = MAX_HISTORY_LIMIT,
) -> ProfileProgressResponse:
    try:
        query = _snapshot_query(db, username)
        total = query.count()
        snapshots = (
            query.order_by(ProfileSnapshot.analyzed_at.desc(), ProfileSnapshot.id.desc())
            .limit(limit)
            .all()
        )
        snapshots.reverse()
        return ProfileProgressResponse(
            username=username,
            total_analyses=total,
            points=snapshots,
        )
    except SQLAlchemyError as exc:
        raise _database_unavailable() from exc


@router.get(
    "/leetcode/history/{username}/latest",
    response_model=ProfileSnapshotResponse,
)
def leetcode_latest(
    username: UsernamePath,
    db: Annotated[Session, Depends(get_db)],
) -> ProfileSnapshotResponse:
    try:
        snapshot = (
            _snapshot_query(db, username)
            .order_by(ProfileSnapshot.analyzed_at.desc(), ProfileSnapshot.id.desc())
            .first()
        )
    except SQLAlchemyError as exc:
        raise _database_unavailable() from exc
    if snapshot is None:
        raise HTTPException(status_code=404, detail="No saved profile history was found.")
    return snapshot
