from typing import Annotated, NotRequired

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class GraphState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    keyword: str
    newsapi_headlines: list[dict]
    gnews_headlines: list[dict]
    newsapi_error: NotRequired[str | None]
    gnews_error: NotRequired[str | None]
    suggested_questions: list[str]
    anchor_speech: str
    raw_data_summary: dict
