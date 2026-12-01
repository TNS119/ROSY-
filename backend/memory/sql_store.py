"""
ROSY Memory Architecture - Tier 1: Relational SQL Store
Provides ACID-compliant, deterministic recall for user identity, preferences, and structured facts.
Defaults to local embedded SQLite (zero external dependencies) and seamlessly supports cloud
PostgreSQL / Supabase via SQLAlchemy async connection strings.
"""

import os
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pathlib import Path


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
    AsyncEngine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import (
    String,
    Integer,
    Boolean,
    DateTime,
    Text,
    ForeignKey,
    select,
    update,
    delete,
)

from backend.memory.base import (
    BaseSQLStore,
    UserProfileModel,
    UserFactModel,
    SessionLogModel,
)

logger = logging.getLogger("rosy.memory.sql")


# 1. SQLAlchemy Declarative Base & ORM Table Models
class Base(DeclarativeBase):
    pass


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), default="Boss")
    title: Mapped[str] = mapped_column(String(64), default="Boss")
    preferred_language: Mapped[str] = mapped_column(String(16), default="en")
    city: Mapped[str] = mapped_column(String(128), default="Hyderabad")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow)

    def to_model(self) -> UserProfileModel:
        return UserProfileModel(
            user_id=self.user_id,
            name=self.name,
            title=self.title,
            preferred_language=self.preferred_language,
            city=self.city,
            created_at=self.created_at,
            last_seen=self.last_seen,
        )


class UserFact(Base):
    __tablename__ = "user_facts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("user_profiles.user_id"), index=True)
    category: Mapped[str] = mapped_column(String(64), default="preference", index=True)
    key: Mapped[str] = mapped_column(String(128), index=True)
    value: Mapped[str] = mapped_column(Text)
    importance: Mapped[int] = mapped_column(Integer, default=5)
    source_turn: Mapped[str] = mapped_column(String(256), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    def to_model(self) -> UserFactModel:
        return UserFactModel(
            id=self.id,
            user_id=self.user_id,
            category=self.category,
            key=self.key,
            value=self.value,
            importance=self.importance,
            source_turn=self.source_turn,
            updated_at=self.updated_at,
            is_active=self.is_active,
        )


class SessionLog(Base):
    __tablename__ = "session_history"

    session_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("user_profiles.user_id"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str] = mapped_column(Text, default="")

    def to_model(self) -> SessionLogModel:
        return SessionLogModel(
            session_id=self.session_id,
            user_id=self.user_id,
            started_at=self.started_at,
            ended_at=self.ended_at,
            turn_count=self.turn_count,
            summary=self.summary,
        )


# 2. Relational SQL Store Implementation
class RelationalSQLStore(BaseSQLStore):
    """
    Async Relational Store managing deterministic user facts.
    Local Default: sqlite+aiosqlite:///backend/data/rosy_memory.db
    Cloud Production: postgresql+asyncpg://... (via DATABASE_URL environment variable)
    """

    def __init__(self, database_url: Optional[str] = None):
        if not database_url:
            env_url = os.getenv("DATABASE_URL")
            if env_url:
                # Handle postgres:// vs postgresql+asyncpg:// normalization if deploying to Heroku/Render/Supabase
                if env_url.startswith("postgres://"):
                    env_url = env_url.replace("postgres://", "postgresql+asyncpg://", 1)
                elif env_url.startswith("postgresql://") and not env_url.startswith("postgresql+asyncpg://"):
                    env_url = env_url.replace("postgresql://", "postgresql+asyncpg://", 1)
                database_url = env_url
            else:
                # Default local standalone SQLite file
                repo_root = Path(__file__).resolve().parent.parent.parent
                data_dir = repo_root / "backend" / "data"
                data_dir.mkdir(parents=True, exist_ok=True)
                db_path = data_dir / "rosy_memory.db"
                database_url = f"sqlite+aiosqlite:///{db_path}"

        self.database_url = database_url
        self._is_sqlite = "sqlite" in self.database_url
        self._engine: Optional[AsyncEngine] = None
        self._sessionmaker: Optional[async_sessionmaker[AsyncSession]] = None
        self._initialized = False

    async def initialize(self) -> None:
        """Configures connection pool, initializes tables, and tests connectivity."""
        if self._initialized and self._engine:
            return

        logger.info(f"💾 Initializing RelationalSQLStore with URL: {self._mask_url(self.database_url)}")

        connect_args = {}
        if self._is_sqlite:
            # Enable SQLite foreign key constraints and fast WAL mode
            connect_args = {"check_same_thread": False}

        self._engine = create_async_engine(
            self.database_url,
            connect_args=connect_args,
            echo=False,
            future=True,
        )

        self._sessionmaker = async_sessionmaker(
            bind=self._engine,
            expire_on_commit=False,
            class_=AsyncSession,
        )

        # Create tables automatically on startup
        async with self._engine.begin() as conn:
            if self._is_sqlite:
                from sqlalchemy import text
                await conn.execute(text("PRAGMA journal_mode=WAL;"))
                await conn.execute(text("PRAGMA foreign_keys=ON;"))
            await conn.run_sync(Base.metadata.create_all)

        self._initialized = True
        logger.info("✅ RelationalSQLStore schema ready and verified.")

    async def get_or_create_profile(
        self, user_id: str, default_name: str = "Boss", default_title: str = "Boss"
    ) -> UserProfileModel:
        """Retrieves user profile or initializes a new default profile."""
        if not self._initialized:
            await self.initialize()

        async with self._sessionmaker() as session:
            stmt = select(UserProfile).where(UserProfile.user_id == user_id)
            res = await session.execute(stmt)
            profile = res.scalar_one_or_none()

            if profile is None:
                profile = UserProfile(
                    user_id=user_id,
                    name=default_name,
                    title=default_title,
                    preferred_language="en",
                    city="Hyderabad",
                    created_at=_utcnow(),
                    last_seen=_utcnow(),
                )
                session.add(profile)
                await session.commit()
                await session.refresh(profile)
                logger.info(f"👤 Created initial profile for user: '{user_id}' ({default_name})")
            else:
                profile.last_seen = _utcnow()
                await session.commit()

            return profile.to_model()

    async def update_profile(self, user_id: str, **kwargs) -> UserProfileModel:
        """Updates attributes on a user profile (e.g. preferred_language, city, title)."""
        if not self._initialized:
            await self.initialize()

        async with self._sessionmaker() as session:
            stmt = select(UserProfile).where(UserProfile.user_id == user_id)
            res = await session.execute(stmt)
            profile = res.scalar_one_or_none()

            if profile is None:
                profile = UserProfile(user_id=user_id)
                session.add(profile)

            for k, v in kwargs.items():
                if hasattr(profile, k) and v is not None:
                    setattr(profile, k, v)

            profile.last_seen = _utcnow()
            await session.commit()
            await session.refresh(profile)
            logger.info(f"👤 Updated profile attributes for user: '{user_id}': {kwargs}")
            return profile.to_model()

    async def set_fact(
        self,
        user_id: str,
        key: str,
        value: str,
        category: str = "preference",
        importance: int = 5,
        source_turn: str = "",
    ) -> UserFactModel:
        """
        Stores or updates a deterministic user fact.
        Guarantees that a user profile exists first to preserve foreign key integrity.
        """
        if not self._initialized:
            await self.initialize()

        # Ensure profile exists
        await self.get_or_create_profile(user_id)

        clean_key = key.strip().lower()
        clean_val = value.strip()

        async with self._sessionmaker() as session:
            # Check for existing active fact with same key
            stmt = select(UserFact).where(
                UserFact.user_id == user_id,
                UserFact.key == clean_key,
                UserFact.is_active == True,
            )
            res = await session.execute(stmt)
            existing = res.scalar_one_or_none()

            if existing:
                existing.value = clean_val
                existing.category = category
                existing.importance = max(1, min(10, importance))
                existing.source_turn = source_turn
                existing.updated_at = _utcnow()
                await session.commit()
                await session.refresh(existing)
                logger.info(f"📝 Updated existing fact [{clean_key}] = '{clean_val}' for user '{user_id}'")
                return existing.to_model()
            else:
                new_fact = UserFact(
                    user_id=user_id,
                    category=category,
                    key=clean_key,
                    value=clean_val,
                    importance=max(1, min(10, importance)),
                    source_turn=source_turn,
                    updated_at=_utcnow(),
                    is_active=True,
                )
                session.add(new_fact)
                await session.commit()
                await session.refresh(new_fact)
                logger.info(f"✨ Stored new fact [{clean_key}] = '{clean_val}' for user '{user_id}'")
                return new_fact.to_model()

    async def get_fact(self, user_id: str, key: str) -> Optional[UserFactModel]:
        """Retrieves a single active fact by key."""
        if not self._initialized:
            await self.initialize()

        clean_key = key.strip().lower()
        async with self._sessionmaker() as session:
            stmt = select(UserFact).where(
                UserFact.user_id == user_id,
                UserFact.key == clean_key,
                UserFact.is_active == True,
            )
            res = await session.execute(stmt)
            fact = res.scalar_one_or_none()
            return fact.to_model() if fact else None

    async def get_all_facts(
        self, user_id: str, category: Optional[str] = None
    ) -> List[UserFactModel]:
        """Retrieves all active facts for a user, optionally filtered by category."""
        if not self._initialized:
            await self.initialize()

        async with self._sessionmaker() as session:
            conditions = [UserFact.user_id == user_id, UserFact.is_active == True]
            if category:
                conditions.append(UserFact.category == category)

            stmt = select(UserFact).where(*conditions).order_by(UserFact.importance.desc(), UserFact.updated_at.desc())
            res = await session.execute(stmt)
            facts = res.scalars().all()
            return [f.to_model() for f in facts]

    async def delete_fact(self, user_id: str, key: str) -> bool:
        """Soft-deletes a fact by marking is_active = False."""
        if not self._initialized:
            await self.initialize()

        clean_key = key.strip().lower()
        async with self._sessionmaker() as session:
            stmt = (
                update(UserFact)
                .where(UserFact.user_id == user_id, UserFact.key == clean_key, UserFact.is_active == True)
                .values(is_active=False, updated_at=_utcnow())
            )
            res = await session.execute(stmt)
            await session.commit()
            deleted = res.rowcount > 0
            if deleted:
                logger.info(f"🗑️ Deactivated fact [{clean_key}] for user '{user_id}'")
            return deleted

    async def record_session(
        self, session_id: str, user_id: str, turn_count: int = 0, summary: str = ""
    ) -> SessionLogModel:
        """Records session start/completion details."""
        if not self._initialized:
            await self.initialize()

        # Ensure user profile exists
        await self.get_or_create_profile(user_id)

        async with self._sessionmaker() as session:
            stmt = select(SessionLog).where(SessionLog.session_id == session_id)
            res = await session.execute(stmt)
            session_rec = res.scalar_one_or_none()

            if session_rec:
                session_rec.ended_at = _utcnow()
                session_rec.turn_count = turn_count
                session_rec.summary = summary
                await session.commit()
                await session.refresh(session_rec)
                return session_rec.to_model()
            else:
                new_session = SessionLog(
                    session_id=session_id,
                    user_id=user_id,
                    started_at=_utcnow(),
                    ended_at=_utcnow(),
                    turn_count=turn_count,
                    summary=summary,
                )
                session.add(new_session)
                await session.commit()
                await session.refresh(new_session)
                return new_session.to_model()

    async def close(self) -> None:
        """Disposes the database engine pool cleanly."""
        if self._engine:
            await self._engine.dispose()
            self._initialized = False
            logger.info("🔒 RelationalSQLStore engine disposed cleanly.")

    def _mask_url(self, url: str) -> str:
        """Masks database passwords for logging security."""
        if "@" in url:
            prefix, rest = url.split("://", 1)
            creds, host = rest.split("@", 1)
            return f"{prefix}://***:***@{host}"
        return url


# Module-level default singleton for easy application import
_sql_store_instance: Optional[RelationalSQLStore] = None


def get_sql_store(database_url: Optional[str] = None) -> RelationalSQLStore:
    """Returns global singleton instance of RelationalSQLStore."""
    global _sql_store_instance
    if _sql_store_instance is None:
        _sql_store_instance = RelationalSQLStore(database_url)
    return _sql_store_instance
