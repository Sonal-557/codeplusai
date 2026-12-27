import re
from typing import Any

import httpx
from pydantic import ValidationError

from app.schemas.schemas import (
    DifficultyStatistics,
    LeetCodeProfileMetadata,
    LeetCodeProfileResponse,
    LeetCodeTopicStatistic,
)

LEETCODE_GRAPHQL_URL = "https://leetcode.com/graphql/"
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,30}$")
REQUEST_TIMEOUT = httpx.Timeout(10.0, connect=3.0)

PROFILE_QUERY = """
query userProfile($username: String!) {
  matchedUser(username: $username) {
    username
    profile {
      ranking
      reputation
    }
    submitStats {
      acSubmissionNum {
        difficulty
        count
        submissions
      }
      totalSubmissionNum {
        difficulty
        count
        submissions
      }
    }
    tagProblemCounts {
      fundamental {
        tagName
        tagSlug
        problemsSolved
      }
      intermediate {
        tagName
        tagSlug
        problemsSolved
      }
      advanced {
        tagName
        tagSlug
        problemsSolved
      }
    }
  }
}
"""


class LeetCodeServiceError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _submission_counts(
    submit_stats: dict[str, Any],
    key: str,
    metric: str,
) -> dict[str, int | None]:
    rows = submit_stats.get(key)
    if rows is None:
        return {}
    if not isinstance(rows, list):
        raise LeetCodeServiceError(502, "LeetCode returned an unexpected profile response.")

    counts: dict[str, int | None] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise LeetCodeServiceError(502, "LeetCode returned an unexpected profile response.")

        difficulty = row.get("difficulty")
        if not isinstance(difficulty, str) or difficulty not in {
            "All",
            "Easy",
            "Medium",
            "Hard",
        }:
            continue
        if difficulty in counts:
            raise LeetCodeServiceError(502, "LeetCode returned duplicate submission statistics.")

        value = row.get(metric)
        if value is None:
            counts[difficulty] = None
        elif isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            counts[difficulty] = value
        else:
            raise LeetCodeServiceError(502, "LeetCode returned invalid profile statistics.")
    return counts


def _total_count(counts: dict[str, int | None]) -> int | None:
    total = counts.get("All")
    if total is not None:
        return total
    values = (counts.get("Easy"), counts.get("Medium"), counts.get("Hard"))
    if all(value is not None for value in values):
        return sum(value for value in values if value is not None)
    return None


def _topic_statistics(
    matched_user: dict[str, Any],
) -> tuple[bool, list[LeetCodeTopicStatistic]]:
    raw_counts = matched_user.get("tagProblemCounts")
    if not isinstance(raw_counts, dict):
        return False, []

    categories = {
        "fundamental": "basic",
        "intermediate": "intermediate",
        "advanced": "advanced",
    }
    topics_by_slug: dict[str, LeetCodeTopicStatistic] = {}
    has_category_data = False
    for source_category, category in categories.items():
        rows = raw_counts.get(source_category)
        if not isinstance(rows, list):
            continue
        has_category_data = True
        for row in rows:
            if not isinstance(row, dict):
                continue
            name = row.get("tagName")
            slug = row.get("tagSlug")
            solved = row.get("problemsSolved")
            if (
                not isinstance(name, str)
                or not name.strip()
                or not isinstance(slug, str)
                or not slug.strip()
                or not isinstance(solved, int)
                or isinstance(solved, bool)
                or solved < 0
            ):
                continue
            topic = LeetCodeTopicStatistic(
                topic_name=name.strip(),
                topic_slug=slug.strip().lower(),
                category=category,
                problems_solved=solved,
            )
            existing = topics_by_slug.get(topic.topic_slug)
            if existing is None or topic.problems_solved > existing.problems_solved:
                topics_by_slug[topic.topic_slug] = topic

    topics = sorted(topics_by_slug.values(), key=lambda topic: (topic.topic_name.lower(), topic.topic_slug))
    return has_category_data, topics


async def fetch_leetcode_profile(
    username: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> LeetCodeProfileResponse:
    if not USERNAME_PATTERN.fullmatch(username):
        raise LeetCodeServiceError(
            422,
            "Username must be 1–30 characters and contain only letters, numbers, underscores, or hyphens.",
        )

    try:
        async with httpx.AsyncClient(
            timeout=REQUEST_TIMEOUT,
            transport=transport,
            headers={"Content-Type": "application/json"},
        ) as client:
            response = await client.post(
                LEETCODE_GRAPHQL_URL,
                json={"query": PROFILE_QUERY, "variables": {"username": username}},
            )
    except httpx.TimeoutException as exc:
        raise LeetCodeServiceError(
            504,
            "LeetCode profile request timed out. Please try again.",
        ) from exc
    except httpx.RequestError as exc:
        raise LeetCodeServiceError(502, "Could not reach LeetCode. Please try again later.") from exc

    if response.status_code == 429:
        raise LeetCodeServiceError(
            429,
            "LeetCode is rate limiting requests. Please try again later.",
        )
    if response.is_error:
        raise LeetCodeServiceError(502, "LeetCode is temporarily unavailable.")

    try:
        payload = response.json()
    except ValueError as exc:
        raise LeetCodeServiceError(502, "LeetCode returned an unexpected response.") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
        raise LeetCodeServiceError(502, "LeetCode returned an unexpected response.")

    if payload.get("errors"):
        raise LeetCodeServiceError(502, "LeetCode returned an unexpected profile response.")

    matched_user = payload["data"].get("matchedUser")
    if matched_user is None:
        raise LeetCodeServiceError(404, f"No public LeetCode profile was found for '{username}'.")
    if not isinstance(matched_user, dict):
        raise LeetCodeServiceError(502, "LeetCode returned an unexpected profile response.")

    returned_username = matched_user.get("username")
    if not isinstance(returned_username, str) or not returned_username:
        raise LeetCodeServiceError(502, "LeetCode returned an unexpected profile response.")

    profile = matched_user.get("profile")
    if profile is not None and not isinstance(profile, dict):
        raise LeetCodeServiceError(502, "LeetCode returned an unexpected profile response.")
    profile = profile or {}
    ranking = profile.get("ranking")
    reputation = profile.get("reputation")
    if ranking is not None and (
        not isinstance(ranking, int) or isinstance(ranking, bool) or ranking < 0
    ):
        raise LeetCodeServiceError(502, "LeetCode returned invalid profile metadata.")
    if reputation is not None and (
        not isinstance(reputation, (int, float))
        or isinstance(reputation, bool)
        or reputation < 0
    ):
        raise LeetCodeServiceError(502, "LeetCode returned invalid profile metadata.")

    submit_stats = matched_user.get("submitStats")
    if submit_stats is not None and not isinstance(submit_stats, dict):
        raise LeetCodeServiceError(502, "LeetCode returned an unexpected profile response.")
    submit_stats = submit_stats or {}

    accepted = _submission_counts(submit_stats, "acSubmissionNum", "count")
    accepted_submissions = _submission_counts(submit_stats, "acSubmissionNum", "submissions")
    total_submissions_by_difficulty = _submission_counts(
        submit_stats, "totalSubmissionNum", "submissions"
    )
    difficulty = DifficultyStatistics(
        easy=accepted.get("Easy"),
        medium=accepted.get("Medium"),
        hard=accepted.get("Hard"),
    )
    total_solved = _total_count(accepted)
    total_submissions = _total_count(total_submissions_by_difficulty)
    accepted_submission_count = _total_count(accepted_submissions)
    acceptance_rate = None
    if (
        accepted_submission_count is not None
        and total_submissions is not None
        and total_submissions > 0
    ):
        acceptance_rate = round(accepted_submission_count / total_submissions * 100, 2)

    topic_statistics_available, topics = _topic_statistics(matched_user)
    try:
        return LeetCodeProfileResponse(
            username=returned_username,
            profile=LeetCodeProfileMetadata(
                username=returned_username,
                ranking=ranking,
                reputation=reputation,
            ),
            total_solved=total_solved,
            difficulty=difficulty,
            total_submissions=total_submissions,
            acceptance_rate=acceptance_rate,
            topic_statistics_available=topic_statistics_available,
            topics=topics,
        )
    except ValidationError as exc:
        raise LeetCodeServiceError(502, "LeetCode returned invalid profile statistics.") from exc
