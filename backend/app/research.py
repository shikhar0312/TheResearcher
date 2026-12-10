import logging

from fastapi.concurrency import run_in_threadpool

from research_engine.agents.writer import render_report
from research_engine.limits import BudgetedProviders, BudgetExceeded, Limits, ProviderFailure
from research_engine.workflow import build_graph

from .progress import record_event

logger = logging.getLogger(__name__)


async def run_research(run_id, question, providers, limits=Limits()):
    sequence = 1
    guarded = BudgetedProviders(providers, limits)
    issues = []
    approved = []
    sources = {}
    stage = "planner"
    report = None
    try:
        graph = build_graph(guarded, limits.step_seconds)
        async for update in graph.astream({"question": question}, stream_mode="updates", version="v1"):
            for stage, result in update.items():
                if stage == "researcher":
                    for bundle in result["bundles"]:
                        sources.update(bundle["sources"])
                    issues.extend(f"{b['question']} {b['issue']}" for b in result["bundles"] if "issue" in b)
                elif stage == "critic":
                    approved = result["approved"]
                elif stage == "writer":
                    report = result["report"]
                    break
                await run_in_threadpool(record_event, run_id, sequence, stage, "stage.completed",
                                        {"message": f"{stage.capitalize()} step complete"})
                sequence += 1
    except (BudgetExceeded, ProviderFailure, TimeoutError) as error:
        issues.append(str(error))
    except Exception:
        logger.exception("Research workflow failed for run %s", run_id)
        issues.append("The workflow could not finish processing the evidence.")

    if report is None and approved:
        report = render_report(approved, [list(range(len(approved)))])
    if issues and report is None and sources:
        report = {"paragraphs": [], "sources": sources}
    if issues:
        kind = "run.partial" if report and report["sources"] else "run.failed"
        message = " ".join(dict.fromkeys(issues))
        stage = "run"
    else:
        kind, message = "run.completed", "Writer step complete"
    payload = {"message": message, "usage": {"search_attempts": guarded.searches, "reserved_tokens": guarded.tokens}}
    if report is not None:
        payload["report"] = report
    await run_in_threadpool(record_event, run_id, sequence, stage, kind, payload)
