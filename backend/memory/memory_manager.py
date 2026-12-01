"""
ROSY Memory Architecture - Unified Memory Manager Facade
Coordinates Tier 1 (SQL), Tier 2 (Vector), and Tier 3 (Memory Bank) into a single unified facade.
Handles:
1. Turn-1 Context Assembly: Injects distilled user identity, active facts, and recent episodic memories
   directly into Gemini Live on connection.
2. Live Mid-Call Actuation Tools: recall_user_memory and save_user_memory.
3. Asynchronous Post-Session Consolidation: Triggers background distillation upon WebSocket teardown.
"""

import os
import asyncio
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone

from backend.memory.sql_store import RelationalSQLStore, get_sql_store
from backend.memory.vector_store import SemanticVectorStore, get_vector_store
from backend.memory.memory_bank import EpisodicMemoryBank, get_memory_bank

logger = logging.getLogger("rosy.memory.manager")


class MemoryManager:
    """
    Unified Facade orchestrating Tri-Tier Hybrid Memory.
    Injected into ROSY Gateway (main.py) and Live Agent (rosy_agent.py).
    """

    def __init__(
        self,
        sql_store: Optional[RelationalSQLStore] = None,
        vector_store: Optional[SemanticVectorStore] = None,
        memory_bank: Optional[EpisodicMemoryBank] = None,
    ):
        self.sql_store = sql_store or get_sql_store()
        self.vector_store = vector_store or get_vector_store()
        self.memory_bank = memory_bank or get_memory_bank(sql_store=self.sql_store, vector_store=self.vector_store)
        self._initialized = False

    async def initialize(self) -> None:
        """Initializes all underlying memory tiers."""
        if self._initialized:
            return
        await self.sql_store.initialize()
        await self.vector_store.initialize()
        self._initialized = True
        logger.info("🏛️ [Memory Manager] Tri-Tier Memory Subsystem fully initialized.")

    async def build_turn1_context(self, user_id: str = "default_user") -> str:
        """
        Assembles a compact, high-density memory prompt block for Turn-1 injection.
        Includes user profile, top structured facts, and recent episodic learnings.
        """
        if not self._initialized:
            await self.initialize()

        # 1. Fetch Profile
        profile = await self.sql_store.get_or_create_profile(user_id=user_id)

        # 2. Fetch Structured Facts (Top 7 by importance)
        facts = await self.sql_store.get_all_facts(user_id=user_id)
        top_facts = facts[:7]

        # 3. Fetch Recent Episodic Learnings (Top 3)
        recent_learnings = await self.vector_store.search_memories(
            query="recent projects, interests, and preferences",
            top_k=3,
            user_id=user_id,
            min_similarity=0.15,
        )

        lines = [
            "--- ROSY PERSISTENT MEMORY BANK (CROSS-SESSION TRUTH) ---",
            f"User Identity: Name: {profile.name} | Title: {profile.title} | City: {profile.city} | Language: {profile.preferred_language}",
        ]

        if top_facts:
            lines.append("Permanent Structured Facts:")
            for f in top_facts:
                lines.append(f"  • [{f.category}] {f.key}: {f.value} (importance: {f.importance}/10)")

        if recent_learnings:
            lines.append("Ongoing Projects & Semantic Interests:")
            for m in recent_learnings:
                lines.append(f"  • {m['text']} (relevance: {int(m['similarity'] * 100)}%)")

        lines.append("STRICT INVARIANT: Use these past memories naturally when conversing. Do NOT claim you just met the user or ask for facts already known.")
        lines.append("---------------------------------------------------------")
        return "\n".join(lines)

    async def recall_user_memory(self, query: str, user_id: str = "default_user") -> Dict[str, Any]:
        """
        Actuation tool for ROSY mid-conversation.
        Queries SQL structured facts and Vector memories to answer:
        'Do you remember my favorite song?' or 'What did we talk about last time?'
        """
        if not self._initialized:
            await self.initialize()

        clean_query = query.strip()
        logger.info(f"🔍 [Memory Recall] Querying memory bank for: '{clean_query}' (user: {user_id})")

        # 1. Check SQL facts by keyword
        matched_facts = []
        all_facts = await self.sql_store.get_all_facts(user_id=user_id)
        q_lower = clean_query.lower()
        for f in all_facts:
            if f.key.lower() in q_lower or f.key.replace("_", " ").lower() in q_lower or f.value.lower() in q_lower:
                matched_facts.append(f)

        # 1b. Check User Profile fields directly (City, Name, Language, Title)
        profile = await self.sql_store.get_or_create_profile(user_id=user_id)
        if any(w in q_lower for w in ["city", "live", "located", "where do i live", "where am i"]):
            if profile.city and not any(f.value.lower() == profile.city.lower() for f in matched_facts):
                from backend.memory.base import UserFactModel
                matched_facts.append(UserFactModel(
                    id=0,
                    user_id=user_id,
                    key="city",
                    value=profile.city,
                    category="profile",
                    importance=10,
                ))
        if any(w in q_lower for w in ["my name", "who am i", "call me"]):
            if profile.name and not any(f.value.lower() == profile.name.lower() for f in matched_facts):
                from backend.memory.base import UserFactModel
                matched_facts.append(UserFactModel(
                    id=0,
                    user_id=user_id,
                    key="name",
                    value=f"{profile.name} ({profile.title})",
                    category="profile",
                    importance=10,
                ))

        # 2. Check Vector semantic memories
        vector_results = await self.vector_store.search_memories(
            query=clean_query,
            top_k=3,
            user_id=user_id,
            min_similarity=0.25,
        )

        # Assemble summary message
        found_items = []
        for f in matched_facts:
            found_items.append(f"{f.key.replace('_', ' ').capitalize()}: {f.value}")
        for v in vector_results:
            found_items.append(f"{v['text']}")

        if found_items:
            summary_text = "Here is what I remember: " + "; ".join(found_items)
            return {
                "status": "success",
                "found": True,
                "summary": summary_text,
                "facts": [f.model_dump() for f in matched_facts],
                "semantic_memories": vector_results,
            }
        else:
            return {
                "status": "success",
                "found": False,
                "summary": f"I don't have a specific memory saved for '{clean_query}' yet, Boss.",
                "facts": [],
                "semantic_memories": [],
            }

    async def save_user_memory(
        self,
        key: str,
        value: str,
        category: str = "preference",
        importance: int = 8,
        user_id: str = "default_user",
    ) -> Dict[str, Any]:
        """
        Actuation tool for ROSY mid-conversation.
        Directly saves an explicit fact to SQL and adds an embedding to Vector store.
        """
        if not self._initialized:
            await self.initialize()

        clean_key = key.strip()
        clean_val = value.strip()
        logger.info(f"💾 [Memory Save] Saving fact [{clean_key}] = '{clean_val}' for user '{user_id}'")

        # 1. Save to SQL
        fact_model = await self.sql_store.set_fact(
            user_id=user_id,
            key=clean_key,
            value=clean_val,
            category=category,
            importance=importance,
            source_turn="Explicit user command mid-session",
        )

        # 2. Add to Vector Store for semantic search
        mem_id = f"mem_explicit_{int(datetime.now().timestamp())}_{clean_key[:12]}"
        semantic_text = f"User stated: {clean_key.replace('_', ' ')} is {clean_val}"
        await self.vector_store.add_memory(
            memory_id=mem_id,
            text=semantic_text,
            metadata={
                "user_id": user_id,
                "category": category,
                "importance": importance,
                "source": "explicit_user_save",
            },
        )

        return {
            "status": "success",
            "message": f"I have saved that in my permanent memory: {clean_key} is {clean_val}.",
            "fact": fact_model.model_dump(),
        }

    def trigger_background_distillation(
        self, session_id: str, user_id: str, transcript: List[Dict[str, str]]
    ) -> asyncio.Task:
        """
        Dispatches background consolidation upon session disconnect.
        Returns the non-blocking background task.
        """
        logger.info(f"🚀 [Memory Manager] Launching background distillation task for session '{session_id}'...")
        task = asyncio.create_task(
            self.memory_bank.distill_session(
                session_id=session_id,
                user_id=user_id,
                transcript=transcript,
            )
        )
        return task

    async def close(self) -> None:
        """Disposes all underlying stores cleanly."""
        await self.sql_store.close()
        await self.vector_store.close()
        self._initialized = False
        logger.info("🔒 [Memory Manager] Disposed cleanly.")


# Module-level default singleton for application import
_memory_manager_instance: Optional[MemoryManager] = None


def get_memory_manager() -> MemoryManager:
    """Returns global singleton instance of MemoryManager."""
    global _memory_manager_instance
    if _memory_manager_instance is None:
        _memory_manager_instance = MemoryManager()
    return _memory_manager_instance
