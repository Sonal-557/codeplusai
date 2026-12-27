import { useRef, useState } from "react";
import AnalyticsSection from "../components/AnalyticsSection.jsx";
import Brand from "../components/Brand.jsx";
import HistorySection from "../components/HistorySection.jsx";
import OverviewSection from "../components/OverviewSection.jsx";
import ProfileForm from "../components/ProfileForm.jsx";
import StudyPlanSection from "../components/StudyPlanSection.jsx";
import { fetchLeetCodeHistory } from "../services/leetcode.js";

const navigationItems = [
  { id: "overview", label: "Overview", icon: "01" },
  { id: "analytics", label: "Difficulty & readiness", icon: "02" },
  { id: "topics", label: "Topic performance", icon: "03" },
  { id: "history", label: "Progress history", icon: "04" },
  { id: "study-plan", label: "7-day study plan", icon: "05" },
];

function DashboardSidebar({ hasProfile }) {
  return (
    <aside className="dashboard-sidebar">
      <Brand />
      <div className="sidebar-workspace-label">YOUR WORKSPACE</div>
      <nav className="dashboard-navigation" aria-label="Dashboard sections">
        {navigationItems.map((item, index) => {
          const unavailable = !hasProfile && index > 0;
          return (
            <a
              className={`dashboard-nav-link${unavailable ? " is-disabled" : ""}`}
              href={unavailable ? undefined : `#${item.id}`}
              aria-disabled={unavailable}
              key={item.id}
            >
              <span aria-hidden="true">{item.icon}</span>
              {item.label}
            </a>
          );
        })}
      </nav>
      <div className="sidebar-footer">
        <span className="status-dot" />
        Public profile analytics
        <small>No LeetCode password needed</small>
      </div>
    </aside>
  );
}

function DashboardWelcome({ loading }) {
  return (
    <section className="dashboard-welcome dashboard-section" id="overview" aria-labelledby="welcome-title">
      <div className="welcome-mark" aria-hidden="true">↗</div>
      {loading ? (
        <>
          <span className="loading-spinner" aria-hidden="true" />
          <h2 id="welcome-title">Analyzing your profile</h2>
          <p>Fetching public statistics and preparing your analytics workspace.</p>
        </>
      ) : (
        <>
          <span className="eyebrow">
            <span className="eyebrow-line" />
            Start with your public profile
          </span>
          <h2 id="welcome-title">Your progress, made actionable.</h2>
          <p>
            Analyze a LeetCode username to see real difficulty and topic insights,
            readiness, saved progress, and a personalized study plan.
          </p>
          <div className="welcome-data-note">
            Dashboard metrics and charts appear only when returned by the profile and history APIs.
          </div>
        </>
      )}
    </section>
  );
}

export default function LandingPage() {
  const [profile, setProfile] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState(null);
  const [progress, setProgress] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const historyRequestId = useRef(0);

  async function handleProfileChange(nextProfile, nextAnalytics) {
    const requestId = ++historyRequestId.current;
    setProfile(nextProfile);
    setAnalytics(nextAnalytics ?? null);
    setHistory(null);
    setProgress(null);
    setHistoryError("");
    if (!nextProfile) {
      setHistoryLoading(false);
      return;
    }

    setHistoryLoading(true);
    try {
      const result = await fetchLeetCodeHistory(nextProfile.username);
      if (requestId === historyRequestId.current) {
        setHistory(result.history);
        setProgress(result.progress);
      }
    } catch (error) {
      if (requestId === historyRequestId.current) setHistoryError(error.message);
    } finally {
      if (requestId === historyRequestId.current) setHistoryLoading(false);
    }
  }

  return (
    <div className="dashboard-shell">
      <DashboardSidebar hasProfile={Boolean(profile)} />
      <main className="dashboard-main">
        <header className="dashboard-toolbar">
          <div className="dashboard-title">
            <span className="eyebrow">
              <span className="eyebrow-line" />
              LEETCODE ANALYTICS
            </span>
            <h1>DSA dashboard</h1>
            <p>A focused view of your practice and what to work on next.</p>
          </div>
          <div className="dashboard-search">
            <ProfileForm
              onProfileChange={handleProfileChange}
              onLoadingChange={setLoading}
            />
          </div>
        </header>

        {profile && analytics ? (
          <>
            <OverviewSection
              profile={profile}
              analytics={analytics}
              history={history}
              historyLoading={historyLoading}
              historyError={historyError}
            />
            <AnalyticsSection profile={profile} analytics={analytics} />
            <HistorySection
              username={profile.username}
              history={history}
              progress={progress}
              loading={historyLoading}
              error={historyError}
            />
            <StudyPlanSection username={profile.username} />
          </>
        ) : (
          <DashboardWelcome loading={loading} />
        )}

        <footer className="dashboard-footer">
          <span>CodePulse AI</span>
          <span>Preparation insights, not hiring predictions.</span>
        </footer>
      </main>
    </div>
  );
}
