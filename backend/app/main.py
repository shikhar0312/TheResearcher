from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool

from .progress import interrupt_unfinished_scripts
from .runs import router as runs_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # The local host has one API process, which owns all scripted producers.
    await run_in_threadpool(interrupt_unfinished_scripts)
    yield


app = FastAPI(title="TheResearcher", lifespan=lifespan)
app.include_router(runs_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
