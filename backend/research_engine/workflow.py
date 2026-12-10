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


def build_graph(providers: Providers):
    async def planner(state):
        return {"questions": await plan(state["question"], providers)}

    async def researcher(state):
        return {"bundles": await research(state["questions"], providers)}

    async def critic(state):
        return {"approved": await review(state["bundles"], providers)}

    async def writer(state):
        return {"report": await write(state["question"], state["approved"], providers)}

    graph = StateGraph(State)
    graph.add_sequence([planner, researcher, critic, writer])
    graph.add_edge(START, "planner")
    graph.add_edge("writer", END)
    return graph.compile()
