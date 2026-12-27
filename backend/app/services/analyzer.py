from collections.abc import Sequence
from datetime import date, datetime, timedelta, timezone

from app.core.config import Settings, settings
from app.database.models import ProfileSnapshot
from app.schemas.schemas import (
    AnalyticsBenchmarks,
    DSAAnalyticsResponse,
    DifficultyAnalysis,
    LeetCodeProfileResponse,
    ReadinessAssessment,
    ReadinessComponent,
    TopicAnalysis,
    WeaknessAnalysis,
)

TOPIC_CANONICAL_NAMES: dict[str, tuple[str, str]] = {
    "array": ("arrays", "Arrays"),
    "arrays": ("arrays", "Arrays"),
    "string": ("strings", "Strings"),
    "strings": ("strings", "Strings"),
    "hash-table": ("hashing", "Hashing"),
    "hashing": ("hashing", "Hashing"),
    "two-pointers": ("two-pointers", "Two Pointers"),
    "sliding-window": ("sliding-window", "Sliding Window"),
    "binary-search": ("binary-search", "Binary Search"),
    "linked-list": ("linked-lists", "Linked Lists"),
    "stack": ("stack", "Stack"),
    "queue": ("queue", "Queue"),
    "tree": ("trees", "Trees"),
    "binary-tree": ("binary-trees", "Binary Trees"),
    "binary-search-tree": ("bst", "BST"),
    "heap": ("heap", "Heap"),
    "priority-queue": ("heap", "Heap"),
    "graph": ("graphs", "Graphs"),
    "graph-theory": ("graphs", "Graphs"),
    "backtracking": ("backtracking", "Backtracking"),
    "greedy": ("greedy", "Greedy"),
    "dynamic-programming": ("dynamic-programming", "Dynamic Programming"),
    "sorting": ("sorting", "Sorting"),
    "merge-intervals": ("intervals", "Intervals"),
    "intervals": ("intervals", "Intervals"),
}

DIFFICULTIES = (
    ("Easy", "easy", "benchmark_easy_solved"),
    ("Medium", "medium", "benchmark_medium_solved"),
    ("Hard", "hard", "benchmark_hard_solved"),
)


def _progress_percent(value: int | None, target: int) -> float | None:
    if value is None:
        return None
    return round(min(value / target, 1.0) * 100, 2)


def _topic_identity(slug: str, name: str) -> tuple[str, str]:
    known = TOPIC_CANONICAL_NAMES.get(slug.lower())
    if known:
        return known
    return slug.lower(), name


def _difficulty_analysis(
    profile: LeetCodeProfileResponse,
    config: Settings,
) -> tuple[DifficultyAnalysis, float | None, str | None]:
    counts = {
        "easy": profile.difficulty.easy,
        "medium": profile.difficulty.medium,
        "hard": profile.difficulty.hard,
    }
    percentages: dict[str, float | None] = {
        key: (
            round(value / profile.total_solved * 100, 2)
            if value is not None and profile.total_solved is not None and profile.total_solved > 0
            else None
        )
        for key, value in counts.items()
    }
    ratio = None
    if (
        profile.difficulty.medium is not None
        and profile.difficulty.easy is not None
        and profile.difficulty.easy > 0
    ):
        ratio = round(profile.difficulty.medium / profile.difficulty.easy, 2)

    expected_target_total = (
        config.benchmark_easy_solved
        + config.benchmark_medium_solved
        + config.benchmark_hard_solved
    )
    targets = {
        "easy": config.benchmark_easy_solved,
        "medium": config.benchmark_medium_solved,
        "hard": config.benchmark_hard_solved,
    }
    target_progress = {
        key: _progress_percent(counts[key], targets[key])
        for _, key, _ in DIFFICULTIES
    }
    available_progress = [value for value in target_progress.values() if value is not None]
    component_score = (
        round(sum(available_progress) / len(available_progress), 2)
        if available_progress
        else None
    )

    assessment = None
    if (
        profile.total_solved is not None
        and profile.total_solved > 0
        and all(percentages[key] is not None for key in ("easy", "medium", "hard"))
    ):
        expected = {
            "easy": config.benchmark_easy_solved / expected_target_total * 100,
            "medium": config.benchmark_medium_solved / expected_target_total * 100,
            "hard": config.benchmark_hard_solved / expected_target_total * 100,
        }
        deviations = {
            key: percentages[key] - expected[key]  # type: ignore[operator]
            for key in expected
        }
        outside_target = [
            ("Easy", deviations["easy"]),
            ("Medium", deviations["medium"]),
            ("Hard", deviations["hard"]),
        ]
        outside_target = [
            (name, deviation)
            for name, deviation in outside_target
            if abs(deviation) > config.difficulty_share_tolerance_percentage_points
        ]
        if not outside_target:
            assessment = "Balanced against the configured difficulty mix."
        else:
            parts = [
                f"{name} {'over' if deviation > 0 else 'under'}represented"
                for name, deviation in outside_target
            ]
            assessment = "Imbalanced: " + ", ".join(parts) + "."

    return (
        DifficultyAnalysis(
            total_solved=profile.total_solved,
            easy_percentage=percentages["easy"],
            medium_percentage=percentages["medium"],
            hard_percentage=percentages["hard"],
            medium_to_easy_ratio=ratio,
            distribution_assessment=assessment,
            easy_target_progress_percent=target_progress["easy"],
            medium_target_progress_percent=target_progress["medium"],
            hard_target_progress_percent=target_progress["hard"],
        ),
        component_score,
        (
            "Difficulty-balance score averages progress against the configured Easy, Medium, "
            "and Hard targets."
            if component_score is not None
            else "Difficulty-balance score is unavailable because no difficulty counts were returned."
        ),
    )


def _topic_analysis(
    profile: LeetCodeProfileResponse,
    config: Settings,
) -> tuple[list[TopicAnalysis], list[WeaknessAnalysis], float | None, int | None]:
    if not profile.topic_statistics_available:
        return [], [], None, None

    topics: list[TopicAnalysis] = []
    covered: set[str] = set()
    for statistic in profile.topics:
        key, display_name = _topic_identity(statistic.topic_slug, statistic.topic_name)
        mastery = _progress_percent(statistic.problems_solved, config.benchmark_topic_problem_count)
        if statistic.problems_solved > 0:
            covered.add(key)
        if mastery is None:
            continue
        if mastery >= config.topic_strong_mastery_threshold:
            classification = "Strong"
        elif mastery >= config.topic_moderate_mastery_threshold:
            classification = "Moderate"
        else:
            classification = "Needs Improvement"
        share = None
        if profile.total_solved is not None and profile.total_solved > 0:
            share = round(statistic.problems_solved / profile.total_solved * 100, 2)
        topics.append(
            TopicAnalysis(
                topic_name=display_name,
                topic_slug=statistic.topic_slug,
                category=statistic.category,
                problems_solved=statistic.problems_solved,
                share_of_total_solved_percent=share,
                benchmark_target=config.benchmark_topic_problem_count,
                mastery_percent=mastery,
                classification=classification,
            )
        )

    benchmark_set = set(config.benchmark_topic_slugs)
    covered_count = len(covered & benchmark_set)
    coverage_percent = round(covered_count / len(benchmark_set) * 100, 2)

    weakest = sorted(
        topics,
        key=lambda topic: (topic.mastery_percent, topic.problems_solved, topic.topic_name.lower()),
    )[:3]
    weaknesses = []
    for topic in weakest:
        reasons = [
            f"{topic.problems_solved} solved against the illustrative target of "
            f"{topic.benchmark_target} ({topic.mastery_percent:.0f}% mastery)."
        ]
        if covered_count < len(benchmark_set):
            reasons.append(
                f"Returned data demonstrates coverage in {covered_count} of "
                f"{len(benchmark_set)} benchmark topics."
            )
        weaknesses.append(
            WeaknessAnalysis(
                topic_name=topic.topic_name,
                topic_slug=topic.topic_slug,
                problems_solved=topic.problems_solved,
                benchmark_target=topic.benchmark_target,
                mastery_percent=topic.mastery_percent,
                reason=" ".join(reasons),
            )
        )
    return topics, weaknesses, coverage_percent, covered_count


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _recent_consistency(
    snapshots: Sequence[ProfileSnapshot],
    config: Settings,
    now: datetime,
) -> tuple[float | None, str]:
    cutoff = now - timedelta(days=config.readiness_consistency_lookback_days)
    latest_by_date: dict[date, ProfileSnapshot] = {}
    for snapshot in snapshots:
        analyzed_at = _as_utc(snapshot.analyzed_at)
        if analyzed_at < cutoff or snapshot.total_solved is None:
            continue
        day = analyzed_at.date()
        existing = latest_by_date.get(day)
        if existing is None or (
            _as_utc(existing.analyzed_at),
            existing.id or 0,
        ) < (analyzed_at, snapshot.id or 0):
            latest_by_date[day] = snapshot

    dates = sorted(latest_by_date)
    selected = dates[-config.readiness_consistency_max_dates :]
    values = [latest_by_date[day].total_solved for day in selected]
    if len(values) < 2:
        return (
            None,
            f"At least two distinct analysis dates with solved totals in the last "
            f"{config.readiness_consistency_lookback_days} days are needed.",
        )

    intervals = len(values) - 1
    positive_intervals = sum(
        1
        for previous, current in zip(values, values[1:])
        if previous is not None and current is not None and current > previous
    )
    score = round(positive_intervals / intervals * 100, 2)
    return (
        score,
        f"Based on {intervals} recent snapshot-to-snapshot intervals with increasing solved totals; "
        "this is not a measure of daily activity.",
    )


def _readiness(
    component_scores: dict[str, tuple[float | None, str]],
    config: Settings,
) -> ReadinessAssessment:
    component_settings = (
        ("Problem-solving progress", "total_progress", config.readiness_weight_total_progress),
        ("Difficulty balance", "difficulty_balance", config.readiness_weight_difficulty_balance),
        ("Topic coverage", "topic_coverage", config.readiness_weight_topic_coverage),
        ("Recent consistency", "recent_consistency", config.readiness_weight_recent_consistency),
    )
    available_weight = sum(
        weight
        for _, key, weight in component_settings
        if component_scores[key][0] is not None
    )
    components = []
    total_score = 0.0
    for name, key, base_weight in component_settings:
        component_score, reason = component_scores[key]
        available = component_score is not None
        effective_weight = (
            round(base_weight * 100 / available_weight, 2)
            if available and available_weight > 0
            else 0.0
        )
        points = (
            round(component_score * effective_weight / 100, 2)
            if component_score is not None
            else None
        )
        if points is not None:
            total_score += points
        components.append(
            ReadinessComponent(
                name=name,
                base_weight=base_weight,
                effective_weight=effective_weight,
                component_score=component_score,
                points_earned=points,
                available=available,
                reason=reason,
            )
        )

    score = round(min(total_score, 100), 2) if available_weight > 0 else None
    if score is None:
        classification = None
        explanation = "Insufficient public profile data to calculate a readiness score."
    elif score <= config.readiness_beginner_max_score:
        classification = "Beginner"
        explanation = "CodePulse AI preparation category; not an official hiring standard."
    elif score <= config.readiness_service_ready_max_score:
        classification = "Service-Ready"
        explanation = "CodePulse AI preparation category; not an official hiring standard."
    else:
        classification = "Product/GCC Preparation"
        explanation = "CodePulse AI preparation category; not an official hiring standard."
    if available_weight < sum(weight for _, _, weight in component_settings):
        explanation += " Unavailable component weight was redistributed proportionally."
    return ReadinessAssessment(
        score=score,
        classification=classification,
        components=components,
        explanation=explanation,
    )


def analyze_profile(
    profile: LeetCodeProfileResponse,
    snapshots: Sequence[ProfileSnapshot],
    *,
    config: Settings = settings,
    now: datetime | None = None,
) -> DSAAnalyticsResponse:
    current_time = _as_utc(now or datetime.now(timezone.utc))
    difficulty, difficulty_score, difficulty_reason = _difficulty_analysis(profile, config)
    topics, weakest_topics, coverage_percent, covered_topic_count = _topic_analysis(
        profile,
        config,
    )
    total_progress = _progress_percent(profile.total_solved, config.benchmark_total_solved)
    consistency_score, consistency_reason = _recent_consistency(
        snapshots,
        config,
        current_time,
    )

    topic_score = coverage_percent if profile.topic_statistics_available else None
    topic_reason = (
        f"Coverage is based on {covered_topic_count} of "
        f"{len(config.benchmark_topic_slugs)} configured topics with returned solved-count evidence."
        if topic_score is not None
        else "LeetCode did not return public topic statistics for this profile."
    )
    component_scores = {
        "total_progress": (
            total_progress,
            (
                f"Total solved is compared with the illustrative target of "
                f"{config.benchmark_total_solved}."
                if total_progress is not None
                else "Total solved count was not returned."
            ),
        ),
        "difficulty_balance": (difficulty_score, difficulty_reason),
        "topic_coverage": (topic_score, topic_reason),
        "recent_consistency": (consistency_score, consistency_reason),
    }
    readiness = _readiness(component_scores, config)

    if profile.topic_statistics_available:
        topic_message = (
            "Topic statistics are available. Only topics returned by LeetCode are analyzed; "
            "unreturned topics are not assigned zero solved problems."
        )
    else:
        topic_message = "Topic analysis is unavailable because LeetCode returned no public topic statistics."
    notes = [
        "Readiness is a deterministic CodePulse AI preparation heuristic, not a scientifically "
        "validated placement prediction or an official company standard.",
        "Benchmarks are illustrative preparation targets, not verified hiring requirements.",
        "Solved-topic coverage does not measure submission accuracy; acceptance rate is not used "
        "as a proxy for topic mastery.",
    ]
    if difficulty.distribution_assessment and difficulty.distribution_assessment.startswith(
        "Imbalanced:"
    ):
        notes.append(
            f"Imbalanced preparation detected by the configured difficulty-distribution rule: "
            f"{difficulty.distribution_assessment}"
        )
    if topics:
        notes.append(
            "LeetCode topic tags overlap: topic shares use total solved as their denominator "
            "and should not be summed into a unique-problem total."
        )
    if consistency_score is not None:
        notes.append(
            "Recent consistency reflects changes between saved analysis snapshots, not daily "
            "practice or submission activity."
        )

    return DSAAnalyticsResponse(
        username=profile.username,
        benchmarks=AnalyticsBenchmarks(
            total_solved=config.benchmark_total_solved,
            easy_solved=config.benchmark_easy_solved,
            medium_solved=config.benchmark_medium_solved,
            hard_solved=config.benchmark_hard_solved,
            topic_coverage_count=len(config.benchmark_topic_slugs),
            topic_problem_count=config.benchmark_topic_problem_count,
        ),
        topic_analysis_available=profile.topic_statistics_available,
        topic_analysis_message=topic_message,
        topic_coverage_percent=coverage_percent,
        covered_benchmark_topics=covered_topic_count,
        benchmark_topic_count=len(config.benchmark_topic_slugs),
        difficulty=difficulty,
        topics=topics,
        weakest_topics=weakest_topics,
        assessment_notes=notes,
        readiness=readiness,
    )
