"""
ROSY Memory Architecture - Abstract Base Interfaces
Defines abstract contracts for Tier 1 (SQL), Tier 2 (Vector), and Tier 3 (Memory Bank).
Enables seamless switching between local desktop storage and cloud providers (Supabase, PostgreSQL, Qdrant).
"""

from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserProfileModel(BaseModel):
    user_id: str
    name: str = "Boss"
    title: str = "Boss"
    preferred_language: str = "en"
    city: str = "Hyderabad"
    created_at: datetime = Field(default_factory=_utcnow)
    last_seen: datetime = Field(default_factory=_utcnow)


class UserFactModel(BaseModel):
    id: Optional[int] = None
    user_id: str
    category: str = "preference"  # 'personal', 'preference', 'hardware', 'work'
    key: str
    value: str
    importance: int = 5  # Scale 1-10
    source_turn: str = ""
    updated_at: datetime = Field(default_factory=_utcnow)
    is_active: bool = True


class SessionLogModel(BaseModel):
    session_id: str
    user_id: str
    started_at: datetime = Field(default_factory=_utcnow)
    ended_at: Optional[datetime] = None
    turn_count: int = 0
    summary: str = ""


class BaseSQLStore(ABC):
    """Abstract Interface for Tier 1: Deterministic Structured Facts."""

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize database schema, connection pools, and tables."""
        pass

    @abstractmethod
    async def get_or_create_profile(
        self, user_id: str, default_name: str = "Boss", default_title: str = "Boss"
    ) -> UserProfileModel:
        """Retrieve user profile or create initial record if new."""
        pass

    @abstractmethod
    async def update_profile(self, user_id: str, **kwargs) -> UserProfileModel:
        """Update fields on the user profile."""
        pass

    @abstractmethod
    async def set_fact(
        self,
        user_id: str,
        key: str,
        value: str,
        category: str = "preference",
        importance: int = 5,
        source_turn: str = "",
    ) -> UserFactModel:
        """Store or update a deterministic user fact."""
        pass

    @abstractmethod
    async def get_fact(self, user_id: str, key: str) -> Optional[UserFactModel]:
        """Retrieve a specific fact by key."""
        pass

    @abstractmethod
    async def get_all_facts(
        self, user_id: str, category: Optional[str] = None
    ) -> List[UserFactModel]:
        """Retrieve all active facts for a user, optionally filtered by category."""
        pass

    @abstractmethod
    async def delete_fact(self, user_id: str, key: str) -> bool:
        """Soft-delete or remove a fact by key."""
        pass

    @abstractmethod
    async def record_session(
        self, session_id: str, user_id: str, turn_count: int = 0, summary: str = ""
    ) -> SessionLogModel:
        """Log a completed session record."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Safely dispose of connection pools and active sessions."""
        pass


class BaseVectorStore(ABC):
    """Abstract Interface for Tier 2: Semantic Vector Retrieval."""

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize vector collection / indices."""
        pass

    @abstractmethod
    async def add_memory(self, memory_id: str, text: str, metadata: Dict[str, Any]) -> None:
        """Embed and store an unstructured episodic memory."""
        pass

    @abstractmethod
    async def search_memories(
        self, query: str, top_k: int = 3, user_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Perform semantic cosine-similarity search for top-k matching memories."""
        pass

    @abstractmethod
    async def delete_memory(self, memory_id: str) -> bool:
        """Remove a memory by ID."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Safely close vector database connection."""
        pass


class BaseMemoryBank(ABC):
    """Abstract Interface for Tier 3: Asynchronous Episodic Memory Distillation."""

    @abstractmethod
    async def distill_session(
        self, session_id: str, user_id: str, transcript: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """Asynchronously distill conversational transcript into core learnings and facts."""
        pass
