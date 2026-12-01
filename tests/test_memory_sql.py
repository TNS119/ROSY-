"""
Unit Tests for ROSY Tier 1: Relational SQL Store
Verifies schema initialization, profile creation, fact CRUD, importance ranking, and session logging.
"""

import pytest
import os
import tempfile
from datetime import datetime

from backend.memory.sql_store import RelationalSQLStore
from backend.memory.base import UserProfileModel, UserFactModel


@pytest.mark.asyncio
async def test_sql_store_initialization_and_profile_lifecycle():
    """Verifies that RelationalSQLStore boots cleanly, sets up tables, and creates profiles."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_db_path = os.path.join(tmpdir, "test_rosy.db")
        db_url = f"sqlite+aiosqlite:///{test_db_path}"

        store = RelationalSQLStore(database_url=db_url)
        await store.initialize()

        # 1. Create Profile
        profile = await store.get_or_create_profile(user_id="user_test_1", default_name="Bunny", default_title="Darling")
        assert profile.user_id == "user_test_1"
        assert profile.name == "Bunny"
        assert profile.title == "Darling"
        assert profile.city == "Hyderabad"
        assert profile.preferred_language == "en"

        # 2. Retrieve existing profile (must not duplicate)
        profile_again = await store.get_or_create_profile(user_id="user_test_1")
        assert profile_again.user_id == "user_test_1"
        assert profile_again.name == "Bunny"

        # 3. Update profile attributes
        updated = await store.update_profile(user_id="user_test_1", preferred_language="te", city="Bengaluru")
        assert updated.preferred_language == "te"
        assert updated.city == "Bengaluru"

        await store.close()


@pytest.mark.asyncio
async def test_sql_store_facts_crud_and_importance_ranking():
    """Verifies fact insertion, updates, retrieval, category filtering, and soft-deletion."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_db_path = os.path.join(tmpdir, "test_facts.db")
        db_url = f"sqlite+aiosqlite:///{test_db_path}"

        store = RelationalSQLStore(database_url=db_url)
        await store.initialize()

        user_id = "test_user_facts"

        # 1. Insert multiple facts with different importance levels
        f1 = await store.set_fact(
            user_id=user_id,
            key="sister_birthday",
            value="December 12",
            category="personal",
            importance=10,
            source_turn="User mentioned sister birthday",
        )
        assert f1.key == "sister_birthday"
        assert f1.value == "December 12"
        assert f1.importance == 10

        f2 = await store.set_fact(
            user_id=user_id,
            key="favorite_song",
            value="Jai Jai Ram Sita Ram",
            category="preference",
            importance=8,
        )
        assert f2.key == "favorite_song"

        f3 = await store.set_fact(
            user_id=user_id,
            key="laptop_brand",
            value="Dell XPS 15",
            category="hardware",
            importance=4,
        )

        # 2. Get single fact
        retrieved_f1 = await store.get_fact(user_id=user_id, key="sister_birthday")
        assert retrieved_f1 is not None
        assert retrieved_f1.value == "December 12"

        # 3. Update existing fact
        f2_updated = await store.set_fact(
            user_id=user_id,
            key="favorite_song",
            value="Ravana song from Ramayana",
            category="preference",
            importance=9,
        )
        assert f2_updated.value == "Ravana song from Ramayana"
        assert f2_updated.importance == 9

        # 4. Get all facts (must be sorted by importance descending)
        all_facts = await store.get_all_facts(user_id=user_id)
        assert len(all_facts) == 3
        assert all_facts[0].importance >= all_facts[1].importance >= all_facts[2].importance
        assert all_facts[0].key == "sister_birthday"

        # 5. Filter by category
        pref_facts = await store.get_all_facts(user_id=user_id, category="preference")
        assert len(pref_facts) == 1
        assert pref_facts[0].key == "favorite_song"

        # 6. Delete fact
        deleted = await store.delete_fact(user_id=user_id, key="laptop_brand")
        assert deleted is True

        # Ensure deleted fact is no longer retrieved
        f3_check = await store.get_fact(user_id=user_id, key="laptop_brand")
        assert f3_check is None

        remaining_facts = await store.get_all_facts(user_id=user_id)
        assert len(remaining_facts) == 2

        await store.close()


@pytest.mark.asyncio
async def test_sql_store_session_logging():
    """Verifies recording and updating session history logs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_db_path = os.path.join(tmpdir, "test_sessions.db")
        db_url = f"sqlite+aiosqlite:///{test_db_path}"

        store = RelationalSQLStore(database_url=db_url)
        await store.initialize()

        s1 = await store.record_session(
            session_id="sess_abc_123",
            user_id="session_user",
            turn_count=12,
            summary="User searched for Ramayana songs and discussed Abdul Kalam biography.",
        )
        assert s1.session_id == "sess_abc_123"
        assert s1.turn_count == 12
        assert "Ramayana" in s1.summary

        # Update session with final turn count
        s1_updated = await store.record_session(
            session_id="sess_abc_123",
            user_id="session_user",
            turn_count=15,
            summary="Session concluded with standby mode.",
        )
        assert s1_updated.turn_count == 15
        assert "standby mode" in s1_updated.summary

        await store.close()
