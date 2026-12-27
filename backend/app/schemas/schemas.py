from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic import model_validator


class HealthResponse(BaseModel):
    status: str


class DifficultyStatistics(BaseModel):
    easy: int | None = Field(default=None, ge=0)
    medium: int | None = Field(default=None, ge=0)
    hard: int | None = Field(default=None, ge=0)


class LeetCodeProfileMetadata(BaseModel):
    username: str
    ranking: int | None = Field(default=None, ge=0)
    reputation: float | None = Field(default=None, ge=0)

    model_config = ConfigDict(extra="forbid")


class LeetCodeTopicStatistic(BaseModel):
    topic_name: str
    topic_slug: str
    category: str
    problems_solved: int = Field(ge=0)


class LeetCodeProfileResponse(BaseModel):
    username: str
    profile: LeetCodeProfileMetadata
    total_solved: int | None = Field(default=None, ge=0)
    difficulty: DifficultyStatistics
    total_submissions: int | None = Field(default=None, ge=0)
    acceptance_rate: float | None = Field(default=None, ge=0, le=100)
    topic_statistics_available: bool = False
    topics: list[LeetCodeTopicStatistic] = Field(default_factory=list)

    model_config = ConfigDict(extra="forbid")


class ProfileSnapshotResponse(BaseModel):
    id: int
    username: str
    total_solved: int | None
    easy_solved: int | None
    medium_solved: int | None
    hard_solved: int | None
    ranking: int | None
    reputation: float | None
    acceptance_rate: float | None
    total_submissions: int | None
    analyzed_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProfileHistoryResponse(BaseModel):
    username: str
    total: int
    limit: int
    offset: int
    snapshots: list[ProfileSnapshotResponse]


class ProfileProgressPoint(BaseModel):
    analyzed_at: datetime
    total_solved: int | None
    easy_solved: int | None
    medium_solved: int | None
    hard_solved: int | None

    model_config = ConfigDict(from_attributes=True)


class ProfileProgressResponse(BaseModel):
    username: str
    total_analyses: int
    points: list[ProfileProgressPoint]


class DifficultyAnalysis(BaseModel):
    total_solved: int | None
    easy_percentage: float | None
    medium_percentage: float | None
    hard_percentage: float | None
    medium_to_easy_ratio: float | None
    distribution_assessment: str | None
    easy_target_progress_percent: float | None
    medium_target_progress_percent: float | None
    hard_target_progress_percent: float | None


class TopicAnalysis(BaseModel):
    topic_name: str
    topic_slug: str
    category: str
    problems_solved: int
    share_of_total_solved_percent: float | None
    benchmark_target: int
    mastery_percent: float
    classification: str


class WeaknessAnalysis(BaseModel):
    topic_name: str
    topic_slug: str
    problems_solved: int
    benchmark_target: int
    mastery_percent: float
    reason: str


class ReadinessComponent(BaseModel):
    name: str
    base_weight: float
    effective_weight: float
    component_score: float | None
    points_earned: float | None
    available: bool
    reason: str | None


class ReadinessAssessment(BaseModel):
    score: float | None
    classification: str | None
    components: list[ReadinessComponent]
    explanation: str


class AnalyticsBenchmarks(BaseModel):
    total_solved: int
    easy_solved: int
    medium_solved: int
    hard_solved: int
    topic_coverage_count: int
    topic_problem_count: int


class DSAAnalyticsResponse(BaseModel):
    username: str
    benchmarks: AnalyticsBenchmarks
    topic_analysis_available: bool
    topic_analysis_message: str
    topic_coverage_percent: float | None
    covered_benchmark_topics: int | None
    benchmark_topic_count: int
    difficulty: DifficultyAnalysis
    topics: list[TopicAnalysis]
    weakest_topics: list[WeaknessAnalysis]
    assessment_notes: list[str]
    readiness: ReadinessAssessment


class LeetCodeAnalyticsResponse(BaseModel):
    profile: LeetCodeProfileResponse
    analytics: DSAAnalyticsResponse
    recent_progress: list[ProfileProgressPoint] = Field(default_factory=list)


class StudyPlanDay(BaseModel):
    day_number: int = Field(ge=1, le=7)
    focus_topic: str = Field(min_length=1, max_length=100)
    objectives: list[str] = Field(min_length=1, max_length=4)
    tasks: list[str] = Field(min_length=2, max_length=3)
    suggested_difficulty: Literal["Easy", "Medium", "Hard", "Mixed"]
    estimated_study_minutes: int = Field(ge=20, le=180)

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class StudyPlanDraft(BaseModel):
    topic_selection_explanation: str = Field(min_length=20, max_length=700)
    days: list[StudyPlanDay] = Field(min_length=7, max_length=7)

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="after")
    def validate_seven_day_sequence(self) -> "StudyPlanDraft":
        if [day.day_number for day in self.days] != list(range(1, 8)):
            raise ValueError("Study plan must contain days numbered 1 through 7 in order.")
        return self


class StudyPlanResponse(BaseModel):
    username: str
    topic_selection_explanation: str
    data_basis_note: str
    disclaimer: str
    days: list[StudyPlanDay] = Field(min_length=7, max_length=7)
