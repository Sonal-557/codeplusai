function formatCount(value) {
  return typeof value === "number" ? value.toLocaleString() : "—";
}

function StatCard({ label, value, accent = false }) {
  return (
    <div className={`stat-card${accent ? " stat-card-accent" : ""}`}>
      <span className="stat-label">{label}</span>
      <strong>{formatCount(value)}</strong>
    </div>
  );
}

export default function ProfileResults({ profile, loading }) {
  if (loading) {
    return (
      <div className="results-empty" role="status">
        <span className="loading-spinner" aria-hidden="true" />
        <span>Fetching public profile statistics…</span>
      </div>
    );
  }

  if (!profile) {
    return (
      <div className="results-empty">
        <span className="results-empty-icon" aria-hidden="true">↗</span>
        <span>Enter a username to see public profile statistics.</span>
      </div>
    );
  }

  const { difficulty, profile: metadata } = profile;

  return (
    <div className="results-content" aria-live="polite">
      <div className="profile-identity">
        <div className="profile-avatar" aria-hidden="true">
          {profile.username.slice(0, 1).toUpperCase()}
        </div>
        <div className="profile-identity-copy">
          <span className="insight-label">PUBLIC LEETCODE PROFILE</span>
          <h3>{profile.username}</h3>
        </div>
        <div className="ranking-badge">
          <span>GLOBAL RANK</span>
          <strong>{formatCount(metadata.ranking)}</strong>
        </div>
      </div>

      <div className="stats-grid">
        <StatCard label="Problems solved" value={profile.total_solved} accent />
        <StatCard label="Easy solved" value={difficulty.easy} />
        <StatCard label="Medium solved" value={difficulty.medium} />
        <StatCard label="Hard solved" value={difficulty.hard} />
      </div>

      <div className="profile-meta">
        <div>
          <span>Total submissions</span>
          <strong>{formatCount(profile.total_submissions)}</strong>
        </div>
        <div>
          <span>Acceptance rate</span>
          <strong>
            {typeof profile.acceptance_rate === "number"
              ? `${profile.acceptance_rate.toFixed(2)}%`
              : "—"}
          </strong>
        </div>
        <div>
          <span>Reputation</span>
          <strong>{formatCount(metadata.reputation)}</strong>
        </div>
      </div>
      <p className="results-footnote">Only statistics available from the public profile are shown.</p>
    </div>
  );
}
