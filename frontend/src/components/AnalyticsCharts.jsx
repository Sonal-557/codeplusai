import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const difficultyColors = {
  Easy: "#79c8ff",
  Medium: "#c6a0ff",
  Hard: "#ff9e9e",
};

const classificationColors = {
  Strong: "#8cf2c4",
  Moderate: "#79c8ff",
  "Needs Improvement": "#ff9e9e",
};

const tooltipStyle = {
  border: "1px solid rgba(145, 164, 192, .2)",
  borderRadius: 8,
  background: "#101724",
  color: "#eef2f8",
  fontSize: 11,
};

function ChartEmpty({ children }) {
  return <div className="dashboard-chart-empty">{children}</div>;
}

function DifficultyDistribution({ profile }) {
  const data = [
    { name: "Easy", value: profile.difficulty.easy },
    { name: "Medium", value: profile.difficulty.medium },
    { name: "Hard", value: profile.difficulty.hard },
  ].filter((item) => typeof item.value === "number");
  const solvedCount = data.reduce((total, item) => total + item.value, 0);

  return (
    <article className="analytics-panel dashboard-chart-panel">
      <div className="analytics-panel-heading">
        <div>
          <h3>Difficulty distribution</h3>
          <p>Accepted problems by LeetCode difficulty.</p>
        </div>
      </div>
      {data.length === 0 ? (
        <ChartEmpty>No difficulty counts were returned for this profile.</ChartEmpty>
      ) : solvedCount === 0 ? (
        <ChartEmpty>Returned difficulty counts contain no solved problems to chart.</ChartEmpty>
      ) : (
        <div className="difficulty-chart" aria-label="Difficulty distribution chart">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                innerRadius="58%"
                outerRadius="82%"
                paddingAngle={3}
                stroke="none"
              >
                {data.map((item) => (
                  <Cell key={item.name} fill={difficultyColors[item.name]} />
                ))}
              </Pie>
              <Tooltip contentStyle={tooltipStyle} formatter={(value) => [value, "Solved"]} />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
      )}
    </article>
  );
}

function TopicSolvedChart({ topics }) {
  const chartHeight = Math.max(270, topics.length * 28);

  return (
    <article className="analytics-panel dashboard-chart-panel">
      <div className="analytics-panel-heading">
        <div>
          <h3>Problems solved by topic</h3>
          <p>Counts returned by LeetCode; topic tags may overlap.</p>
        </div>
      </div>
      {topics.length === 0 ? (
        <ChartEmpty>Topic-wise solved counts are unavailable for this profile.</ChartEmpty>
      ) : (
        <div className="topic-chart-scroll" aria-label="Topic problems solved chart">
          <div className="topic-solved-chart" style={{ height: chartHeight }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={topics}
                layout="vertical"
                margin={{ top: 6, right: 14, left: 0, bottom: 4 }}
              >
                <CartesianGrid
                  horizontal={false}
                  stroke="rgba(145, 164, 192, .12)"
                  strokeDasharray="3 5"
                />
                <XAxis
                  type="number"
                  allowDecimals={false}
                  tick={{ fill: "#8490a1", fontSize: 9 }}
                  axisLine={{ stroke: "rgba(145, 164, 192, .2)" }}
                  tickLine={false}
                />
                <YAxis
                  type="category"
                  dataKey="topic_name"
                  width={120}
                  interval={0}
                  tick={{ fill: "#aab4c3", fontSize: 9 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={tooltipStyle}
                  formatter={(value) => [value, "Problems solved"]}
                />
                <Bar dataKey="problems_solved" name="Solved" radius={[0, 4, 4, 0]}>
                  {topics.map((topic) => (
                    <Cell
                      key={topic.topic_slug}
                      fill={classificationColors[topic.classification] ?? "#8cf2c4"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </article>
  );
}

export default function AnalyticsCharts({ profile, analytics }) {
  return (
    <div className="dashboard-chart-grid">
      <DifficultyDistribution profile={profile} />
      <TopicSolvedChart topics={analytics.topics} />
    </div>
  );
}
