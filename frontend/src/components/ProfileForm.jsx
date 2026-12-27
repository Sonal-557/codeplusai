import { useState } from "react";
import { fetchLeetCodeAnalytics } from "../services/leetcode.js";

const USERNAME_PATTERN = /^[A-Za-z0-9_-]{1,30}$/;

export default function ProfileForm({ onProfileChange, onLoadingChange }) {
  const [username, setUsername] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    const normalizedUsername = username.trim();
    onProfileChange(null);
    setError("");

    if (!USERNAME_PATTERN.test(normalizedUsername)) {
      setError("Enter a username using 1–30 letters, numbers, underscores, or hyphens.");
      return;
    }

    setLoading(true);
    onLoadingChange(true);
    try {
      const result = await fetchLeetCodeAnalytics(normalizedUsername);
      onProfileChange(result.profile, result.analytics);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
      onLoadingChange(false);
    }
  }

  return (
    <form className="profile-form" onSubmit={handleSubmit} aria-busy={loading}>
      <label className="input-label" htmlFor="leetcode-username">
        LeetCode username
      </label>
      <div className="input-row">
        <div className="input-wrap">
          <span className="input-prefix" aria-hidden="true">
            @
          </span>
          <input
            id="leetcode-username"
            name="username"
            type="text"
            autoComplete="username"
            placeholder="your_username"
            value={username}
            disabled={loading}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? "profile-error" : "profile-form-note"}
            onChange={(event) => setUsername(event.target.value)}
          />
        </div>
        <button type="submit" disabled={loading}>
          {loading ? (
            <>
              <span className="loading-spinner" aria-hidden="true" />
              Analyzing…
            </>
          ) : (
            <>
              Analyze profile
              <span aria-hidden="true">↗</span>
            </>
          )}
        </button>
      </div>
      {error ? (
        <p className="form-error" id="profile-error" role="alert">{error}</p>
      ) : (
        <p className="form-note" id="profile-form-note">
          Your next breakthrough starts with a clearer picture.
        </p>
      )}
    </form>
  );
}
