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

The rebuild is in architecture review. Implementation directories will appear as their chapters begin.
