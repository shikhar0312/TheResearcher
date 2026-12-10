# TheResearcher

TheResearcher is a planned web application that turns a question into a cited research report. A planner divides the question into three to five parts. Researchers collect source material concurrently, a critic reviews the evidence, and a writer produces the report.

## Project structure

| Directory | Responsibility |
| --- | --- |
| `backend/app/` | FastAPI endpoints, user identity, quotas and progress streaming |
| `backend/research_engine/` | LangGraph workflow and separate planner, researcher, critic and writer modules |
| `frontend/` | Question form, live progress and cited report |
| `evals/` | Repeatable questions and measured results |
| `deploy/` | Container deployment configuration |

## Run locally

Use Python 3.12+ and Node.js 22.12+ with npm. From the repository root, start FastAPI in one terminal.

```sh
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start React in another terminal from the repository root.

```sh
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173 and look for **Connected** under **Local research API**. Use **Check connection** to repeat the request. The current chapter requires no database or provider keys.
