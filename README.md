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

Use Docker Compose, uv and Node.js 22.12+ with npm. From the repository root, create a local database password once, then start PostgreSQL. The named Docker volume retains data between restarts.

```sh
test -e .env || (umask 077 && echo "POSTGRES_PASSWORD=$(openssl rand -hex 32)" > .env)
docker compose up -d --wait db
```

From the repository root, sync the backend with its committed lockfile, apply migrations and start FastAPI. uv manages Python 3.12 and the virtual environment.

```sh
cd backend
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start React in another terminal from the repository root.

```sh
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173 and look for **Connected** under **Local research API**. Use **Check connection** to repeat the request. The health check reports API availability. To check database persistence, open http://127.0.0.1:8000/docs and execute **POST /api/runs** with a question. Copy the returned ID, restart FastAPI, then execute **GET /api/runs/{run_id}**. The same question and creation time should appear. Each run belongs to a server-assigned local development user.

## Try live progress

Open http://127.0.0.1:5173, enter a question, and select **Preview progress**. Disconnect after the planner appears, wait a few seconds, and reconnect. The remaining stages appear in order. This local demonstration uses a single API process and scripted stages. Each event is saved in PostgreSQL before delivery.

API clients create the demo with `POST /api/runs/scripted` and subscribe to `GET /api/runs/{run_id}/events`. SSE frames use per-run numeric IDs. Reconnect with the last received ID in `Last-Event-ID`. An interrupted script produces a failure event on API restart.

## Try a cited report

Choose **Run library sample** on the local web page. The question and three fictional source passages are fixed so the result is reproducible. The LangGraph planner, concurrent researchers, critic and writer run locally using deterministic provider responses. Open a numbered citation to inspect its passage. The researcher proposes that membership doubled; the critic excludes that claim because the supplied passages do not support it.

The same graph accepts the Gemini and Tavily HTTP adapters in `backend/research_engine/providers.py`. The React sample controls use local fixtures. The opt-in live API uses the same graph with provider tracing and budget enforcement. Run the provider-contract and evidence tests from `backend/` with `uv run --locked python -m unittest discover -s tests`.

## Local research limits

The local sample allows 3 research runs per development user per UTC day. Each run has 5 search attempts and a 24,000-token reservation budget. Scripted progress demos and saved questions do not call providers or consume research admissions.

Before each model attempt, the backend reserves input tokens plus a 1,024-token output allowance. The sample uses synthetic input counts. The Gemini adapter requests a model-specific input count and sends the output cap with the generation request. Reservations include unsuccessful attempts and measure reserved capacity, not actual billed usage.

Transient failures allow two retries with backoff, an eight-second attempt timeout and a 35-second deadline per stage. A partial report identifies the problem and preserves available evidence. The daily counter and run creation commit together in PostgreSQL. These values are local test defaults pending approval for live use.

## Trace a live run

The local library sample uses fixtures. For a real trace, configure the following in the ignored root `.env` after rotating any previously exposed credentials and approving the live limits. The live endpoint uses the same daily quota and per-run reservations as the sample.

| Setting | Value |
| --- | --- |
| `LANGSMITH_PROJECT`, `LANGSMITH_API_KEY` | Destination LangSmith project and its workspace API key |
| `GEMINI_MODEL`, `GEMINI_API_KEY` | Available Gemini model ID (without the `models/` prefix) and key |
| `TAVILY_API_KEY` | Tavily search key |
| `GEMINI_INPUT_USD_PER_MILLION`, `GEMINI_OUTPUT_USD_PER_MILLION` | Applicable USD rates per million input and output tokens for the selected model and tier |
| `TAVILY_USD_PER_CREDIT` | Applicable USD per search credit |
| `RESEARCH_LIVE_ENABLED` | Set to `true` to enable external calls and send questions, prompts, source passages and model outputs to the configured LangSmith workspace |

Paste a question into the web app and select **Research question** to stream progress and read the cited report. API clients can also submit to **POST /api/runs/live**. Find the run by its question in the LangSmith project. Open its four agent spans to inspect timings and each nested provider attempt. Compare the summed Gemini token counts with `usage.provider.total_tokens` in the terminal SSE event. The estimate includes output and reasoning tokens and Tavily credits at the configured rates. Missing provider receipts leave the cost unknown. Reserved budget is reported separately.
