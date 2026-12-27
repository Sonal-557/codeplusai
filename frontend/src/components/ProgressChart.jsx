import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

function formatDate(value, options = {}) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleDateString(undefined, options);
}

export default function ProgressChart({ points }) {
  return (
    <div className="history-chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={points}
          margin={{ top: 12, right: 12, left: -14, bottom: 4 }}
        >
          <CartesianGrid stroke="rgba(145, 164, 192, .12)" strokeDasharray="3 5" />
          <XAxis
            dataKey="analyzed_at"
            tickFormatter={(value) => formatDate(value, { month: "short", day: "numeric" })}
            tick={{ fill: "#8490a1", fontSize: 10 }}
            axisLine={{ stroke: "rgba(145, 164, 192, .2)" }}
            tickLine={false}
          />
          <YAxis
            allowDecimals={false}
            tick={{ fill: "#8490a1", fontSize: 10 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            labelFormatter={(value) => formatDate(value, {
              month: "long",
              day: "numeric",
              year: "numeric",
            })}
            contentStyle={{
              border: "1px solid rgba(145, 164, 192, .2)",
              borderRadius: 8,
              background: "#101724",
              color: "#eef2f8",
            }}
          />
          <Legend />
          <Line
            type="monotone"
            dataKey="total_solved"
            name="Total"
            stroke="#8cf2c4"
            connectNulls
            strokeWidth={2.5}
            dot={{ r: 3 }}
          />
          <Line
            type="monotone"
            dataKey="easy_solved"
            name="Easy"
            stroke="#79c8ff"
            connectNulls
            strokeWidth={1.6}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="medium_solved"
            name="Medium"
            stroke="#c6a0ff"
            connectNulls
            strokeWidth={1.6}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="hard_solved"
            name="Hard"
            stroke="#ff9e9e"
            connectNulls
            strokeWidth={1.6}
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
