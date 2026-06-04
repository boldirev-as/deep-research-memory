"""Streamlit UI для стенда Deep Research + память."""

import asyncio
import logging
import uuid
from concurrent.futures import ThreadPoolExecutor

import streamlit as st
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.runner import run_research
from app.config import get_settings
from app.memory.store import MemoryStore
from app.orchestrator.graph import finalize_session

st.set_page_config(page_title="Стенд памяти агента", layout="wide")
st.title("Deep Research + многоуровневая память")

settings = get_settings()
logger = logging.getLogger(__name__)


async def _run_research_with_timeout(user_id: str, session_id: str, query: str) -> dict:
    return await asyncio.wait_for(
        run_research(user_id, session_id, query),
        timeout=120,
    )


async def _quick_research(user_id: str, session_id: str, query: str) -> dict:
    store = MemoryStore()
    memory_context = store.build_context(user_id, session_id)
    kwargs = {
        "api_key": settings.openai_api_key,
        "max_tokens": min(settings.final_report_model_max_tokens, 1024),
    }
    if settings.openai_base_url:
        kwargs["base_url"] = settings.openai_base_url
    model = init_chat_model(settings.final_report_model, **kwargs)
    system = (
        "Ты исследовательский ассистент. Дай полезный, структурированный ответ на русском. "
        "Если вопрос требует фактов, явно отделяй уверенные выводы от предположений."
    )
    if memory_context:
        system += "\n\nКонтекст памяти:\n" + memory_context[:3000]
    resp = await asyncio.wait_for(
        model.ainvoke([SystemMessage(content=system), HumanMessage(content=query)]),
        timeout=75,
    )
    report = str(resp.content or "").strip()
    if not report:
        raise RuntimeError("Модель вернула пустой ответ.")
    store.append_turn(user_id, session_id, query, report)
    return {"final_report": report}


def _short_error(exc: Exception) -> str:
    text = str(exc) or exc.__class__.__name__
    return text[:1200]


@st.cache_resource
def _research_runtime() -> dict:
    return {"executor": ThreadPoolExecutor(max_workers=1), "jobs": {}}


def _research_job(user_id: str, session_id: str, query: str) -> dict:
    try:
        result = asyncio.run(_quick_research(user_id, session_id, query))
        report = (result.get("final_report") or "").strip()
        if not report:
            report = "Исследование завершилось без текста отчета. Попробуй переформулировать запрос короче."
        return {"ok": True, "report": report}
    except TimeoutError:
        logger.exception("Research timed out")
        return {"ok": False, "error": "Исследование не уложилось в 75 секунд. Интерфейс живой; попробуй запрос короче."}
    except Exception as exc:
        logger.exception("Research failed")
        return {"ok": False, "error": _short_error(exc)}

with st.sidebar:
    st.header("Сессия")
    user_id = st.text_input("user_id", value=st.session_state.get("user_id", "student-1"))
    session_id = st.text_input(
        "session_id",
        value=st.session_state.get("session_id", str(uuid.uuid4())[:8]),
    )
    if st.button("Новая сессия"):
        st.session_state["session_id"] = str(uuid.uuid4())[:8]
        st.rerun()

    st.session_state["user_id"] = user_id
    st.session_state["session_id"] = session_id

    st.divider()
    st.caption("Mongo: " + settings.mongo_uri)
    st.caption("Redis: " + settings.redis_url)

col_chat, col_mem = st.columns([2, 1])

with col_chat:
    query = st.text_area(
        "Тема исследования",
        placeholder="Например: лучшие практики JWT-аутентификации в API",
        height=100,
    )
    runtime = _research_runtime()
    jobs = runtime["jobs"]
    current_job_id = st.session_state.get("research_job_id")
    current_job = jobs.get(current_job_id) if current_job_id else None
    job_running = bool(current_job and not current_job.done())

    if st.button("Запустить исследование", type="primary", disabled=job_running) and query.strip():
        st.session_state.pop("last_error", None)
        st.session_state.pop("last_report", None)
        job_id = str(uuid.uuid4())
        jobs[job_id] = runtime["executor"].submit(_research_job, user_id, session_id, query.strip())
        st.session_state["research_job_id"] = job_id
        st.info("Исследование запущено в фоне. Интерфейс можно обновлять, страница больше не должна белеть.")
        st.rerun()

    current_job_id = st.session_state.get("research_job_id")
    current_job = jobs.get(current_job_id) if current_job_id else None
    if current_job:
        if current_job.done():
            outcome = current_job.result()
            jobs.pop(current_job_id, None)
            st.session_state.pop("research_job_id", None)
            if outcome.get("ok"):
                st.session_state["last_report"] = outcome["report"]
                st.success("Исследование завершено.")
            else:
                st.session_state["last_error"] = outcome.get("error", "Неизвестная ошибка исследования.")
        else:
            st.info("Исследование ещё выполняется в фоне.")
            if st.button("Обновить статус"):
                st.rerun()

    if st.button("Завершить сессию → оркестратор"):
        with st.spinner("Оркестратор памяти…"):
            try:
                state = asyncio.run(asyncio.wait_for(finalize_session(user_id, session_id), timeout=90))
                st.session_state["orchestrator_result"] = state
                st.success("Сессия финализирована: эпизоды и факты сохранены.")
            except Exception as e:
                logger.exception("Orchestrator failed")
                st.session_state["last_error"] = _short_error(e)

    if err := st.session_state.get("last_error"):
        st.error(err)

    if report := st.session_state.get("last_report"):
        st.subheader("Отчёт")
        st.markdown(report)

with col_mem:
    st.subheader("Память")
    store = MemoryStore()
    try:
        wm = store.get_working(user_id, session_id)
        with st.expander("Рабочая (Redis)", expanded=True):
            st.write(f"Сообщений: {len(wm.messages)}")
            if wm.summary:
                st.info(wm.summary)
            for m in wm.messages[-5:]:
                st.text(f"[{m.role}] {m.content[:200]}…")

        with st.expander("Диалоговая (Mongo)"):
            for d in store.mongo.dialog.list_for_user(user_id, limit=3, trusted_only=False):
                st.text(f"{d.session_id}: {len(d.messages)} сообщ.")

        with st.expander("Эпизодическая (Mongo)"):
            for ep in store.mongo.episodic.list_for_user(user_id, limit=5, trusted_only=False):
                st.text(ep.summary[:300])

        with st.expander("Семантическая (Mongo)"):
            for s in store.mongo.semantic.list_for_context(user_id, limit=10, trusted_only=False):
                st.text(f"({s.scope}) {s.fact[:300]}")
    except Exception as e:
        st.warning(f"Хранилища недоступны: {e}")
