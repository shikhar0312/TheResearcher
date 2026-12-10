import asyncio
from functools import wraps
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .agents.critic import review
from .agents.planner import plan
from .agents.researcher import research
from .agents.writer import write
from .providers import Providers


class State(TypedDict, total=False):
    question: str
    questions: list[str]
    bundles: list[dict]
    approved: list[dict]
    report: dict


def build_graph(providers: Providers, step_seconds=35):
    def deadline(node):
        @wraps(node)
        async def bounded(state):
            try:
                async with asyncio.timeout(step_seconds):
                    return await node(state)
            except TimeoutError as error:
                raise TimeoutError(f"{node.__name__.capitalize()} exceeded the step deadline.") from error
        return bounded

    async def planner(state):
        return {"questions": await plan(state["question"], providers)}

    async def researcher(state):
        return {"bundles": await research(state["questions"], providers)}

    async def critic(state):
        return {"approved": await review(state["bundles"], providers)}

    async def writer(state):
        return {"report": await write(state["question"], state["approved"], providers)}

    graph = StateGraph(State)
    graph.add_sequence([deadline(node) for node in (planner, researcher, critic, writer)])
    graph.add_edge(START, "planner")
    graph.add_edge("writer", END)
    return graph.compile()
