"""
ROSY Memory Subsystem Package
Exports the Tri-Tier Hybrid Memory components:
- Tier 1: RelationalSQLStore (Deterministic facts & user identity)
- Tier 2: SemanticVectorStore (Semantic knowledge & preference search)
- Tier 3: EpisodicMemoryBank (Episodic distillation & multi-session recall)
- Unified Facade: MemoryManager (Turn-1 prompt builder, recall/save tools, session consolidation)
"""

from backend.memory.base import (
    BaseSQLStore,
    BaseVectorStore,
    BaseMemoryBank,
    UserProfileModel,
    UserFactModel,
    SessionLogModel,
)
from backend.memory.sql_store import RelationalSQLStore, get_sql_store
from backend.memory.vector_store import SemanticVectorStore, get_vector_store
from backend.memory.memory_bank import EpisodicMemoryBank, get_memory_bank
from backend.memory.memory_manager import MemoryManager, get_memory_manager

__all__ = [
    "BaseSQLStore",
    "BaseVectorStore",
    "BaseMemoryBank",
    "UserProfileModel",
    "UserFactModel",
    "SessionLogModel",
    "RelationalSQLStore",
    "get_sql_store",
    "SemanticVectorStore",
    "get_vector_store",
    "EpisodicMemoryBank",
    "get_memory_bank",
    "MemoryManager",
    "get_memory_manager",
]
