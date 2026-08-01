from langgraph.graph import END, START, StateGraph

from src.orchestrator_langgraph.nodes import aggregate_node, docs_node, quality_node, security_node, tests_node
from src.orchestrator_langgraph.state import ReviewState


def build_graph() -> StateGraph:
    # Fixed fan-out of exactly 4 known specialists -- plain parallel edges
    # from START, deliberately NOT the Send() API. Send is for a variable,
    # runtime-decided branch count (see docs/adr/ADR-008); ours is always
    # exactly 4, so static edges are the right tool. LangGraph still runs
    # them concurrently, since none of the 4 depend on each other -- the
    # aggregate node's four incoming edges are what create the join.
    builder = StateGraph(ReviewState)
    builder.add_node("security", security_node)
    builder.add_node("quality", quality_node)
    builder.add_node("tests", tests_node)
    builder.add_node("docs", docs_node)
    builder.add_node("aggregate", aggregate_node)

    for specialist in ("security", "quality", "tests", "docs"):
        builder.add_edge(START, specialist)
        builder.add_edge(specialist, "aggregate")

    builder.add_edge("aggregate", END)
    return builder
