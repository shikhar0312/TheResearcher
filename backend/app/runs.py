from datetime import datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import text

from .database import engine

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
    with engine.begin() as db:
        row = db.execute(text("""
            INSERT INTO research_runs (id, owner_id, question, status)
            VALUES (:id, :owner, :question, 'created')
            RETURNING id, question, status, created_at
        """), {"id": uuid4(), "owner": LOCAL_OWNER, "question": request.question}).mappings().one()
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
