# CodePulse AI

CodePulse AI is a LeetCode profile analyzer and AI-powered DSA preparation assistant. It fetches public LeetCode statistics and stores timestamped snapshots in MySQL for historical progress tracking.

## Technology stack

- **Backend:** Python, FastAPI, Uvicorn, Pydantic Settings
- **Frontend:** React, Vite, JavaScript, Tailwind CSS 3
- **Database foundation:** MySQL, SQLAlchemy, PyMySQL
- **HTTP clients:** HTTPX and the official Google GenAI Python SDK

## Project structure

```text
backend/
  app/
    api/         API routes
    core/        Application configuration
    database/   SQLAlchemy engine, session factory, and model base
    schemas/    Pydantic schemas
    services/   Service layer
    main.py     FastAPI application
  tests/
  requirements.txt
  .env.example
frontend/
  src/
    components/
    pages/
    services/
    App.jsx
    index.css
    main.jsx
  index.html
  package.json
  vite.config.js
  tailwind.config.js
  postcss.config.js
PROJECT_STATUS.md
```

## Backend setup (Windows PowerShell)

Prerequisites: Python 3.10 or newer, MySQL Server 8 or newer with its command-line client, and a Google AI Studio API key if you want to generate study plans. MySQL is not contacted during FastAPI startup, but profile analysis and study-plan generation require a reachable MySQL database to save snapshots.

From the project root, create and activate the backend environment, install dependencies, and copy the example environment file:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

### Configure MySQL

Start the MySQL Windows service (often named `MySQL80`) and connect as an administrator in a separate PowerShell terminal:

```powershell
mysql -u root -p
```

Create the application database and a local user in the MySQL prompt. Replace the example password with a private local password:

```sql
CREATE DATABASE codepulse_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
CREATE USER 'codepulse_user'@'localhost' IDENTIFIED BY 'replace_with_a_local_password';
GRANT ALL PRIVILEGES ON codepulse_ai.* TO 'codepulse_user'@'localhost';
```

In `backend\.env`, set `MYSQL_HOST=localhost`, `MYSQL_PORT=3306`, `MYSQL_USER=codepulse_user`, `MYSQL_PASSWORD` to the password you chose, and `MYSQL_DATABASE=codepulse_ai`. Set `GEMINI_API_KEY` to your Google AI Studio key and `GEMINI_MODEL` to the model you want (default `gemini-2.5-flash`); keep the real key only in this local file. `GEMINI_TIMEOUT_SECONDS` defaults to 45.

With the backend virtual environment activated and the current directory still set to `backend`, initialize the tables and start FastAPI:

```powershell
python -m app.database.init_db
uvicorn app.main:app --reload
```

The initialization command runs SQLAlchemy `Base.metadata.create_all`; it does not create the MySQL database and is not run at application startup. The database must exist first. FastAPI is available at `http://localhost:8000`, interactive documentation at `http://localhost:8000/docs`, and health check at `http://localhost:8000/api/health`. If MySQL is unavailable, the application still starts, while database-backed requests return a clear `503` response.

## LeetCode public profile integration

The dashboard accepts a public LeetCode username and requests its profile from the backend. The backend makes one asynchronous HTTPX request to LeetCode's public GraphQL endpoint (`https://leetcode.com/graphql/`) per analysis; it does not scrape pages, authenticate, or access private data.

```text
GET /api/leetcode/profile/{username}
```

The response contains the returned username, optional public ranking and reputation, accepted problems solved in total and by difficulty, total submissions, and an acceptance rate when both accepted and total submission counts are available. Unavailable statistics are `null`; acceptance rate is derived from accepted submission events divided by all submission events.

The same GraphQL request also asks for public `matchedUser.tagProblemCounts` in LeetCode's `fundamental`, `intermediate`, and `advanced` groups. These are returned as basic/intermediate/advanced topics with their actual slug and solved count. Topic data may be absent; in that case analytics marks topic analysis unavailable. LeetCode returns tags with overlapping problem membership, so topic counts and shares must not be summed into a unique problem count.

Example successful response (values are an example of the public API response and can change):

```json
{
  "username": "LeetCode",
  "profile": {
    "username": "LeetCode",
    "ranking": 2952648,
    "reputation": 80692.0
  },
  "total_solved": 47,
  "difficulty": {
    "easy": 13,
    "medium": 23,
    "hard": 11
  },
  "total_submissions": 151,
  "acceptance_rate": 58.94
}
```

Invalid usernames receive `422`, profiles that LeetCode does not return receive `404`, upstream rate limits receive `429`, request timeouts receive `504`, and unexpected or unavailable upstream responses receive `502`. The UI displays these errors and indicates missing statistics rather than inventing values. LeetCode's public GraphQL API is undocumented and may omit fields, change its response shape, or apply rate limits; requests are bounded by a 10-second timeout and are not retried.

Each successful analysis is saved as a new row in `profile_snapshots`. Missing statistics are stored as SQL `NULL`. If persistence fails, the analysis returns `503` and does not claim the snapshot was saved.

Historical endpoints:

```text
GET /api/leetcode/history/{username}?limit=20&offset=0
GET /api/leetcode/history/{username}/progress?limit=100
GET /api/leetcode/history/{username}/latest
```

The history endpoint returns the total saved analysis count and a page of snapshots ordered newest first (maximum page size 100). Progress returns up to the latest 100 snapshots in chronological order for charting, including analysis time and total/easy/medium/hard solved counts. Latest returns the newest snapshot or `404` when no history exists. History and progress may return empty collections when a username has not yet been analyzed. Snapshot fields with unavailable upstream values are `null`.

## DSA analytics and OA readiness

```text
GET /api/leetcode/analytics/{username}
```

This endpoint fetches the current public profile and topics, saves a snapshot, then returns the profile and explainable DSA analysis. Its analytics include difficulty percentages and target progress, an assessment of the returned difficulty distribution, actual per-topic solved counts/mastery/classifications, the three weakest returned topics, benchmark topic coverage, and a readiness score breakdown. Topic analysis is explicitly unavailable when LeetCode does not return topic data; unreturned topics are not emitted as zero-count topic records.

Readiness is a deterministic CodePulse AI preparation heuristic:

- **Problem-solving progress (25 points):** total solved divided by the 300-problem target, capped at 100%.
- **Difficulty balance (30 points):** average progress against the Easy 75, Medium 175, and Hard 50 targets for available counts.
- **Topic coverage (25 points):** distinct benchmark topics with returned positive solved-count evidence divided by the 15-topic benchmark.
- **Recent consistency (20 points):** the share of solved-count increases between up to five distinct analysis dates in the preceding 90 days. At least two such dates are needed. It measures snapshot-to-snapshot growth, not daily practice.

When a component lacks enough data, it is marked unavailable and its weight is proportionally redistributed across available components. If no component can be scored, the overall score and classification are unavailable. CodePulse categories are **Beginner (0–39)**, **Service-Ready (40–69)**, and **Product/GCC Preparation (70–100)**; they are internal preparation categories, not official company standards. These benchmarks are illustrative, not verified hiring requirements, and the score is not a scientifically validated placement prediction. Acceptance rate is not used to infer topic mastery or weakness.

Defaults and cutoffs are centralized in `backend/app/core/config.py`. The initial per-topic mastery target is 10 solved problems; the 15 coverage topics are Arrays, Strings, Hashing, Two Pointers, Sliding Window, Binary Search, Linked Lists, Stack, Queue, Trees, Heap, Graphs, Backtracking, Greedy, and Dynamic Programming. The topic target, benchmark topic list, score weights, recent-history window, and classification/mastery cutoffs can be adjusted there.

## Gemini-powered 7-day study plan

The backend uses the official Google GenAI Python SDK. Create or edit `backend\.env` and set `GEMINI_API_KEY` to a key from Google AI Studio. The key stays on the backend and is never sent to the React application. `GEMINI_MODEL` selects the model (default `gemini-2.5-flash`), and `GEMINI_TIMEOUT_SECONDS` sets the request timeout (default 45 seconds, allowed range 1–180). Restart Uvicorn after changing these values.

After analyzing a public profile, select **Generate study plan** to request a personalized week:

```text
POST /api/leetcode/study-plan/{username}
```

The endpoint fetches and saves the current public profile snapshot, reuses the existing DSA analytics and recent saved progress, and sends only relevant solved-count, topic, readiness, and history fields to Gemini. It does not send credentials, ranking, reputation, acceptance rate, or store AI prompts/plans. The response contains `username`, `topic_selection_explanation`, `data_basis_note`, `disclaimer`, and exactly seven ordered `days`. Each day includes its focus topic, objectives, 2–3 practice targets, suggested difficulty, and estimated study minutes. Suggested tasks are not assertions that a problem has been solved. If LeetCode topic data is unavailable, the response says so and the plan uses available profile, difficulty, readiness, and saved progress data instead.

Abbreviated response shape (the actual response contains all seven ordered days):

```json
{
  "username": "example_user",
  "topic_selection_explanation": "Focuses revision on the weakest returned topics while maintaining balanced practice.",
  "data_basis_note": "This plan uses the available LeetCode topic and difficulty statistics, readiness breakdown, and saved progress history.",
  "disclaimer": "This is an AI-generated study suggestion based on returned public data, not a placement prediction or guarantee.",
  "days": [
    {
      "day_number": 1,
      "focus_topic": "Dynamic Programming",
      "objectives": ["Review core recurrence patterns."],
      "tasks": ["Trace a recurrence by hand.", "Solve two practice problems."],
      "suggested_difficulty": "Medium",
      "estimated_study_minutes": 75
    }
  ]
}
```

The actual response always contains all seven days. Missing Gemini configuration returns `503`; provider rate limiting returns `429`; provider timeouts return `504`; provider or malformed-output errors return a safe `502`/`503` message. LeetCode and database failures retain their existing error behavior. Automated tests mock Gemini and do not make provider requests.

## Analytics dashboard

The responsive React dashboard presents the analyzed username, returned solved counts, optional acceptance rate and ranking, readiness score/category, and saved analysis date. Recharts visualizes the returned difficulty counts, per-topic counts, and actual historical snapshots; readiness components and topic mastery use the analytics API values. Topic classifications and weakness reasons are also displayed, with an explicit note that LeetCode topic tags overlap. When an endpoint has no data, the relevant panel explains that it is unavailable instead of filling charts with sample values. The sidebar/top navigation links to overview, difficulty/readiness, topic performance, history, and the AI study plan.

Run backend tests from the `backend` directory:

```powershell
python -m pytest
```

## Frontend setup (Windows PowerShell)

Install Node.js 22.12 or newer. In a second terminal, from the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite (normally `http://localhost:5173`). The Analyze Profile form looks up public profile statistics through the running backend.

To verify a production bundle:

```powershell
npm run build
```
