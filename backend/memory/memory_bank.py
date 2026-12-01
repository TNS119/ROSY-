"""
ROSY Memory Architecture - Tier 3: Episodic Memory Bank & Distillation Engine
Asynchronously consolidates raw conversational transcripts into durable structured facts (Tier 1 SQL)
and episodic semantic memories (Tier 2 Vector Store).
Operates strictly in the background after session disconnect so the live voice stream remains <300ms.
Includes an intelligent LLM distillation pipeline with a deterministic heuristic fallback for offline resilience.
"""

import os
import re
import json
import asyncio
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from pathlib import Path

from backend.memory.base import BaseMemoryBank
from backend.memory.sql_store import RelationalSQLStore, get_sql_store
from backend.memory.vector_store import SemanticVectorStore, get_vector_store

logger = logging.getLogger("rosy.memory.bank")


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


DISTILLATION_SYSTEM_PROMPT = """
You are the Cognitive Memory Consolidation Engine for ROSY, an intelligent AI executive companion.
Your job is to analyze the raw conversation transcript between the User and ROSY, and distill
persistent, high-value knowledge about the user.

You must extract:
1. "facts": List of permanent, deterministic facts (key-value pairs) about the user:
   - Examples: {"category": "personal", "key": "sister_birthday", "value": "December 12", "importance": 10}
   - Examples: {"category": "hardware", "key": "laptop_model", "value": "ASUS ROG Zephyrus 32GB", "importance": 7}
   - Examples: {"category": "preference", "key": "favorite_movie_song", "value": "Ravana song from Namit Malhotra Ramayana", "importance": 9}
2. "learnings": List of episodic, conceptual traits or ongoing project context for semantic search:
   - Examples: {"text": "User is actively developing and testing ROSY real-time multimodal agent", "category": "career", "importance": 8}
   - Examples: {"text": "User loves Telugu mythological cinema and epic soundtracks", "category": "interests", "importance": 7}
3. "profile": Direct user profile updates if explicitly stated (or null):
   - "name": new user name or null
   - "preferred_language": "en" | "te" or null
   - "city": city name or null
4. "summary": A concise 1-sentence recap of what the user and ROSY accomplished in this session.

STRICT FILTERING INVARIANTS:
- EXCLUDE all transient operational commands: "scroll down", "click button", "search time", "go home".
- EXCLUDE small talk and greetings: "Hello", "How are you", "Good morning".
- EXCLUDE tool failures or temporary errors.
- IF no persistent facts or learnings exist, return empty arrays for facts and learnings.

Return strictly valid JSON matching this structure:
{
  "facts": [],
  "learnings": [],
  "profile": {"name": null, "preferred_language": null, "city": null},
  "summary": "1 sentence recap"
}
"""


class EpisodicMemoryBank(BaseMemoryBank):
    """
    Tier 3 Episodic Memory Bank.
    Extracts durable insights and coordinates persistence into Tier 1 (SQL) and Tier 2 (Vector).
    """

    def __init__(
        self,
        sql_store: Optional[RelationalSQLStore] = None,
        vector_store: Optional[SemanticVectorStore] = None,
        model_name: str = "gemini-2.5-flash",
    ):
        self.sql_store = sql_store or get_sql_store()
        self.vector_store = vector_store or get_vector_store()
        self.model_name = model_name
        self._genai_client = None

    def _get_genai_client(self):
        """Initializes Google GenAI client if credentials exist."""
        if self._genai_client is None:
            try:
                from google import genai
                import dotenv
                dotenv.load_dotenv()
                api_key = os.getenv("GEMINI_API_KEY")
                if api_key:
                    self._genai_client = genai.Client(api_key=api_key)
            except Exception as e:
                logger.debug(f"GenAI Client init note: {e}")
        return self._genai_client

    async def distill_session(
        self, session_id: str, user_id: str, transcript: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """
        Consolidates conversational transcript into Tier 1 SQL facts and Tier 2 Vector memories.
        Executed in background tasks upon session completion.
        """
        if not transcript or len(transcript) < 2:
            logger.info(f"⏭️ [Memory Bank] Transcript too short for distillation ({len(transcript) if transcript else 0} turns).")
            # Still record minimal session history
            await self.sql_store.record_session(
                session_id=session_id,
                user_id=user_id,
                turn_count=len(transcript) if transcript else 0,
                summary="Brief check-in session.",
            )
            return {"status": "skipped", "reason": "insufficient_turns"}

        logger.info(f"🧠 [Memory Bank] Commencing episodic distillation for session '{session_id}' ({len(transcript)} turns)...")

        # Format transcript text
        formatted_dialogue = []
        turn_count = 0
        for item in transcript:
            role = "User" if item.get("role") == "user" else "ROSY"
            text = (item.get("text") or "").strip()
            if text:
                formatted_dialogue.append(f"{role}: {text}")
                turn_count += 1

        full_dialogue_text = "\n".join(formatted_dialogue)

        # Attempt LLM distillation (no silent heuristic fallback if API/key unavailable)
        distilled_data = await self._run_llm_distillation(full_dialogue_text)

        if not distilled_data or not distilled_data.get("summary"):
            err_msg = (
                "Episodic memory distillation failed: Gemini LLM API is unavailable or GEMINI_API_KEY is not configured. "
                "Local heuristic fallback is disabled."
            )
            logger.error(f"❌ [Memory Bank] {err_msg}")
            return {"status": "error", "error_code": "DISTILLATION_API_UNAVAILABLE", "reason": err_msg}

        # 1. Commit Profile Updates (Tier 1 SQL)
        profile_updates = distilled_data.get("profile") or {}
        valid_profile_kwargs = {k: v for k, v in profile_updates.items() if v}
        if valid_profile_kwargs:
            await self.sql_store.update_profile(user_id=user_id, **valid_profile_kwargs)
            logger.info(f"👤 [Memory Bank] Committed profile updates for '{user_id}': {valid_profile_kwargs}")
            for pk, pv in valid_profile_kwargs.items():
                if pk in ["city", "name", "preferred_language"]:
                    key_alias = "location" if pk == "city" else pk
                    await self.sql_store.set_fact(
                        user_id=user_id,
                        key=key_alias,
                        value=pv,
                        category="profile",
                        importance=9,
                        source_turn=f"Profile update from session {session_id}",
                    )
                    await self.vector_store.add_memory(
                        memory_id=f"mem_prof_{session_id}_{pk}",
                        text=f"User {pk} is {pv}. User lives in {pv}." if pk == "city" else f"User {pk} is {pv}.",
                        metadata={"user_id": user_id, "session_id": session_id, "category": "profile", "importance": 9},
                    )

        # 2. Commit Structured Facts (Tier 1 SQL)
        facts = distilled_data.get("facts") or []
        stored_facts = []
        for f in facts:
            k = f.get("key")
            v = f.get("value")
            cat = f.get("category", "preference")
            imp = int(f.get("importance", 5))
            if k and v:
                stored = await self.sql_store.set_fact(
                    user_id=user_id,
                    key=k,
                    value=v,
                    category=cat,
                    importance=imp,
                    source_turn=f"Distilled from session {session_id}",
                )
                stored_facts.append(stored.model_dump())

        # 3. Commit Episodic Learnings (Tier 2 Vector Store)
        learnings = distilled_data.get("learnings") or []
        stored_learnings = []
        for i, l in enumerate(learnings):
            l_text = l.get("text")
            if l_text:
                mem_id = f"mem_{session_id[:8]}_{int(datetime.now().timestamp())}_{i}"
                l_cat = l.get("category", "interests")
                l_imp = int(l.get("importance", 5))
                await self.vector_store.add_memory(
                    memory_id=mem_id,
                    text=l_text,
                    metadata={
                        "user_id": user_id,
                        "session_id": session_id,
                        "category": l_cat,
                        "importance": l_imp,
                        "source": "episodic_distillation",
                    },
                )
                stored_learnings.append({"id": mem_id, "text": l_text, "category": l_cat})

        # 4. Commit Session History Log (Tier 1 SQL)
        summary = distilled_data.get("summary") or f"Session completed with {turn_count} turns."
        session_rec = await self.sql_store.record_session(
            session_id=session_id,
            user_id=user_id,
            turn_count=turn_count,
            summary=summary,
        )

        result_report = {
            "status": "success",
            "session_id": session_id,
            "turn_count": turn_count,
            "facts_stored": len(stored_facts),
            "learnings_stored": len(stored_learnings),
            "summary": summary,
        }
        logger.info(f"🎉 [Memory Bank] Distillation complete: {len(stored_facts)} facts, {len(stored_learnings)} learnings.")
        return result_report

    async def _run_llm_distillation(self, dialogue_text: str) -> Optional[Dict[str, Any]]:
        """Invokes Gemini Flash asynchronously with JSON schema to distill the conversation."""
        client = self._get_genai_client()
        if not client:
            return None

        prompt = f"{DISTILLATION_SYSTEM_PROMPT}\n\n--- TRANSCRIPT ---\n{dialogue_text}"

        def _call_model():
            try:
                from google.genai import types
                resp = client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )
                if resp and resp.text:
                    return json.loads(resp.text)
            except Exception as e:
                logger.warning(f"⚠️ [Memory Bank] LLM distillation call encountered: {e}")
                return None

        return await asyncio.to_thread(_call_model)

    def _run_heuristic_distillation(self, transcript: List[Dict[str, str]]) -> Dict[str, Any]:
        """
        Deterministic, offline rule-based extraction fallback.
        Parses explicit memory and preference patterns without requiring cloud AI.
        """
        facts = []
        learnings = []
        profile = {"name": None, "preferred_language": None, "city": None}

        # Patterns for explicit user statements
        # "remember that my sister's birthday is December 12"
        p_birthday = re.compile(r"(?:sister|brother|mom|dad|friend|wife|husband|my)?['\s]*birthday\s+(?:is\s+on\s+|is\s+)(.+)", re.IGNORECASE)
        p_favorite = re.compile(r"(?:my\s+favorite|my\s+fav)\s+([a-zA-Z\s]+)\s+(?:is|are)\s+(.+)", re.IGNORECASE)
        p_city = re.compile(r"(?:i\s+live\s+in|i\s+moved\s+to|relocated\s+to|located\s+in)\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)?)", re.IGNORECASE)
        p_laptop = re.compile(r"(?:my\s+laptop\s+is|using\s+an?|my\s+pc\s+is)\s+(.+)", re.IGNORECASE)
        p_research = re.compile(r"(?:i\s+am\s+working\s+on|researching|analyzing|studying)\s+(.+)", re.IGNORECASE)

        user_utterances = [t.get("text", "") for t in transcript if t.get("role") == "user"]

        for utt in user_utterances:
            clean = utt.strip().rstrip(".?!")

            m_b = p_birthday.search(clean)
            if m_b:
                facts.append({"category": "personal", "key": "birthday_info", "value": m_b.group(1).strip(), "importance": 9})

            m_f = p_favorite.search(clean)
            if m_f:
                key = f"favorite_{m_f.group(1).strip().replace(' ', '_')}"
                facts.append({"category": "preference", "key": key, "value": m_f.group(2).strip(), "importance": 8})

            m_c = p_city.search(clean)
            if m_c:
                raw_city = m_c.group(1).strip()
                city = re.sub(r"\b(?:yesterday|recently|now|today|for|with|due)\b.*", "", raw_city, flags=re.I).strip()
                if city:
                    facts.append({"category": "personal", "key": "current_city", "value": city, "importance": 7})
                    profile["city"] = city

            m_l = p_laptop.search(clean)
            if m_l:
                facts.append({"category": "hardware", "key": "device_spec", "value": m_l.group(1).strip(), "importance": 6})

            m_r = p_research.search(clean)
            if m_r:
                learnings.append({"text": f"User is researching: {m_r.group(1).strip()}", "category": "project", "importance": 8})

        summary = f"Session involved {len(transcript)} turns covering user questions and computer assistance."
        return {
            "facts": facts,
            "learnings": learnings,
            "profile": profile,
            "summary": summary,
        }


# Module-level default singleton for application import
_memory_bank_instance: Optional[EpisodicMemoryBank] = None


def get_memory_bank(
    sql_store: Optional[RelationalSQLStore] = None,
    vector_store: Optional[SemanticVectorStore] = None,
) -> EpisodicMemoryBank:
    """Returns global singleton instance of EpisodicMemoryBank."""
    global _memory_bank_instance
    if _memory_bank_instance is None:
        _memory_bank_instance = EpisodicMemoryBank(sql_store=sql_store, vector_store=vector_store)
    return _memory_bank_instance
