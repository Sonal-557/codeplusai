import asyncio
from collections.abc import Callable

import httpx
import pytest

from app.main import app
from app.schemas.schemas import (
    DifficultyStatistics,
    LeetCodeProfileMetadata,
    LeetCodeProfileResponse,
)
from app.services.leetcode import LeetCodeServiceError, fetch_leetcode_profile

PROFILE_RESPONSE = {
    "data": {
        "matchedUser": {
            "username": "SampleUser",
            "profile": {"ranking": 1234, "reputation": 56},
            "submitStats": {
                "acSubmissionNum": [
                    {"difficulty": "All", "count": 6, "submissions": 9},
                    {"difficulty": "Easy", "count": 2, "submissions": 3},
                    {"difficulty": "Medium", "count": 3, "submissions": 4},
                    {"difficulty": "Hard", "count": 1, "submissions": 2},
                ],
                "totalSubmissionNum": [
                    {"difficulty": "All", "count": 10, "submissions": 15},
                    {"difficulty": "Easy", "count": 4, "submissions": 5},
                    {"difficulty": "Medium", "count": 4, "submissions": 7},
                    {"difficulty": "Hard", "count": 2, "submissions": 3},
                ],
            },
            "tagProblemCounts": {
                "fundamental": [
                    {"tagName": "Array", "tagSlug": "array", "problemsSolved": 4},
                    {"tagName": "String", "tagSlug": "string", "problemsSolved": 2},
                ],
                "intermediate": [
                    {
                        "tagName": "Dynamic Programming",
                        "tagSlug": "dynamic-programming",
                        "problemsSolved": 3,
                    }
                ],
                "advanced": [],
            },
        }
    }
}


def fetch_with_response(
    response_handler: Callable[[httpx.Request], httpx.Response],
    username: str = "SampleUser",
) -> LeetCodeProfileResponse:
    transport = httpx.MockTransport(response_handler)
    return asyncio.run(fetch_leetcode_profile(username, transport=transport))


def get(path: str) -> httpx.Response:
    async def request() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await client.get(path)

    return asyncio.run(request())


def test_fetches_and_calculates_public_profile_statistics() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://leetcode.com/graphql/"
        assert request.method == "POST"
        return httpx.Response(200, json=PROFILE_RESPONSE)

    profile = fetch_with_response(handle)

    assert profile.model_dump() == {
        "username": "SampleUser",
        "profile": {"username": "SampleUser", "ranking": 1234, "reputation": 56.0},
        "total_solved": 6,
        "difficulty": {"easy": 2, "medium": 3, "hard": 1},
        "total_submissions": 15,
        "acceptance_rate": 60.0,
        "topic_statistics_available": True,
        "topics": [
            {
                "topic_name": "Array",
                "topic_slug": "array",
                "category": "basic",
                "problems_solved": 4,
            },
            {
                "topic_name": "Dynamic Programming",
                "topic_slug": "dynamic-programming",
                "category": "intermediate",
                "problems_solved": 3,
            },
            {
                "topic_name": "String",
                "topic_slug": "string",
                "category": "basic",
                "problems_solved": 2,
            },
        ],
    }


def test_rejects_invalid_username_without_requesting_leetcode() -> None:
    def unexpected_request(_: httpx.Request) -> httpx.Response:
        pytest.fail("Invalid username must not trigger an HTTP request.")

    with pytest.raises(LeetCodeServiceError) as error:
        fetch_with_response(unexpected_request, "invalid username")

    assert error.value.status_code == 422


def test_nonexistent_profile_returns_not_found() -> None:
    response = {"data": {"matchedUser": None}}

    with pytest.raises(LeetCodeServiceError) as error:
        fetch_with_response(lambda _: httpx.Response(200, json=response))

    assert error.value.status_code == 404


def test_graphql_errors_are_not_reported_as_missing_profiles() -> None:
    response = {
        "data": {"matchedUser": None},
        "errors": [{"message": "upstream query failure"}],
    }

    with pytest.raises(LeetCodeServiceError) as error:
        fetch_with_response(lambda _: httpx.Response(200, json=response))

    assert error.value.status_code == 502
    assert "upstream query failure" not in error.value.message


def test_missing_statistics_are_returned_as_unavailable() -> None:
    response = {"data": {"matchedUser": {"username": "SampleUser"}}}

    profile = fetch_with_response(lambda _: httpx.Response(200, json=response))

    assert profile.total_solved is None
    assert profile.difficulty.model_dump() == {
        "easy": None,
        "medium": None,
        "hard": None,
    }
    assert profile.total_submissions is None
    assert profile.acceptance_rate is None


def test_leetcode_timeout_maps_to_gateway_timeout() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("request timed out", request=request)

    with pytest.raises(LeetCodeServiceError) as error:
        fetch_with_response(timeout)

    assert error.value.status_code == 504


def test_leetcode_rate_limit_is_propagated() -> None:
    with pytest.raises(LeetCodeServiceError) as error:
        fetch_with_response(lambda _: httpx.Response(429))

    assert error.value.status_code == 429


def test_leetcode_server_error_maps_to_bad_gateway() -> None:
    with pytest.raises(LeetCodeServiceError) as error:
        fetch_with_response(lambda _: httpx.Response(503))

    assert error.value.status_code == 502


def test_profile_endpoint_returns_structured_response(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_profile(username: str) -> LeetCodeProfileResponse:
        assert username == "SampleUser"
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

    assert response.status_code == 200
    assert response.json()["total_solved"] == 6
    assert response.json()["difficulty"] == {"easy": 2, "medium": 3, "hard": 1}


def test_profile_endpoint_rejects_invalid_username() -> None:
    response = get("/api/leetcode/profile/invalid%20username")

    assert response.status_code == 422


def test_profile_endpoint_rejects_empty_username() -> None:
    response = get("/api/leetcode/profile/")

    assert response.status_code == 422
    assert response.json()["detail"] == "LeetCode username cannot be empty."
