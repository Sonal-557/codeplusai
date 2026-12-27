import { lazy, Suspense } from "react";

const ProgressChart = lazy(() => import("./ProgressChart.jsx"));

function formatDate(value, options = {}) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleDateString(undefined, options);
}

function formatCount(value) {
  return typeof value === "number" ? value.toLocaleString() : "—";
}

function getSolvedChange(snapshots) {
  const latest = snapshots?.[0]?.total_solved;
  const previous = snapshots?.[1]?.total_solved;
  if (typeof latest !== "number" || typeof previous !== "number") return null;
  return latest - previous;
}

function SummaryCard({ label, value, detail }) {
  return (
    <div className="history-summary-card">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{detail}</small>
    </div>
  );
}

export default function HistorySection({
  username,
  history,
  progress,
  loading,
  error,
}) {
  const solvedChange = getSolvedChange(history?.snapshots);
  const hasChartData = progress?.points?.some((point) =>
    ["total_solved", "easy_solved", "medium_solved", "hard_solved"].some(
      (key) => typeof point[key] === "number",
    ),
  );

  return (
    <section className="history-section dashboard-section" id="history" aria-labelledby="history-title">
      <div className="history-heading">
        <div>
          <span className="eyebrow">
            <span className="eyebrow-line" />
            Saved analysis
          </span>
          <h2 id="history-title">Your progress over time</h2>
          <p>Each profile analysis adds a snapshot, so you can see how your practice changes.</p>
        </div>
        {username && <span className="history-username">@{username}</span>}
      </div>

      {loading ? (
        <div className="history-state" role="status">
          <span className="loading-spinner" aria-hidden="true" />
          Loading saved history…
        </div>
      ) : error ? (
        <div className="history-state history-state-error" role="alert">{error}</div>
      ) : !history || history.total === 0 ? (
        <div className="history-state">
          No saved analyses were found for this profile yet.
        </div>
      ) : (
        <>
          <div className="history-summary">
            <SummaryCard
              label="Saved analyses"
              value={formatCount(history.total)}
              detail="All stored snapshots"
            />
            <SummaryCard
              label="Latest analysis"
              value={formatDate(history.snapshots[0]?.analyzed_at, {
                month: "short",
                day: "numeric",
                year: "numeric",
              })}
              detail="Most recent snapshot"
            />
            <SummaryCard
              label="Solved since prior snapshot"
              value={solvedChange === null
                ? "Not available"
                : `${solvedChange > 0 ? "+" : ""}${formatCount(solvedChange)}`}
              detail={solvedChange === null
                ? "A second snapshot is needed"
                : `Latest ${formatCount(history.snapshots[0].total_solved)} · previous ${formatCount(history.snapshots[1].total_solved)}`}
            />
          </div>

          {hasChartData ? (
            <div className="history-chart-card">
              <div className="history-chart-heading">
                <div>
                  <h3>Problem-solving progression</h3>
                  <p>Based on saved profile analyses</p>
                </div>
                <span>{progress.points.length} data points</span>
              </div>
              <Suspense fallback={<div className="history-chart chart-loading">Loading chart…</div>}>
                <ProgressChart points={progress.points} />
              </Suspense>
            </div>
          ) : (
            <div className="history-state">
              No numeric progress points are available to chart yet.
            </div>
          )}

          <div className="history-list">
            <div className="history-list-heading">
              <h3>Previous snapshots</h3>
              <span>Showing the latest {history.snapshots.length}</span>
            </div>
            <div className="history-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Analyzed</th>
                    <th>Total solved</th>
                    <th>Easy</th>
                    <th>Medium</th>
                    <th>Hard</th>
                    <th>Ranking</th>
                  </tr>
                </thead>
                <tbody>
                  {history.snapshots.map((snapshot) => (
                    <tr key={snapshot.id}>
                      <td>{formatDate(snapshot.analyzed_at, {
                        month: "short",
                        day: "numeric",
                        year: "numeric",
                        hour: "numeric",
                        minute: "2-digit",
                      })}</td>
                      <td>{formatCount(snapshot.total_solved)}</td>
                      <td>{formatCount(snapshot.easy_solved)}</td>
                      <td>{formatCount(snapshot.medium_solved)}</td>
                      <td>{formatCount(snapshot.hard_solved)}</td>
                      <td>{formatCount(snapshot.ranking)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
