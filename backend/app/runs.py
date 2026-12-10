from datetime import datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import text

from research_engine.limits import Limits
from research_engine.sample import QUESTION, SampleProviders

from .live import live_settings, traced_live_run
from .research import run_research
from .database import engine
from .progress import frames, scripted_progress

router = APIRouter(prefix="/api/runs", tags=["runs"])
LOCAL_OWNER = UUID("00000000-0000-0000-0000-000000000001")


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Run(BaseModel):
    id: UUID
    question: str
    status: str
    created_at: datetime


@router.post("", status_code=201)
def create_run(request: RunRequest) -> Run:
    return insert_run(request, "created")


@router.post("/scripted", status_code=201)
def create_scripted_run(request: RunRequest, tasks: BackgroundTasks) -> Run:
    run = insert_run(request, "scripted")
    tasks.add_task(scripted_progress, run.id)
    return run


@router.post("/sample", status_code=201)
def create_sample_run(tasks: BackgroundTasks) -> Run:
    run = insert_run(RunRequest(question=QUESTION), "researching")
    tasks.add_task(run_research, run.id, run.question, SampleProviders())
    return run


@router.post("/live", status_code=201)
def create_live_run(request: RunRequest, tasks: BackgroundTasks) -> Run:
    settings, rates = live_settings()
    run = insert_run(request, "researching")
    tasks.add_task(traced_live_run, run.id, run.question, settings, rates)
    return run


def reserve_daily_run(db, owner, limit):
    admitted = db.scalar(text("""
        INSERT INTO daily_research_usage (owner_id, day, runs)
        VALUES (:owner, (now() AT TIME ZONE 'UTC')::date, 1)
        ON CONFLICT (owner_id, day) DO UPDATE SET runs = daily_research_usage.runs + 1
        WHERE daily_research_usage.runs < :limit
        RETURNING runs
    """), {"owner": owner, "limit": limit})
    if admitted is None:
        raise HTTPException(429, detail=f"Daily research limit of {limit} runs reached. Resets at midnight UTC.")


def insert_run(request: RunRequest, status: str) -> Run:
    with engine.begin() as db:
        if status == "researching":
            reserve_daily_run(db, LOCAL_OWNER, Limits().daily_runs)
        row = db.execute(text("""
            INSERT INTO research_runs (id, owner_id, question, status)
            VALUES (:id, :owner, :question, :status)
            RETURNING id, question, status, created_at
        """), {"id": uuid4(), "owner": LOCAL_OWNER, "question": request.question, "status": status}).mappings().one()
        return Run.model_validate(row)


@router.get("/{run_id}")
def read_run(run_id: UUID) -> Run:
    with engine.connect() as db:
        row = db.execute(text("""
            SELECT id, question, status, created_at FROM research_runs
            WHERE id = :id AND owner_id = :owner
        """), {"id": run_id, "owner": LOCAL_OWNER}).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return Run.model_validate(row)


@router.get("/{run_id}/events", response_class=StreamingResponse)
def stream_events(
    run_id: UUID,
    after: Annotated[int, Query(ge=0, le=2147483647)] = 0,
    last_event_id: Annotated[int | None, Header(ge=0, le=2147483647)] = None,
):
    run = read_run(run_id)
    cursor = last_event_id if last_event_id is not None else after
    if run.status == "created":
        raise HTTPException(409, detail="This run has no progress stream")
    with engine.connect() as db:
        latest = db.execute(text("""
            SELECT sequence, event_type FROM run_events WHERE run_id = :id
            ORDER BY sequence DESC LIMIT 1
        """), {"id": run_id}).first()
    if cursor > (latest.sequence if latest else 0):
        raise HTTPException(400, detail="Event cursor is beyond the published stream")
    if latest and cursor == latest.sequence and latest.event_type in ("run.completed", "run.partial", "run.failed"):
        return Response(status_code=204)
    return StreamingResponse(frames(run_id, cursor), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
