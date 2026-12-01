"""
Centralized runtime path resolution for ROSY.
Isolates per-user config, logs, and databases in %APPDATA%/ROSY when packaged
as a standalone executable, while preserving repository paths during local dev.
"""

import os
import sys
from pathlib import Path


def get_repo_root() -> Path:
    """Returns the repository root directory."""
    return Path(__file__).resolve().parents[2]


def is_appdata_mode() -> bool:
    """Returns True when running frozen (.exe) or when ROSY_USE_APPDATA=1 is set."""
    return bool(getattr(sys, "frozen", False)) or os.environ.get("ROSY_USE_APPDATA") == "1"


def get_app_data_dir() -> Path:
    """Returns the per-user AppData directory (%APPDATA%/ROSY) or repo root in dev mode."""
    if is_appdata_mode():
        base = Path(os.environ.get("APPDATA", str(Path.home())))
        app_dir = base / "ROSY"
        app_dir.mkdir(parents=True, exist_ok=True)
        return app_dir
    return get_repo_root()


def get_env_path() -> Path:
    """Returns the active .env file path."""
    if is_appdata_mode():
        return get_app_data_dir() / ".env"
    return get_repo_root() / ".env"


def get_log_path() -> Path:
    """Returns the desktop runtime log path."""
    if is_appdata_mode():
        log_dir = get_app_data_dir() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        return log_dir / "rosy_desktop.log"
    return get_repo_root() / "rosy_desktop.log"


def get_data_dir() -> Path:
    """Returns the persistent data directory."""
    if is_appdata_mode():
        data_dir = get_app_data_dir() / "data"
    else:
        data_dir = get_repo_root() / "backend" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_sqlite_db_path() -> Path:
    """Returns the relational SQLite memory database path."""
    return get_data_dir() / "rosy_memory.db"


def get_chroma_dir() -> Path:
    """Returns the ChromaDB persistent directory path."""
    return get_data_dir() / "chroma_db"


def get_productivity_db_path() -> Path:
    """Returns the productivity SQLite database path."""
    if is_appdata_mode():
        return get_data_dir() / "productivity.db"
    prod_dir = get_repo_root() / "data"
    prod_dir.mkdir(parents=True, exist_ok=True)
    return prod_dir / "productivity.db"


def get_onboarding_state_path() -> Path:
    """Returns the onboarding & permissions state JSON path."""
    if is_appdata_mode():
        return get_app_data_dir() / "onboarding.json"
    return get_data_dir() / "onboarding.json"
