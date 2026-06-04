"""Обёртка Deep Research + многоуровневая память."""

import os
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from app.research.configuration import Configuration, SearchAPI
from app.research.deep_researcher import deep_researcher
from app.config import get_settings
from app.memory.store import MemoryStore


def _apply_openai_env() -> None:
    settings = get_settings()
    if settings.openai_api_key:
        os.environ["OPENAI_API_KEY"] = settings.openai_api_key
    if settings.openai_base_url:
        os.environ["OPENAI_BASE_URL"] = settings.openai_base_url


def build_runnable_config() -> RunnableConfig:
    settings = get_settings()
    configurable = Configuration(
        allow_clarification=False,
        max_concurrent_research_units=settings.max_concurrent_research_units,
        search_api=SearchAPI.DUCKDUCKGO,
        research_model=settings.research_model,
        summarization_model=settings.summarization_model,
        compression_model=settings.compression_model,
        final_report_model=settings.final_report_model,
        research_model_max_tokens=settings.research_model_max_tokens,
        summarization_model_max_tokens=settings.summarization_model_max_tokens,
        compression_model_max_tokens=settings.compression_model_max_tokens,
        final_report_model_max_tokens=settings.final_report_model_max_tokens,
        max_researcher_iterations=settings.max_researcher_iterations,
        max_react_tool_calls=settings.max_react_tool_calls,
    )
    return {"configurable": configurable.model_dump()}


async def run_research(
    user_id: str,
    session_id: str,
    query: str,
) -> dict[str, Any]:
    """Запустить исследование с подгрузкой памяти и записью хода."""
    _apply_openai_env()
    store = MemoryStore()
    memory_context = store.build_context(user_id, session_id)

    messages = []
    if memory_context:
        messages.append(SystemMessage(content=memory_context))
    messages.append(HumanMessage(content=query))

    config = build_runnable_config()
    result = await deep_researcher.ainvoke({"messages": messages}, config=config)

    report = result.get("final_report") or ""
    if not report:
        msgs = result.get("messages", [])
        for m in reversed(msgs):
            if hasattr(m, "content") and m.content:
                report = str(m.content)
                break

    store.append_turn(user_id, session_id, query, report)

    return {
        "final_report": report,
        "messages": result.get("messages", []),
        "raw": result,
    }
