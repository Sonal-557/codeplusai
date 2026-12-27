import { lazy, Suspense } from "react";

const AnalyticsCharts = lazy(() => import("./AnalyticsCharts.jsx"));

function formatPercent(value) {
  return typeof value === "number" ? `${value.toFixed(1)}%` : "—";
}

function ReadinessComponentCard({ component }) {
  const weightChanged = Math.abs(component.base_weight - component.effective_weight) > 0.01;

  return (
    <div className={`readiness-component${component.available ? "" : " is-unavailable"}`}>
      <div className="readiness-component-heading">
        <strong>{component.name}</strong>
        <span>
          {component.available
            ? `${component.points_earned.toFixed(1)} / ${component.effective_weight.toFixed(1)} pts`
            : "Unavailable"}
        </span>
      </div>
      <div
        className="readiness-track"
        role="progressbar"
        aria-label={`${component.name} component score`}
        aria-valuemin="0"
        aria-valuemax="100"
        aria-valuenow={component.component_score ?? 0}
      >
        <span style={{ width: `${component.component_score ?? 0}%` }} />
      </div>
      <div className="readiness-component-footer">
        <span>
          {component.available
            ? `${formatPercent(component.component_score)} component score`
            : component.reason}
        </span>
        <span>
          {weightChanged
            ? `${component.base_weight}% base · ${component.effective_weight.toFixed(1)}% adjusted`
            : `${component.base_weight}% weight`}
        </span>
      </div>
    </div>
  );
}

function DifficultyMetric({ name, percentage, targetProgress }) {
  return (
    <div className="analytics-difficulty-card">
      <span>{name}</span>
      <strong>{formatPercent(percentage)}</strong>
      <small>{formatPercent(targetProgress)} of target</small>
    </div>
  );
}

export default function AnalyticsSection({ profile, analytics }) {
  if (!analytics) return null;

  const { difficulty, readiness, benchmarks } = analytics;
  const topicGroups = [
    { name: "Strong", topics: analytics.topics.filter((topic) => topic.classification === "Strong") },
    { name: "Moderate", topics: analytics.topics.filter((topic) => topic.classification === "Moderate") },
    {
      name: "Needs improvement",
      topics: analytics.topics.filter((topic) => topic.classification === "Needs Improvement"),
    },
  ];

  return (
    <section className="analytics-section dashboard-section" id="analytics" aria-labelledby="analytics-title">
      <div className="analytics-heading">
        <div>
          <span className="eyebrow">
            <span className="eyebrow-line" />
            Preparation analytics
          </span>
          <h2 id="analytics-title">Performance &amp; readiness</h2>
          <p>
            Difficulty analytics and an explainable preparation score, grounded in your returned profile data.
          </p>
        </div>
        <div className="readiness-score-card">
          <span>OA READINESS</span>
          <strong>{readiness.score === null ? "—" : readiness.score.toFixed(1)}</strong>
          <small>out of 100</small>
          {readiness.classification && (
            <span className="readiness-classification">{readiness.classification}</span>
          )}
        </div>
      </div>

      <p className="readiness-explanation">{readiness.explanation}</p>

      <div className="analytics-grid">
        <div className="analytics-panel readiness-breakdown">
          <div className="analytics-panel-heading">
            <div>
              <h3>Score breakdown</h3>
              <p>Configured weights are redistributed if a component is unavailable.</p>
            </div>
          </div>
          <div className="readiness-components">
            {readiness.components.map((component) => (
              <ReadinessComponentCard key={component.name} component={component} />
            ))}
          </div>
          <p className="analytics-benchmark-note">
            Benchmarks: {benchmarks.total_solved} total · {benchmarks.easy_solved} Easy ·{" "}
            {benchmarks.medium_solved} Medium · {benchmarks.hard_solved} Hard
          </p>
        </div>

        <div className="analytics-panel difficulty-analysis">
          <div className="analytics-panel-heading">
            <div>
              <h3>Difficulty profile</h3>
              <p>
                {difficulty.total_solved === null
                  ? "Total solved count unavailable"
                  : `${difficulty.total_solved.toLocaleString()} problems solved`}
              </p>
            </div>
          </div>
          <div className="analytics-difficulty-grid">
            <DifficultyMetric
              name="Easy"
              percentage={difficulty.easy_percentage}
              targetProgress={difficulty.easy_target_progress_percent}
            />
            <DifficultyMetric
              name="Medium"
              percentage={difficulty.medium_percentage}
              targetProgress={difficulty.medium_target_progress_percent}
            />
            <DifficultyMetric
              name="Hard"
              percentage={difficulty.hard_percentage}
              targetProgress={difficulty.hard_target_progress_percent}
            />
          </div>
          <div className="difficulty-assessment">
            <span>Medium-to-Easy ratio</span>
            <strong>
              {typeof difficulty.medium_to_easy_ratio === "number"
                ? `${difficulty.medium_to_easy_ratio.toFixed(2)}×`
                : "—"}
            </strong>
          </div>
          <p className="difficulty-assessment-note">
            {difficulty.distribution_assessment ?? "Distribution assessment unavailable."}
          </p>
        </div>
      </div>

      <Suspense fallback={<div className="dashboard-chart-loading" role="status">Loading analytics charts…</div>}>
        <AnalyticsCharts profile={profile} analytics={analytics} />
      </Suspense>

      <div className="analytics-panel topic-analysis" id="topics">
        <div className="analytics-panel-heading">
          <div>
            <h3>Topic performance</h3>
            <p>{analytics.topic_analysis_message}</p>
          </div>
          <span className="topic-coverage-badge">
            {analytics.topic_coverage_percent === null
              ? "Coverage unavailable"
              : `${analytics.covered_benchmark_topics} / ${analytics.benchmark_topic_count} topics · ${formatPercent(analytics.topic_coverage_percent)}`}
          </span>
        </div>

        {analytics.weakest_topics.length > 0 && (
          <div className="weakest-topics">
            <h4>Three weakest returned topics</h4>
            <div className="weakness-grid">
              {analytics.weakest_topics.map((topic) => (
                <article className="weakness-card" key={topic.topic_slug}>
                  <div>
                    <strong>{topic.topic_name}</strong>
                    <span>{topic.mastery_percent.toFixed(0)}% mastery</span>
                  </div>
                  <p>{topic.reason}</p>
                </article>
              ))}
            </div>
          </div>
        )}

        {analytics.topics.length > 0 ? (
          <>
            <div className="topic-groups">
              {topicGroups.map((group) => (
                <div className="topic-group-card" key={group.name}>
                  <span>{group.name}</span>
                  <strong>{group.topics.length}</strong>
                  <small>returned topics</small>
                </div>
              ))}
            </div>
            <div className="topic-table-wrap">
              <table className="topic-table">
                <thead>
                  <tr>
                    <th>Topic</th>
                    <th>Category</th>
                    <th>Solved</th>
                    <th>Share of total solved</th>
                    <th>Mastery / target</th>
                    <th>Assessment</th>
                  </tr>
                </thead>
                <tbody>
                  {analytics.topics.map((topic) => (
                    <tr key={topic.topic_slug}>
                      <td>{topic.topic_name}</td>
                      <td>{topic.category}</td>
                      <td>{topic.problems_solved.toLocaleString()}</td>
                      <td>{formatPercent(topic.share_of_total_solved_percent)}</td>
                      <td>
                        <div
                          className="topic-mastery-track"
                          role="progressbar"
                          aria-label={`${topic.topic_name} mastery`}
                          aria-valuemin="0"
                          aria-valuemax="100"
                          aria-valuenow={topic.mastery_percent}
                        >
                          <span style={{ width: `${topic.mastery_percent}%` }} />
                        </div>
                        <span className="topic-mastery-label">
                          {topic.mastery_percent.toFixed(0)}% / {topic.benchmark_target}
                        </span>
                      </td>
                      <td>
                        <span className={`topic-classification topic-${topic.classification.toLowerCase().replaceAll(" ", "-")}`}>
                          {topic.classification}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="topic-overlap-note">
              LeetCode topic tags can overlap: per-topic solved counts are not unique problem totals and
              should not be added together.
            </p>
          </>
        ) : (
          <div className="topic-empty">
            Topic strengths and weaknesses cannot be assessed without returned topic data.
          </div>
        )}
      </div>

      <ul className="analytics-notes">
        {analytics.assessment_notes.map((note) => <li key={note}>{note}</li>)}
      </ul>
    </section>
  );
}
