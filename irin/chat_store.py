"""Chat history.

Messages are kept in a neutral form, the same in memory and in MongoDB:
    {"role": "user", "content": ...}
    {"role": "assistant", "content": ..., "tool_calls": [{"name": ..., "arguments": {...}}]}
    {"role": "tool", "content": <JSON result>, "tool_name": ...}
`Agent` turns them into Ollama's message format only when it calls the model.
"""
from __future__ import annotations

from datetime import datetime, timezone

from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.database import Database

SEQ_COUNTER_ID = "chat_seq"


class MemoryHistory:
    """History that lives only as long as the object (used by tests and scripts)."""

    def __init__(self):
        self.messages: list[dict] = []

    def append(self, message: dict) -> dict:
        self.messages.append(dict(message))
        return message

    def recent(self, n: int) -> list[dict]:
        return list(self.messages[-n:]) if n > 0 else []

    def clear(self) -> int:
        count = len(self.messages)
        self.messages = []
        return count


class ChatStore:
    """The one shared conversation, saved in the `chat_messages` collection."""

    def __init__(self, db: Database, ensure_indexes: bool = True):
        self.col = db["chat_messages"]
        self.counters = db["counters"]
        if ensure_indexes:
            self.ensure_indexes()

    def ensure_indexes(self) -> None:
        self.col.create_index([("seq", ASCENDING)], unique=True)

    def _next_seq(self) -> int:
        doc = self.counters.find_one_and_update(
            {"_id": SEQ_COUNTER_ID}, {"$inc": {"seq": 1}}, upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int(doc["seq"])

    def append(self, message: dict) -> dict:
        doc = {
            "seq": self._next_seq(),
            "role": message["role"],
            "content": message.get("content") or "",
            "created_at": datetime.now(timezone.utc),
        }
        if message["role"] == "assistant":
            doc["tool_calls"] = list(message.get("tool_calls") or [])
        if message["role"] == "tool":
            doc["tool_name"] = message.get("tool_name") or ""
        self.col.insert_one(doc)
        doc.pop("_id", None)
        return doc

    def recent(self, n: int) -> list[dict]:
        if n <= 0:
            return []
        docs = list(self.col.find({}, {"_id": 0}).sort("seq", DESCENDING).limit(n))
        return docs[::-1]

    def page(self, before_seq: int | None = None, limit: int = 200) -> tuple[list[dict], bool]:
        """Up to `limit` messages before `before_seq` (oldest first), and whether older ones exist."""
        query = {"seq": {"$lt": before_seq}} if before_seq is not None else {}
        docs = list(self.col.find(query, {"_id": 0}).sort("seq", DESCENDING).limit(limit + 1))
        has_more = len(docs) > limit
        return docs[:limit][::-1], has_more

    def since(self, seq: int) -> list[dict]:
        return list(self.col.find({"seq": {"$gt": seq}}, {"_id": 0}).sort("seq", ASCENDING))

    def last_seq(self) -> int:
        doc = self.col.find_one({}, {"seq": 1}, sort=[("seq", DESCENDING)])
        return int(doc["seq"]) if doc else 0

    def delete_since(self, seq: int) -> int:
        return self.col.delete_many({"seq": {"$gt": seq}}).deleted_count

    def clear(self) -> int:
        return self.col.delete_many({}).deleted_count
