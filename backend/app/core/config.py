from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    app_name: str = "CodePulse AI"
    frontend_origin: str = "http://localhost:5173"
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_database: str = "codepulse_ai"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = Field(default=45, ge=1, le=180)

    benchmark_total_solved: int = Field(default=300, ge=1)
    benchmark_easy_solved: int = Field(default=75, ge=1)
    benchmark_medium_solved: int = Field(default=175, ge=1)
    benchmark_hard_solved: int = Field(default=50, ge=1)
    benchmark_topic_problem_count: int = Field(default=10, ge=1)
    benchmark_topic_slugs: tuple[str, ...] = (
        "arrays",
        "strings",
        "hashing",
        "two-pointers",
        "sliding-window",
        "binary-search",
        "linked-lists",
        "stack",
        "queue",
        "trees",
        "heap",
        "graphs",
        "backtracking",
        "greedy",
        "dynamic-programming",
    )
    readiness_weight_total_progress: float = Field(default=25, ge=0)
    readiness_weight_difficulty_balance: float = Field(default=30, ge=0)
    readiness_weight_topic_coverage: float = Field(default=25, ge=0)
    readiness_weight_recent_consistency: float = Field(default=20, ge=0)
    readiness_beginner_max_score: int = Field(default=39, ge=0, le=100)
    readiness_service_ready_max_score: int = Field(default=69, ge=0, le=100)
    topic_moderate_mastery_threshold: float = Field(default=40, ge=0, le=100)
    topic_strong_mastery_threshold: float = Field(default=80, ge=0, le=100)
    difficulty_share_tolerance_percentage_points: float = Field(default=15, ge=0, le=100)
    readiness_consistency_lookback_days: int = Field(default=90, ge=1)
    readiness_consistency_max_dates: int = Field(default=5, ge=2)
    readiness_consistency_query_limit: int = Field(default=500, ge=2)

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_analytics_settings(self) -> "Settings":
        weights = (
            self.readiness_weight_total_progress,
            self.readiness_weight_difficulty_balance,
            self.readiness_weight_topic_coverage,
            self.readiness_weight_recent_consistency,
        )
        if sum(weights) <= 0:
            raise ValueError("At least one readiness component weight must be positive.")
        if self.readiness_beginner_max_score >= self.readiness_service_ready_max_score:
            raise ValueError("Beginner and Service-Ready score cutoffs must be increasing.")
        if self.topic_moderate_mastery_threshold >= self.topic_strong_mastery_threshold:
            raise ValueError("Topic mastery thresholds must be increasing.")
        if not self.benchmark_topic_slugs or len(set(self.benchmark_topic_slugs)) != len(
            self.benchmark_topic_slugs
        ):
            raise ValueError("Benchmark topic slugs must be non-empty and unique.")
        return self

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="mysql+pymysql",
            username=self.mysql_user,
            password=self.mysql_password,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
        )


settings = Settings()
