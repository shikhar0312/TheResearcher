import asyncio
import json
from uuid import UUID

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import text

from .database import engine

STAGES = ("planner", "researcher", "critic", "writer")


def interrupt_unfinished_runs():
    with engine.begin() as db:
        db.execute(text("""
            WITH interrupted AS (
                UPDATE research_runs SET status = 'failed'
                WHERE status IN ('scripted', 'researching') RETURNING id
            )
            INSERT INTO run_events (run_id, sequence, stage, event_type, payload)
            SELECT id, COALESCE((SELECT max(sequence) FROM run_events WHERE run_id = id), 0) + 1,
                   'run', 'run.failed', jsonb_build_object('message', 'API restarted during the run')
            FROM interrupted
        """))


def record_event(run_id: UUID, sequence: int, stage: str, kind: str, payload: dict):
    with engine.begin() as db:
        db.execute(text("""
            INSERT INTO run_events (run_id, sequence, stage, event_type, payload)
            VALUES (:run, :seq, :stage, :kind, CAST(:payload AS jsonb))
        """), {
            "run": run_id, "seq": sequence, "stage": stage,
            "kind": kind,
            "payload": json.dumps(payload),
        })
        if kind in ("run.completed", "run.partial", "run.failed"):
            db.execute(text("UPDATE research_runs SET status = :status WHERE id = :id"),
                       {"id": run_id, "status": kind.removeprefix("run.")})


async def scripted_progress(run_id: UUID):
    for seq, stage in enumerate(STAGES, start=1):
        await asyncio.sleep(1)
        kind = "run.completed" if seq == len(STAGES) else "stage.completed"
        await run_in_threadpool(record_event, run_id, seq, stage, kind, {"message": f"{stage.capitalize()} step complete"})


def read_events(run_id: UUID, after: int):
    with engine.connect() as db:
        return db.execute(text("""
            SELECT sequence, stage, event_type, payload FROM run_events
            WHERE run_id = :run AND sequence > :after ORDER BY sequence
        """), {"run": run_id, "after": after}).mappings().all()


async def frames(run_id: UUID, after: int):
    yield "retry: 750\n\n"
    while True:
        for row in await run_in_threadpool(read_events, run_id, after):
            after = row["sequence"]
            event = {"id": after, "run_id": str(run_id), "stage": row["stage"],
                     "type": row["event_type"], "payload": row["payload"]}
            yield f"id: {after}\ndata: {json.dumps(event)}\n\n"
            if row["event_type"] in ("run.completed", "run.partial", "run.failed"):
                return
        await asyncio.sleep(0.25)
