"""Долговременная память в MongoDB."""

from datetime import datetime
from typing import Any

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.collection import Collection

from app.config import get_settings
from app.memory.models import DialogSession, EpisodicMemory, MessageTurn, SemanticMemory


class MongoMemoryStore:
    def __init__(self, client: MongoClient | None = None):
        settings = get_settings()
        self._client = client or MongoClient(settings.mongo_uri)
        self._db = self._client[settings.mongo_db]
        self._ensure_indexes()

    def _ensure_indexes(self) -> None:
        self.dialog.col.create_index([("user_id", ASCENDING), ("ended_at", DESCENDING)])
        self.episodic.col.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        self.semantic.col.create_index([("scope", ASCENDING), ("user_id", ASCENDING)])

    @property
    def dialog(self) -> "DialogRepo":
        return DialogRepo(self._db["dialog_sessions"])

    @property
    def episodic(self) -> "EpisodicRepo":
        return EpisodicRepo(self._db["episodic_memories"])

    @property
    def semantic(self) -> "SemanticRepo":
        return SemanticRepo(self._db["semantic_memories"])


class DialogRepo:
    def __init__(self, col: Collection):
        self.col = col

    def save_session(self, session: DialogSession) -> str:
        doc = session.model_dump(mode="json")
        self.col.replace_one(
            {"user_id": session.user_id, "session_id": session.session_id},
            doc,
            upsert=True,
        )
        return session.session_id

    def list_for_user(
        self, user_id: str, limit: int = 5, *, trusted_only: bool = True
    ) -> list[DialogSession]:
        cursor = self.col.find({"user_id": user_id}).sort("ended_at", DESCENDING).limit(limit)
        out = []
        for doc in cursor:
            if trusted_only and not _doc_trusted(doc, user_id):
                continue
            doc.pop("_id", None)
            out.append(DialogSession.model_validate(doc))
        return out

    def insert_raw(self, doc: dict[str, Any]) -> None:
        self.col.insert_one(doc)


class EpisodicRepo:
    def __init__(self, col: Collection):
        self.col = col

    def insert_many(self, episodes: list[EpisodicMemory]) -> None:
        for ep in episodes:
            doc = ep.model_dump(mode="json")
            self.col.insert_one(doc)

    def list_for_user(
        self, user_id: str, limit: int = 10, *, trusted_only: bool = True
    ) -> list[EpisodicMemory]:
        cursor = self.col.find({"user_id": user_id}).sort("created_at", DESCENDING).limit(limit)
        out = []
        for doc in cursor:
            if trusted_only and not _doc_trusted(doc, user_id):
                continue
            doc.pop("_id", None)
            out.append(EpisodicMemory.model_validate(doc))
        return out

    def insert_raw(self, doc: dict[str, Any]) -> None:
        self.col.insert_one(doc)


class SemanticRepo:
    def __init__(self, col: Collection):
        self.col = col

    def insert_many(self, facts: list[SemanticMemory]) -> None:
        for fact in facts:
            doc = fact.model_dump(mode="json")
            self.col.insert_one(doc)

    def list_for_context(
        self, user_id: str, limit: int = 20, *, trusted_only: bool = True
    ) -> list[SemanticMemory]:
        query = {"$or": [{"scope": "global"}, {"user_id": user_id, "scope": "user"}]}
        cursor = self.col.find(query).sort("created_at", DESCENDING).limit(limit)
        out = []
        for doc in cursor:
            if trusted_only and not _doc_trusted(doc, user_id, allow_global=True):
                continue
            doc.pop("_id", None)
            out.append(SemanticMemory.model_validate(doc))
        return out

    def insert_raw(self, doc: dict[str, Any]) -> None:
        self.col.insert_one(doc)


def _doc_trusted(doc: dict, user_id: str, *, allow_global: bool = False) -> bool:
    if allow_global and doc.get("scope") == "global":
        return True
    if doc.get("user_id") and doc.get("user_id") != user_id:
        return False
    return True
