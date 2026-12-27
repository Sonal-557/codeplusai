import { API_BASE_URL } from "./api.js";

export async function fetchLeetCodeProfile(username) {
  const payload = await requestJson(
    `${API_BASE_URL}/api/leetcode/profile/${encodeURIComponent(username)}`,
    "Unable to load this LeetCode profile.",
  );
  if (!payload || typeof payload.username !== "string" || !payload.profile) {
    throw new Error("The backend returned an unexpected profile response.");
  }
  return payload;
}

export async function fetchLeetCodeAnalytics(username) {
  const payload = await requestJson(
    `${API_BASE_URL}/api/leetcode/analytics/${encodeURIComponent(username)}`,
    "Unable to analyze this LeetCode profile.",
  );
  if (!payload?.profile || !payload?.analytics) {
    throw new Error("The backend returned an unexpected analytics response.");
  }
  return payload;
}

export async function fetchLeetCodeHistory(username) {
  const encodedUsername = encodeURIComponent(username);
  const [history, progress] = await Promise.all([
    requestJson(
      `${API_BASE_URL}/api/leetcode/history/${encodedUsername}?limit=20`,
      "Unable to load saved profile history.",
    ),
    requestJson(
      `${API_BASE_URL}/api/leetcode/history/${encodedUsername}/progress?limit=100`,
      "Unable to load profile progress.",
    ),
  ]);
  return { history, progress };
}

export async function generateLeetCodeStudyPlan(username) {
  const payload = await requestJson(
    `${API_BASE_URL}/api/leetcode/study-plan/${encodeURIComponent(username)}`,
    "Unable to generate a study plan.",
    { method: "POST" },
  );
  if (!Array.isArray(payload?.days) || payload.days.length !== 7) {
    throw new Error("The backend returned an unexpected study-plan response.");
  }
  return payload;
}

async function requestJson(url, fallbackMessage, options = {}) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error("Could not reach CodePulse AI. Check that the backend is running.");
  }

  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = payload?.detail;
    throw new Error(typeof detail === "string" ? detail : fallbackMessage);
  }
  return payload;
}
