from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.database import Base


class ProfileSnapshot(Base):
    __tablename__ = "profile_snapshots"
    __table_args__ = (
        Index("ix_profile_snapshots_username_analyzed_at", "username", "analyzed_at"),
        CheckConstraint(
            "(total_solved IS NULL OR total_solved >= 0) AND "
            "(easy_solved IS NULL OR easy_solved >= 0) AND "
            "(medium_solved IS NULL OR medium_solved >= 0) AND "
            "(hard_solved IS NULL OR hard_solved >= 0) AND "
            "(total_submissions IS NULL OR total_submissions >= 0) AND "
            "(ranking IS NULL OR ranking >= 0) AND "
            "(reputation IS NULL OR reputation >= 0)",
            name="ck_profile_snapshots_nonnegative_stats",
        ),
        CheckConstraint(
            "acceptance_rate IS NULL OR "
            "(acceptance_rate >= 0 AND acceptance_rate <= 100)",
            name="ck_profile_snapshots_acceptance_rate",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(30), nullable=False)
    total_solved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    easy_solved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    medium_solved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hard_solved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ranking: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reputation: Mapped[float | None] = mapped_column(Float, nullable=True)
    acceptance_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_submissions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    analyzed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )


__all__ = ["Base", "ProfileSnapshot"]
