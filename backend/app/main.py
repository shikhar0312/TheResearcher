from fastapi import FastAPI

from .runs import router as runs_router

app = FastAPI(title="TheResearcher")
app.include_router(runs_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
