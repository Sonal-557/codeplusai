import { useEffect, useState } from "react";
import { generateLeetCodeStudyPlan } from "../services/leetcode.js";

export default function StudyPlanSection({ username }) {
  const [plan, setPlan] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setPlan(null);
    setError("");
  }, [username]);

  async function handleGenerate() {
    setLoading(true);
    setError("");
    try {
      setPlan(await generateLeetCodeStudyPlan(username));
    } catch (requestError) {
      setPlan(null);
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="study-plan-section dashboard-section" id="study-plan" aria-labelledby="study-plan-title">
      <div className="study-plan-heading">
        <div>
          <span className="eyebrow">
            <span className="eyebrow-line" />
            Personalized practice
          </span>
          <h2 id="study-plan-title">Your next 7 days, thoughtfully planned</h2>
          <p>
            Build a focused revision week from your public profile, readiness analysis,
            and saved progress.
          </p>
        </div>
        <button
          className="study-plan-button"
          type="button"
          onClick={handleGenerate}
          disabled={loading}
        >
          {loading ? (
            <>
              <span className="loading-spinner" aria-hidden="true" />
              Building your plan…
            </>
          ) : (
            "Generate study plan"
          )}
        </button>
      </div>

      {error && <p className="study-plan-error" role="alert">{error}</p>}
      {loading && (
        <div className="study-plan-state" role="status">
          <span className="loading-spinner" aria-hidden="true" />
          Using your latest analysis to prepare a practical revision week.
        </div>
      )}

      {plan && !loading && (
        <>
          <div className="study-plan-summary">
            <p>{plan.topic_selection_explanation}</p>
            <small>{plan.data_basis_note}</small>
          </div>
          <div className="study-plan-days">
            {plan.days.map((day) => (
              <article className="study-plan-day" key={day.day_number}>
                <div className="study-plan-day-heading">
                  <span>DAY {day.day_number}</span>
                  <span>{day.estimated_study_minutes} MIN</span>
                </div>
                <h3>{day.focus_topic}</h3>
                <span className="study-plan-difficulty">
                  {day.suggested_difficulty}
                </span>
                <div className="study-plan-detail">
                  <strong>Objectives</strong>
                  <ul>
                    {day.objectives.map((objective, index) => (
                      <li key={`${day.day_number}-objective-${index}`}>{objective}</li>
                    ))}
                  </ul>
                </div>
                <div className="study-plan-detail">
                  <strong>Practice targets</strong>
                  <ul>
                    {day.tasks.map((task, index) => (
                      <li key={`${day.day_number}-task-${index}`}>{task}</li>
                    ))}
                  </ul>
                </div>
              </article>
            ))}
          </div>
          <p className="study-plan-disclaimer">{plan.disclaimer}</p>
        </>
      )}
    </section>
  );
}
