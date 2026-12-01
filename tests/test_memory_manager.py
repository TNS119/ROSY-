"""
Unit Tests for ROSY Unified Memory Manager Facade
Verifies Turn-1 prompt assembly, live recall/save tools, and background distillation dispatch.
"""

import pytest
import os
import tempfile
import asyncio

from backend.memory.sql_store import RelationalSQLStore
from backend.memory.vector_store import SemanticVectorStore
from backend.memory.memory_bank import EpisodicMemoryBank
from backend.memory.memory_manager import MemoryManager


@pytest.mark.asyncio
async def test_memory_manager_turn1_context_and_live_tools():
    """Verifies that MemoryManager builds Turn-1 context and executes save/recall tools."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        sql_store = RelationalSQLStore(database_url=f"sqlite+aiosqlite:///{os.path.join(tmpdir, 'mgr.db')}")
        vector_store = SemanticVectorStore(persist_dir=os.path.join(tmpdir, "chroma"), collection_name="test_mgr")
        bank = EpisodicMemoryBank(sql_store=sql_store, vector_store=vector_store)

        mgr = MemoryManager(sql_store=sql_store, vector_store=vector_store, memory_bank=bank)
        await mgr.initialize()

        user_id = "user_boss"

        # 1. Save memories via save_user_memory tool
        save_res1 = await mgr.save_user_memory(
            key="favorite_song",
            value="Ravana song from Ramayana",
            category="preference",
            importance=9,
            user_id=user_id,
        )
        assert save_res1["status"] == "success"

        save_res2 = await mgr.save_user_memory(
            key="laptop_brand",
            value="ASUS ROG Zephyrus RTX 4080",
            category="hardware",
            importance=8,
            user_id=user_id,
        )
        assert save_res2["status"] == "success"

        # 2. Build Turn-1 context
        context_block = await mgr.build_turn1_context(user_id=user_id)
        assert "ROSY PERSISTENT MEMORY BANK" in context_block
        assert "Ravana song" in context_block
        assert "ASUS ROG" in context_block

        # 3. Recall memory via recall_user_memory tool
        recall_res = await mgr.recall_user_memory(
            query="What is my favorite song?",
            user_id=user_id,
        )
        assert recall_res["found"] is True
        assert "Ravana song" in recall_res["summary"]

        # 4. Recall hardware memory
        recall_hw = await mgr.recall_user_memory(
            query="Which laptop model do I use?",
            user_id=user_id,
        )
        assert recall_hw["found"] is True
        assert "ASUS ROG" in recall_hw["summary"]

        await mgr.close()


@pytest.mark.asyncio
async def test_memory_manager_background_distillation_dispatch():
    """Verifies that trigger_background_distillation launches an async task and updates memory."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        sql_store = RelationalSQLStore(database_url=f"sqlite+aiosqlite:///{os.path.join(tmpdir, 'mgr_distill.db')}")
        vector_store = SemanticVectorStore(persist_dir=os.path.join(tmpdir, "chroma"), collection_name="test_mgr_distill")
        bank = EpisodicMemoryBank(sql_store=sql_store, vector_store=vector_store)
        bank._run_llm_distillation = lambda dialogue: asyncio.sleep(
            0.001,
            result={
                "profile": {},
                "facts": [
                    {"category": "important_date", "key": "birthday_info", "value": "Sister's birthday is December 12", "importance": 5}
                ],
                "memories": [
                    {"category": "important_date", "text": "User's sister's birthday is December 12.", "importance": 5}
                ],
                "summary": "User shared sister's birthday.",
            },
        )

        mgr = MemoryManager(sql_store=sql_store, vector_store=vector_store, memory_bank=bank)
        await mgr.initialize()

        user_id = "user_distill_test"
        sample_transcript = [
            {"role": "user", "text": "Hi Rosie!"},
            {"role": "rosy", "text": "Hello Boss! What can I do for you?"},
            {"role": "user", "text": "Remember that my sister's birthday is December 12"},
            {"role": "rosy", "text": "Got it! Sister birthday is December 12."},
        ]

        # Trigger background task
        task = mgr.trigger_background_distillation(
            session_id="sess_async_99",
            user_id=user_id,
            transcript=sample_transcript,
        )

        assert isinstance(task, asyncio.Task)
        # Await completion of background task
        res = await task
        assert res["status"] == "success"

        # Verify SQL store received the fact
        fact = await sql_store.get_fact(user_id=user_id, key="birthday_info")
        assert fact is not None
        assert "December 12" in fact.value

        await mgr.close()
