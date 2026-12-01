"""Tests for per-user AppData isolation and first-run onboarding endpoints."""

import json
import os
from pathlib import Path
from fastapi.testclient import TestClient


def test_appdata_path_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("ROSY_USE_APPDATA", "1")
    monkeypatch.setenv("APPDATA", str(tmp_path))

    from backend.config import paths

    assert paths.is_appdata_mode() is True
    assert paths.get_app_data_dir() == tmp_path / "ROSY"
    assert paths.get_env_path() == tmp_path / "ROSY" / ".env"
    assert paths.get_sqlite_db_path() == tmp_path / "ROSY" / "data" / "rosy_memory.db"
    assert paths.get_chroma_dir() == tmp_path / "ROSY" / "data" / "chroma_db"
    assert paths.get_productivity_db_path() == tmp_path / "ROSY" / "data" / "productivity.db"
    assert paths.get_onboarding_state_path() == tmp_path / "ROSY" / "onboarding.json"


def test_onboarding_flow_persists_env_and_permissions(tmp_path, monkeypatch):
    monkeypatch.setenv("ROSY_USE_APPDATA", "1")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    from backend.main import app

    client = TestClient(app)

    status_res = client.get("/api/onboarding/status")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert status_data["onboarding_complete"] is False
    assert status_data["has_api_key"] is False

    complete_res = client.post(
        "/api/onboarding/complete",
        json={
            "gemini_api_key": "test-key-12345",
            "live_model": "gemini-3.1-flash-live-preview",
            "permissions": {
                "microphone": True,
                "screen_vision": False,
                "browser_automation": True,
                "desktop_actuation": False,
                "autostart": False,
            },
        },
    )
    assert complete_res.status_code == 200
    assert complete_res.json()["onboarding_complete"] is True

    env_file = tmp_path / "ROSY" / ".env"
    assert env_file.exists()
    assert "GEMINI_API_KEY=test-key-12345" in env_file.read_text(encoding="utf-8")

    onboarding_file = tmp_path / "ROSY" / "onboarding.json"
    saved = json.loads(onboarding_file.read_text(encoding="utf-8"))
    assert saved["onboarding_complete"] is True
    assert saved["permissions"]["screen_vision"] is False
    assert saved["permissions"]["desktop_actuation"] is False

    status_after = client.get("/api/onboarding/status").json()
    assert status_after["onboarding_complete"] is True
    assert status_after["has_api_key"] is True
