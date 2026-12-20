# Planova — Intelligent Goal Planning & Adaptive Scheduling Platform

Planova helps users turn natural-language goals into structured milestones, dependency-aware tasks, and mathematically optimized schedules using Google OR-Tools CP-SAT—then adapts the schedule as real-world progress unfolds.

## Tech Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Recharts, Lucide React, FullCalendar
- **Backend:** Python, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL, Pytest
- **AI & Optimization:** Replaceable LLM Provider (structured JSON + Pydantic), NetworkX (DAG validation), Google OR-Tools (CP-SAT solver)

## Local Setup

### 1. Environment Variables
```bash
cp .env.example .env
```

### 2. Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Database migrations (PostgreSQL)
Schema changes are managed with Alembic (`backend/alembic/versions/`). Run from `backend/`:
```bash
alembic upgrade head   # create / update the schema
alembic current        # show the applied revision
```
- **New, empty database:** `alembic upgrade head` is all you need.
- **Database that already has Planova tables but no `alembic_version` table** (created before migrations existed): do not run `upgrade` blindly. Compare it with `0001_baseline`, then run `alembic stamp 0001_baseline` followed by `alembic upgrade head`.
- Migration `0002_phase8_tasks` inspects existing `tasks` rows first. If any row would violate the new constraints it aborts, **changes nothing**, and lists the offending rows so you can fix them deliberately.

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

### 4. Tests
```bash
cd backend
pytest
```
By default the backend suite runs on in-memory SQLite. To run the same suite, plus the PostgreSQL-only migration tests, against PostgreSQL, point it at a **dedicated test database**:
```bash
# PowerShell: $env:TEST_DATABASE_URL = "postgresql+psycopg://user:password@localhost:5432/planova_test"
export TEST_DATABASE_URL="postgresql+psycopg://user:password@localhost:5432/planova_test"
pytest
```
> The suite creates and **drops every table** in `TEST_DATABASE_URL`. The database name must contain `test`; otherwise pytest refuses to run. Never point it at your development database.

## Task API

All endpoints are under `/api/v1`, require a Bearer token, and only expose the caller's own data
(unknown id: `404`, someone else's: `403`). Interactive docs: `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/goals/{goal_id}/tasks` | Create a task. `milestone_id` is optional; omit it (or send `null`) for an unassigned task |
| `GET` | `/goals/{goal_id}/tasks` | List tasks with dependency info and progress. Filters: `milestone_id`, `unassigned=true`, `status` |
| `GET` / `PATCH` / `DELETE` | `/tasks/{task_id}` | Read, update, delete. `PATCH {"milestone_id": null}` unassigns; moving stays within the same goal |
| `POST` | `/tasks/{task_id}/dependencies` | Body `{"predecessor_task_id": ...}`: the task now depends on the predecessor |
| `DELETE` | `/tasks/{task_id}/dependencies/{predecessor_task_id}` | Remove that dependency |

Task statuses are `not_started`, `in_progress`, `completed`, `cancelled`. "Blocked" is not a status:
`is_blocked` is true while any predecessor is neither completed nor cancelled. Progress ignores cancelled tasks.

Business rules are reported as `409` with a machine-readable `code` and, where useful, `details`:

| `code` | Meaning |
|---|---|
| `task_blocked` | Cannot complete a task while predecessors are unfinished (`details.blocking_tasks`) |
| `task_has_completed_successors` | Cannot reopen a task that completed tasks depend on (`details.completed_successors`) |
| `dependency_cycle` | The dependency would create a cycle (`details.cycle`) |
| `dependency_exists` | The dependency is already present |
| `successor_already_completed` | A completed task cannot gain an unfinished predecessor |

Dependency changes and status changes are serialized per goal with a `SELECT ... FOR UPDATE` lock on the goal
row (lock order: goal, then dependencies, then tasks), so concurrent requests cannot create a cycle or leave a
completed task with unfinished prerequisites. This protection exists on PostgreSQL; it is verified by the
PostgreSQL-only tests in `tests/integration/test_task_concurrency.py`.
