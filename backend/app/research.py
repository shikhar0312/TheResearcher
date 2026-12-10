import logging

from fastapi.concurrency import run_in_threadpool

from research_engine.workflow import build_graph

from .progress import record_event

logger = logging.getLogger(__name__)


async def run_research(run_id, question, providers):
    sequence = 1
    try:
        graph = build_graph(providers)
        async for update in graph.astream({"question": question}, stream_mode="updates", version="v1"):
            for stage, result in update.items():
                payload = {"message": f"{stage.capitalize()} step complete"}
                kind = "stage.completed"
                if stage == "writer":
                    payload["report"] = result["report"]
                    kind = "run.completed"
                await run_in_threadpool(record_event, run_id, sequence, stage, kind, payload)
                sequence += 1
    except Exception:
        logger.exception("Research workflow failed for run %s", run_id)
        await run_in_threadpool(record_event, run_id, sequence, "run", "run.failed",
                                {"message": "The research workflow could not finish."})
