from sqlalchemy.orm import Session

from app.database.models import ProfileSnapshot
from app.schemas.schemas import LeetCodeProfileResponse


def save_profile_snapshot(
    db: Session,
    profile: LeetCodeProfileResponse,
) -> ProfileSnapshot:
    snapshot = ProfileSnapshot(
        username=profile.username,
        total_solved=profile.total_solved,
        easy_solved=profile.difficulty.easy,
        medium_solved=profile.difficulty.medium,
        hard_solved=profile.difficulty.hard,
        ranking=profile.profile.ranking,
        reputation=profile.profile.reputation,
        acceptance_rate=profile.acceptance_rate,
        total_submissions=profile.total_submissions,
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot
