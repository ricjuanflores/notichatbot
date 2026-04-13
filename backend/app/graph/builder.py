from functools import lru_cache

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.graph.nodes import (
    anchor_node,
    gnews_node,
    newsapi_node,
    producer_node,
    route_parallel,
    suggestions_node,
)
from app.graph.state import GraphState


def _build() -> StateGraph:
    g = StateGraph(GraphState)
    g.add_node("producer", producer_node)
    g.add_node("newsapi", newsapi_node)
    g.add_node("gnews", gnews_node)
    g.add_node("suggestions", suggestions_node)
    g.add_node("anchor", anchor_node)

    g.add_edge(START, "producer")
    g.add_conditional_edges("producer", route_parallel, ["newsapi", "gnews", "suggestions"])
    g.add_edge("newsapi", "anchor")
    g.add_edge("gnews", "anchor")
    g.add_edge("suggestions", "anchor")
    g.add_edge("anchor", END)
    return g


@lru_cache
def get_compiled_graph():
    return _build().compile(checkpointer=MemorySaver())
