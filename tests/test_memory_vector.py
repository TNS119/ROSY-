"""
Unit Tests for ROSY Tier 2: Semantic Vector Store (ChromaDB)
Verifies embedding persistence, semantic similarity retrieval, multi-factor ranking,
category filtering, and user isolation.
"""

import pytest
import os
import tempfile
import asyncio

from backend.memory.vector_store import SemanticVectorStore


@pytest.mark.asyncio
async def test_vector_store_initialization_and_memory_upsert():
    """Verifies that SemanticVectorStore initializes collection and stores memories cleanly."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        store = SemanticVectorStore(persist_dir=tmpdir, collection_name="test_memories")
        await store.initialize()

        assert await store.count() == 0

        # Add initial memory
        await store.add_memory(
            memory_id="mem_1",
            text="User is analyzing Namit Malhotra's Ramayana Telugu movie songs and loves the Ravana song",
            metadata={"user_id": "test_user_1", "category": "music", "importance": 9},
        )

        assert await store.count() == 1

        # Add second memory for hardware
        await store.add_memory(
            memory_id="mem_2",
            text="User's primary laptop is an ASUS ROG Zephyrus with 32GB RAM and RTX 4080",
            metadata={"user_id": "test_user_1", "category": "hardware", "importance": 7},
        )

        assert await store.count() == 2

        await store.close()


@pytest.mark.asyncio
async def test_semantic_similarity_search_and_relevance():
    """Verifies that semantic search returns topically relevant memories and filters out irrelevant ones."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        store = SemanticVectorStore(persist_dir=tmpdir, collection_name="test_search")
        await store.initialize()

        # Seed realistic user memories
        memories = [
            ("mem_song", "User loves listening to Telugu Ramayana songs especially Ravana track", "music", 9),
            ("mem_travel", "User is planning a vacation trip to Tokyo and Kyoto in April for cherry blossoms", "travel", 6),
            ("mem_work", "User is a senior software engineer developing real-time multimodal AI systems", "career", 8),
            ("mem_food", "User has a severe peanut allergy and prefers South Indian vegetarian dishes", "health", 10),
        ]

        for mid, text, cat, imp in memories:
            await store.add_memory(
                memory_id=mid,
                text=text,
                metadata={"user_id": "user_ram", "category": cat, "importance": imp},
            )

        # 1. Search for music / songs
        music_results = await store.search_memories(
            query="Play my favorite movie song on YouTube",
            top_k=2,
            user_id="user_ram",
        )
        assert len(music_results) > 0
        assert music_results[0]["id"] == "mem_song"
        assert music_results[0]["similarity"] >= 0.35

        # 2. Search for dietary restrictions
        food_results = await store.search_memories(
            query="What snacks can I eat safely without allergic reactions?",
            top_k=1,
            user_id="user_ram",
        )
        assert len(food_results) == 1
        assert food_results[0]["id"] == "mem_food"
        assert food_results[0]["importance"] == 10

        # 3. Category filtered search
        travel_results = await store.search_memories(
            query="vacation destinations",
            top_k=5,
            user_id="user_ram",
            category="travel",
        )
        assert len(travel_results) == 1
        assert travel_results[0]["id"] == "mem_travel"

        await store.close()


@pytest.mark.asyncio
async def test_vector_store_user_isolation_and_deletion():
    """Verifies that memories of different users are isolated and deletion works."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        store = SemanticVectorStore(persist_dir=tmpdir, collection_name="test_isolation")
        await store.initialize()

        # Add memory for User A
        await store.add_memory(
            memory_id="mem_a",
            text="User A is studying astrophysics and astronomy at university",
            metadata={"user_id": "user_alice", "category": "education"},
        )

        # Add memory for User B
        await store.add_memory(
            memory_id="mem_b",
            text="User B is learning classical Carnatic vocal music in Chennai",
            metadata={"user_id": "user_bob", "category": "music"},
        )

        # Query User A with education query
        res_alice = await store.search_memories(query="what astrophysics courses am I studying?", user_id="user_alice")
        assert len(res_alice) == 1
        assert res_alice[0]["id"] == "mem_a"

        # Query User B
        res_bob = await store.search_memories(query="what classical music am I learning?", user_id="user_bob")
        assert len(res_bob) == 1
        assert res_bob[0]["id"] == "mem_b"

        # Verify User A's search does not return User B's memories
        res_cross = await store.search_memories(query="classical vocal music", user_id="user_alice")
        assert len(res_cross) == 0

        # Delete User A's memory
        deleted = await store.delete_memory("mem_a")
        assert deleted is True

        res_alice_after = await store.search_memories(query="astrophysics", user_id="user_alice")
        assert len(res_alice_after) == 0

        # User B still has their memory intact
        assert await store.count(user_id="user_bob") == 1

        await store.close()
