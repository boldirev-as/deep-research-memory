"""Streamlit UI для стенда Deep Research + память."""

import asyncio
import uuid

import streamlit as st

from app.agent.runner import run_research
from app.config import get_settings
from app.memory.store import MemoryStore
from app.orchestrator.graph import finalize_session

st.set_page_config(page_title="Стенд памяти агента", layout="wide")
st.title("Deep Research + многоуровневая память")

settings = get_settings()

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
    if st.button("Запустить исследование", type="primary") and query.strip():
        with st.spinner("Исследование… (может занять несколько минут)"):
            try:
                result = asyncio.run(
                    run_research(user_id, session_id, query.strip())
                )
                st.session_state["last_report"] = result["final_report"]
            except Exception as e:
                st.error(f"Ошибка: {e}")

    if st.button("Завершить сессию → оркестратор"):
        with st.spinner("Оркестратор памяти…"):
            try:
                state = asyncio.run(finalize_session(user_id, session_id))
                st.session_state["orchestrator_result"] = state
                st.success("Сессия финализирована: эпизоды и факты сохранены.")
            except Exception as e:
                st.error(f"Ошибка: {e}")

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
