"""
Unit Tests for ROSY Tier 3: Episodic Memory Bank & Distillation Engine
Verifies background distillation, fact extraction, conflict updating, and multi-tier persistence.
"""

import pytest
import os
import tempfile
import asyncio

from backend.memory.sql_store import RelationalSQLStore
from backend.memory.vector_store import SemanticVectorStore
from backend.memory.memory_bank import EpisodicMemoryBank


@pytest.mark.asyncio
async def test_memory_bank_skips_insufficient_turns():
    """Verifies that 0 or 1 turn sessions are safely logged without unnecessary LLM overhead."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = os.path.join(tmpdir, "test_skip.db")
        sql_store = RelationalSQLStore(database_url=f"sqlite+aiosqlite:///{db_path}")
        vector_store = SemanticVectorStore(persist_dir=os.path.join(tmpdir, "chroma"), collection_name="test_skip")

        bank = EpisodicMemoryBank(sql_store=sql_store, vector_store=vector_store)

        # 1-turn transcript
        res = await bank.distill_session(
            session_id="sess_short_1",
            user_id="user_test",
            transcript=[{"role": "user", "text": "Hi"}],
        )

        assert res["status"] == "skipped"
        assert res["reason"] == "insufficient_turns"

        # Session should still be recorded
        async with sql_store._sessionmaker() as session:
            from sqlalchemy import select
            from backend.memory.sql_store import SessionLog
            s_rec = (await session.execute(select(SessionLog).where(SessionLog.session_id == "sess_short_1"))).scalar_one_or_none()
            assert s_rec is not None

        await sql_store.close()
        await vector_store.close()


@pytest.mark.asyncio
async def test_memory_bank_heuristic_distillation_and_cross_tier_persistence():
    """Verifies that heuristic distillation extracts key facts and commits them across SQL and Vector tiers."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = os.path.join(tmpdir, "test_heur.db")
        sql_store = RelationalSQLStore(database_url=f"sqlite+aiosqlite:///{db_path}")
        vector_store = SemanticVectorStore(persist_dir=os.path.join(tmpdir, "chroma"), collection_name="test_heur")

        # Mock LLM distillation returning None -> must return explicit error instead of silent fallback
        bank = EpisodicMemoryBank(sql_store=sql_store, vector_store=vector_store)
        bank._run_llm_distillation = lambda dialogue: asyncio.sleep(0.001, result=None)

        template_transcript = [
            {"role": "user", "text": "Hey ROSY, my name is Nikhil"},
            {"role": "assistant", "text": "Nice to meet you, Nikhil!"},
        ]
        err_res = await bank.distill_session(
            session_id="sess_fail_1",
            user_id="user_test",
            transcript=template_transcript,
        )
        assert err_res["status"] == "error"
        assert err_res["error_code"] == "DISTILLATION_API_UNAVAILABLE"

        # Now mock successful LLM distillation and verify cross-tier persistence
        bank._run_llm_distillation = lambda dialogue: asyncio.sleep(
            0.001,
            result={
                "profile": {"name": "Nikhil", "city": "Bengaluru"},
                "facts": [
                    {"category": "important_date", "key": "birthday_info", "value": "Sister's birthday is December 12", "importance": 5},
                    {"category": "preference", "key": "favorite_song", "value": "Ravana song from Ramayana", "importance": 4},
                    {"category": "location", "key": "current_city", "value": "Bengaluru", "importance": 5},
                ],
                "learnings": [
                    {"category": "project", "text": "Researching real-time multimodal agents with local memory.", "importance": 5},
                    {"category": "preference", "text": "User's favorite song is Ravana song from Ramayana.", "importance": 4},
                ],
                "summary": "User shared sister's birthday, move to Bengaluru, favorite song, and multimodal agent research.",
            },
        )

        # Realistic template transcript
        template_transcript = [
            {"role": "user", "text": "Hey Rosie, good morning!"},
            {"role": "rosy", "text": "Good morning, Boss! Systems nominal. How can I help you today?"},
            {"role": "user", "text": "Remember that my sister's birthday is December 12"},
            {"role": "rosy", "text": "Got it! I will remember that your sister's birthday is December 12."},
            {"role": "user", "text": "Also I moved to Bengaluru yesterday for my new job."},
            {"role": "rosy", "text": "Congratulations on the move to Bengaluru!"},
            {"role": "user", "text": "My favorite song is Ravana song from Ramayana"},
            {"role": "rosy", "text": "A powerful track! Would you like me to play it?"},
            {"role": "user", "text": "I am researching real-time multimodal agents with local memory"},
            {"role": "rosy", "text": "That's an exciting project! I'm here to assist."},
        ]

        report = await bank.distill_session(
            session_id="sess_template_101",
            user_id="user_bunny",
            transcript=template_transcript,
        )

        assert report["status"] == "success"
        assert report["facts_stored"] >= 3
        assert report["learnings_stored"] >= 1

        # 1. Verify Tier 1 (SQL Store) contains structured facts
        bday_fact = await sql_store.get_fact(user_id="user_bunny", key="birthday_info")
        assert bday_fact is not None
        assert "December 12" in bday_fact.value

        song_fact = await sql_store.get_fact(user_id="user_bunny", key="favorite_song")
        assert song_fact is not None
        assert "Ravana song" in song_fact.value

        city_fact = await sql_store.get_fact(user_id="user_bunny", key="current_city")
        assert city_fact is not None
        assert "Bengaluru" in city_fact.value

        # Profile should be updated with new city
        profile = await sql_store.get_or_create_profile(user_id="user_bunny")
        assert profile.city == "Bengaluru"

        # 2. Verify Tier 2 (Vector Store) contains episodic learnings
        search_res = await vector_store.search_memories(
            query="What multimodal agent research is Bunny doing?",
            user_id="user_bunny",
        )
        assert len(search_res) > 0
        assert "multimodal" in search_res[0]["text"].lower()

        await sql_store.close()
        await vector_store.close()
