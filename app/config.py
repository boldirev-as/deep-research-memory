"""Конфигурация стенда из переменных окружения."""

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


@lru_cache
def get_settings() -> "Settings":
    return Settings()


class Settings:
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    mongo_uri: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    mongo_db: str = os.getenv("MONGO_DB", "agent_memory")

    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str | None = os.getenv("OPENAI_BASE_URL") or None

    research_model: str = os.getenv("RESEARCH_MODEL", "openai:gpt-4o-mini")
    summarization_model: str = os.getenv("SUMMARIZATION_MODEL", "openai:gpt-4o-mini")
    compression_model: str = os.getenv("COMPRESSION_MODEL", "openai:gpt-4o-mini")
    final_report_model: str = os.getenv("FINAL_REPORT_MODEL", "openai:gpt-4o-mini")

    working_memory_ttl: int = int(os.getenv("WORKING_MEMORY_TTL", "86400"))

    max_dialog_sessions: int = int(os.getenv("MAX_DIALOG_SESSIONS", "5"))
    max_episodic_memories: int = int(os.getenv("MAX_EPISODIC_MEMORIES", "10"))
    max_semantic_memories: int = int(os.getenv("MAX_SEMANTIC_MEMORIES", "20"))
