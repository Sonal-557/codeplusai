function formatCount(value) {
  return typeof value === "number" ? value.toLocaleString() : "Not available";
}

function formatDate(value) {
  if (!value) return "Not available";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Not available"
    : date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
}

function OverviewMetric({ label, value, detail, accent = false }) {
  return (
    <article className={`overview-metric${accent ? " overview-metric-accent" : ""}`}>
      <span>{label}</span>
      <strong>{value}</strong>
      {detail && <small>{detail}</small>}
    </article>
  );
}

export default function OverviewSection({
  profile,
  analytics,
  history,
  historyLoading,
  historyError,
}) {
  const analyzedAt = history?.snapshots?.[0]?.analyzed_at;
  const readiness = analytics.readiness;
  const historyDetail = historyLoading
    ? "Loading saved history"
    : historyError
      ? "History unavailable"
      : history?.snapshots?.length
        ? "Latest saved snapshot"
        : "No saved snapshot available";

  return (
    <section className="dashboard-section overview-section" id="overview" aria-labelledby="overview-title">
      <div className="overview-heading">
        <div>
          <span className="eyebrow">
            <span className="eyebrow-line" />
            Profile overview
          </span>
          <h2 id="overview-title">Your preparation at a glance</h2>
          <p>Public LeetCode statistics and the latest CodePulse readiness assessment.</p>
        </div>
        <div className="overview-identity">
          <span className="overview-avatar" aria-hidden="true">
            {profile.username.slice(0, 1).toUpperCase()}
          </span>
          <div>
            <strong>{profile.username}</strong>
            <span>LeetCode profile</span>
          </div>
        </div>
      </div>

      <div className="overview-metrics">
        <OverviewMetric
          label="Problems solved"
          value={formatCount(profile.total_solved)}
          detail="All difficulties"
          accent
        />
        <OverviewMetric label="Easy" value={formatCount(profile.difficulty.easy)} />
        <OverviewMetric label="Medium" value={formatCount(profile.difficulty.medium)} />
        <OverviewMetric label="Hard" value={formatCount(profile.difficulty.hard)} />
        {typeof profile.acceptance_rate === "number" && (
          <OverviewMetric
            label="Acceptance rate"
            value={`${profile.acceptance_rate.toFixed(2)}%`}
            detail="From returned submission data"
          />
        )}
        {typeof profile.profile.ranking === "number" && (
          <OverviewMetric label="Global ranking" value={formatCount(profile.profile.ranking)} />
        )}
        <OverviewMetric
          label="OA readiness"
          value={readiness.score === null ? "Not available" : `${readiness.score.toFixed(1)} / 100`}
          detail={readiness.classification ?? "Insufficient data to classify"}
          accent
        />
        <OverviewMetric
          label="Last analysis"
          value={historyLoading ? "Loading" : formatDate(analyzedAt)}
          detail={historyDetail}
        />
      </div>
      <p className="overview-note">
        “Not available” means LeetCode did not return that statistic or saved history could not be read.
        Readiness is an internal preparation heuristic, not a hiring prediction.
      </p>
    </section>
  );
}
