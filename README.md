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
