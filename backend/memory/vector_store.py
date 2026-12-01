"""
ROSY Memory Architecture - Tier 2: Semantic Vector Store
Provides dense semantic vector retrieval for unstructured conversational learnings, open-ended
user preferences, and long-term project context.
Defaults to local embedded ChromaDB (100% Free, zero-daemon file persistence) and supports
cloud vector databases via the BaseVectorStore interface.
"""

import os
import asyncio
import logging
from typing import Optional, List, Dict, Any
from pathlib import Path
from datetime import datetime, timezone

import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

from backend.memory.base import BaseVectorStore

logger = logging.getLogger("rosy.memory.vector")


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SemanticVectorStore(BaseVectorStore):
    """
    Tier 2 Semantic Vector Store using ChromaDB.
    Persists embeddings to backend/data/chroma_db by default.
    Async-wrapped to prevent any blocking of the live voice event loop.
    """

    def __init__(self, persist_dir: Optional[str] = None, collection_name: str = "rosy_semantic_memories"):
        if not persist_dir:
            repo_root = Path(__file__).resolve().parent.parent.parent
            data_dir = repo_root / "backend" / "data" / "chroma_db"
            persist_dir = str(data_dir)

        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self._client: Optional[chromadb.PersistentClient] = None
        self._collection = None
        self._embedding_fn: Optional[ONNXMiniLM_L6_V2] = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initializes ChromaDB persistent client and cosine collection off the async event loop using native ONNX MiniLM."""
        if self._initialized and (self._collection is not None or getattr(self, "_fallback_active", False)):
            return

        def _init_sync():
            os.makedirs(self.persist_dir, exist_ok=True)
            logger.info(f"🧬 Initializing SemanticVectorStore (ONNX MiniLM L6 V2) at: {self.persist_dir}")
            client = chromadb.PersistentClient(
                path=self.persist_dir,
                settings=Settings(anonymized_telemetry=False, is_persistent=True),
            )
            embedding_fn = ONNXMiniLM_L6_V2()
            collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
                embedding_function=embedding_fn,
            )
            return client, collection, embedding_fn

        try:
            self._client, self._collection, self._embedding_fn = await asyncio.to_thread(_init_sync)
            self._initialized = True
            logger.info(f"✅ SemanticVectorStore collection '{self.collection_name}' ready. Count: {self._collection.count()}")
        except Exception as e:
            err_msg = f"ChromaDB vector store unavailable (local in-memory fallback disabled): {e}"
            logger.error(f"❌ {err_msg}")
            raise RuntimeError(err_msg) from e

    async def add_memory(
        self,
        memory_id: str,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Embeds and stores an unstructured memory item.
        Guarantees non-blocking execution via asyncio.to_thread.
        """
        if not self._initialized:
            await self.initialize()

        clean_text = text.strip()
        if not clean_text:
            return

        meta = metadata.copy() if metadata else {}
        meta.setdefault("user_id", "default_user")
        meta.setdefault("category", "preference")
        meta.setdefault("importance", 5)
        meta.setdefault("timestamp", _utcnow_iso())

        # Chroma metadata values must be primitive types (str, int, float, bool)
        sanitized_meta = {}
        for k, v in meta.items():
            if isinstance(v, (str, int, float, bool)):
                sanitized_meta[k] = v
            else:
                sanitized_meta[k] = str(v)

        # Fallback handling
        if getattr(self, "_fallback_active", False):
            self._fallback_memories.append({
                "id": memory_id,
                "text": clean_text,
                "metadata": sanitized_meta,
            })
            logger.info(f"✨ [Vector Store Fallback] Stored memory '{memory_id}': {clean_text[:60]}...")
            return

        def _add_sync():
            self._collection.upsert(
                ids=[memory_id],
                documents=[clean_text],
                metadatas=[sanitized_meta],
            )

        await asyncio.to_thread(_add_sync)
        logger.info(f"✨ [Vector Store] Upserted memory '{memory_id}' [{sanitized_meta.get('category')}]: {clean_text[:60]}...")

    async def search_memories(
        self,
        query: str,
        top_k: int = 3,
        user_id: Optional[str] = None,
        category: Optional[str] = None,
        min_similarity: float = 0.20,
    ) -> List[Dict[str, Any]]:
        """
        Performs semantic similarity search.
        Converts Chroma cosine distance into similarity score (1.0 - distance).
        Filters candidates below min_similarity.
        """
        if not self._initialized:
            await self.initialize()

        clean_query = query.strip()
        if not clean_query:
            return []

        # Build Chroma metadata where filter
        where_filter = None
        if user_id and category:
            where_filter = {"$and": [{"user_id": user_id}, {"category": category}]}
        elif user_id:
            where_filter = {"user_id": user_id}
        elif category:
            where_filter = {"category": category}

        # Fallback handling
        if getattr(self, "_fallback_active", False):
            matched = []
            q_terms = clean_query.lower().split()
            for m in self._fallback_memories:
                m_user = m["metadata"].get("user_id", "")
                m_cat = m["metadata"].get("category", "")
                if user_id and m_user != user_id:
                    continue
                if category and m_cat != category:
                    continue
                score = 0.5
                text_lower = m["text"].lower()
                matches = sum(1 for term in q_terms if term in text_lower)
                if matches > 0:
                    score = min(0.95, 0.4 + (matches / max(1, len(q_terms))) * 0.55)
                if score >= min_similarity:
                    matched.append({
                        "id": m["id"],
                        "text": m["text"],
                        "similarity": round(score, 4),
                        "category": m_cat,
                        "importance": int(m["metadata"].get("importance", 5)),
                        "timestamp": m["metadata"].get("timestamp", ""),
                        "user_id": m_user,
                    })
            matched.sort(key=lambda x: x["similarity"], reverse=True)
            return matched[:top_k]

        def _query_sync():
            total = self._collection.count()
            if total == 0:
                return None
            k = min(top_k, total)
            kwargs = {
                "query_texts": [clean_query],
                "n_results": k,
            }
            if where_filter:
                kwargs["where"] = where_filter
            return self._collection.query(**kwargs)

        res = await asyncio.to_thread(_query_sync)
        if not res or not res.get("ids") or not res["ids"][0]:
            return []

        memories = []
        ids = res["ids"][0]
        docs = res["documents"][0]
        metas = res["metadatas"][0] if res.get("metadatas") else [{}] * len(ids)
        distances = res["distances"][0] if res.get("distances") else [0.0] * len(ids)

        for mid, doc, meta, dist in zip(ids, docs, metas, distances):
            # In cosine space, similarity = 1.0 - distance
            similarity = max(0.0, 1.0 - float(dist))
            if similarity >= min_similarity:
                memories.append({
                    "id": mid,
                    "text": doc,
                    "similarity": round(similarity, 4),
                    "category": meta.get("category", "preference"),
                    "importance": int(meta.get("importance", 5)),
                    "timestamp": meta.get("timestamp", ""),
                    "user_id": meta.get("user_id", ""),
                })

        # Sort results by combined score (similarity * importance factor)
        memories.sort(key=lambda m: (m["similarity"] * 0.7 + (m["importance"] / 10.0) * 0.3), reverse=True)
        return memories

    async def delete_memory(self, memory_id: str) -> bool:
        """Deletes a memory by ID."""
        if not self._initialized:
            await self.initialize()

        # Fallback handling
        if getattr(self, "_fallback_active", False):
            before_len = len(self._fallback_memories)
            self._fallback_memories = [m for m in self._fallback_memories if m["id"] != memory_id]
            return len(self._fallback_memories) < before_len

        def _del_sync():
            try:
                self._collection.delete(ids=[memory_id])
                return True
            except Exception as e:
                logger.error(f"Error deleting memory '{memory_id}': {e}")
                return False

        res = await asyncio.to_thread(_del_sync)
        if res:
            logger.info(f"🗑️ [Vector Store] Deleted memory '{memory_id}'")
        return res

    async def get_all_memories(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieves all stored memories, optionally filtered by user_id."""
        if not self._initialized:
            await self.initialize()

        # Fallback handling
        if getattr(self, "_fallback_active", False):
            out = []
            for m in self._fallback_memories:
                m_user = m["metadata"].get("user_id", "")
                if user_id and m_user != user_id:
                    continue
                out.append({
                    "id": m["id"],
                    "text": m["text"],
                    "category": m["metadata"].get("category", "preference"),
                    "importance": int(m["metadata"].get("importance", 5)),
                    "timestamp": m["metadata"].get("timestamp", ""),
                    "user_id": m_user,
                })
            return out

        def _get_sync():
            kwargs = {}
            if user_id:
                kwargs["where"] = {"user_id": user_id}
            return self._collection.get(**kwargs)

        res = await asyncio.to_thread(_get_sync)
        if not res or not res.get("ids"):
            return []

        out = []
        ids = res["ids"]
        docs = res["documents"]
        metas = res["metadatas"] if res.get("metadatas") else [{}] * len(ids)
        for mid, doc, meta in zip(ids, docs, metas):
            out.append({
                "id": mid,
                "text": doc,
                "category": meta.get("category", "preference"),
                "importance": int(meta.get("importance", 5)),
                "timestamp": meta.get("timestamp", ""),
                "user_id": meta.get("user_id", ""),
            })
        return out

    async def count(self, user_id: Optional[str] = None) -> int:
        """Returns the number of memories in the collection."""
        if not self._initialized:
            await self.initialize()

        if user_id:
            mems = await self.get_all_memories(user_id)
            return len(mems)

        return await asyncio.to_thread(self._collection.count)

    async def close(self) -> None:
        """Clean shutdown hook."""
        self._initialized = False
        self._collection = None
        self._client = None
        logger.info("🔒 [Vector Store] SemanticVectorStore closed cleanly.")


# Module-level default singleton for application import
_vector_store_instance: Optional[SemanticVectorStore] = None


def get_vector_store(persist_dir: Optional[str] = None) -> SemanticVectorStore:
    """Returns global singleton instance of SemanticVectorStore."""
    global _vector_store_instance
    if _vector_store_instance is None:
        _vector_store_instance = SemanticVectorStore(persist_dir)
    return _vector_store_instance
