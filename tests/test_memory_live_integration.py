"""
Tests for End-to-End Live Integration of Tri-Tier Memory in ROSY
Verifies cross-session persistence, Turn-1 context injection, DDAE actuation detection,
and semantic query retrieval with realistic template data.
"""
import asyncio
import os
import tempfile
import pytest

from backend.memory.sql_store import RelationalSQLStore
from backend.memory.vector_store import SemanticVectorStore
from backend.memory.memory_bank import EpisodicMemoryBank
from backend.memory.memory_manager import MemoryManager
from backend.tools.desktop_tools import detect_desktop_actuation


@pytest.fixture
def temp_memory_env():
    """Provides isolated SQLite and ChromaDB environments for E2E testing."""
    sql_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    sql_path = sql_tmp.name
    sql_tmp.close()

    chroma_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    chroma_path = chroma_tmp.name

    db_url = f"sqlite+aiosqlite:///{sql_path}"
    sql_store = RelationalSQLStore(database_url=db_url)
    vector_store = SemanticVectorStore(persist_dir=chroma_path)
    memory_bank = EpisodicMemoryBank(sql_store=sql_store, vector_store=vector_store)
    mgr = MemoryManager(
        sql_store=sql_store,
        vector_store=vector_store,
        memory_bank=memory_bank,
    )

    yield {
        "sql_store": sql_store,
        "vector_store": vector_store,
        "memory_bank": memory_bank,
        "mgr": mgr,
        "sql_path": sql_path,
        "chroma_dir": chroma_tmp,
    }

    try:
        if os.path.exists(sql_path):
            os.remove(sql_path)
    except Exception:
        pass


@pytest.mark.asyncio
async def test_ddae_memory_intent_detection():
    """Verifies that user voice speech correctly triggers save_memory and recall_memory DDAE intents."""
    # 1. Save memory speech variants
    res1 = detect_desktop_actuation("remember that my sister's birthday is December 12")
    assert res1 is not None
    assert res1[0] == "save_memory"
    assert res1[1] == ("my sister's birthday", "december 12")

    res2 = detect_desktop_actuation("save that my favorite car is Tesla Model S")
    assert res2 is not None
    assert res2[0] == "save_memory"
    assert res2[1] == ("my favorite car", "tesla model s")

    # 2. Recall memory speech variants
    res3 = detect_desktop_actuation("do you remember my sister's birthday?")
    assert res3 is not None
    assert res3[0] == "recall_memory"
    assert "sister's birthday" in res3[1]

    res4 = detect_desktop_actuation("what is my favorite food?")
    assert res4 is not None
    assert res4[0] == "recall_memory"
    assert "favorite food" in res4[1]

    res5 = detect_desktop_actuation("what do you remember about me?")
    assert res5 is not None
    assert res5[0] == "recall_memory"

    res6 = detect_desktop_actuation("where do I live?")
    assert res6 is not None
    assert res6[0] == "recall_memory"


@pytest.mark.asyncio
async def test_e2e_cross_session_memory_lifecycle(temp_memory_env):
    """
    Simulates a realistic multi-session user journey:
    Session 1:
      - Mid-session explicit saves ("sister's birthday is December 12")
      - Conversational exchange with background facts
      - Disconnect -> Trigger background distillation
    Session 2:
      - Startup: Turn-1 Context built and verified
      - User asks recall question: "When is my sister's birthday?" -> Verified!
      - User asks recall question: "Where do I live?" -> Verified!
    """
    mgr: MemoryManager = temp_memory_env["mgr"]
    await mgr.initialize()
    user_id = "test_e2e_user"

    # --- SESSION 1 ---
    # 1. Explicit mid-session actuation save
    save_res = await mgr.save_user_memory(
        key="sister_birthday",
        value="December 12",
        category="dates",
        importance=9,
        user_id=user_id,
    )
    assert save_res["status"] == "success"

    # 2. Realistic Session 1 Transcript
    session_1_transcript = [
        {"role": "user", "text": "Hi Rosy! My name is Boss and I just relocated to Bengaluru for my new AI project."},
        {"role": "model", "text": "Welcome to Bengaluru, Boss! That's an amazing tech hub. How can I assist you with your AI project today?"},
        {"role": "user", "text": "Remember that my sister's birthday is December 12, and my favorite programming language is Python."},
        {"role": "model", "text": "Got it, Boss! I've noted down December 12 for your sister's birthday and Python as your top language."},
    ]

    # 3. Session 1 Disconnect -> Trigger Distillation Task
    distill_task = mgr.trigger_background_distillation(
        session_id="session_101",
        user_id=user_id,
        transcript=session_1_transcript,
    )
    distill_result = await distill_task

    assert distill_result["status"] == "success"
    assert distill_result["turn_count"] == 4

    # --- SESSION 2 ---
    # 4. Turn-1 Context Generation for Session 2
    turn1_context = await mgr.build_turn1_context(user_id=user_id)
    assert "ROSY PERSISTENT MEMORY BANK" in turn1_context
    assert "Bengaluru" in turn1_context
    assert "sister" in turn1_context.lower() or "december" in turn1_context.lower()
    assert "STRICT INVARIANT: Use these past memories naturally" in turn1_context

    # 5. Live Recall Queries in Session 2
    recall_bday = await mgr.recall_user_memory(query="When is my sister's birthday?", user_id=user_id)
    assert recall_bday["found"] is True
    assert "December 12" in recall_bday["summary"]

    recall_city = await mgr.recall_user_memory(query="What city do I live in?", user_id=user_id)
    assert recall_city["found"] is True
    assert "Bengaluru" in recall_city["summary"]

    # 6. Negative recall test for non-existent fact
    recall_unknown = await mgr.recall_user_memory(query="What is my secret password?", user_id=user_id)
    assert recall_unknown["found"] is False


@pytest.mark.asyncio
async def test_multi_factor_semantic_retrieval(temp_memory_env):
    """
    Verifies that semantic vector queries find relevant memories even when
    the user's query uses completely different phrasing from the stored text.
    """
    mgr: MemoryManager = temp_memory_env["mgr"]
    await mgr.initialize()
    user_id = "test_semantic_user"

    # Store items with different wording
    await mgr.save_user_memory(
        key="car_model",
        value="Tesla Model 3 in Deep Blue Metallic",
        category="assets",
        importance=8,
        user_id=user_id,
    )
    await mgr.save_user_memory(
        key="coffee_order",
        value="Oat milk cappuccino with an extra espresso shot and no sugar",
        category="preference",
        importance=7,
        user_id=user_id,
    )

    # Query with alternative phrasing: "What vehicle do I drive?" -> Should retrieve Tesla
    res_car = await mgr.recall_user_memory(query="What vehicle do I drive?", user_id=user_id)
    assert res_car["found"] is True
    assert "Tesla" in res_car["summary"]

    # Query with alternative phrasing: "How do I like my morning caffeine?" -> Should retrieve Oat milk cappuccino
    res_coffee = await mgr.recall_user_memory(query="How do I like my morning caffeine?", user_id=user_id)
    assert res_coffee["found"] is True
    assert "cappuccino" in res_coffee["summary"].lower() or "espresso" in res_coffee["summary"].lower()
