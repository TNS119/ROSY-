"""
ROSY First-Run Onboarding, Permissions & API Key Configuration Routes.
Handles new-user setup, live Gemini API key validation, Windows autostart
registration, and Playwright Chromium readiness checks.
"""

import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.config.paths import (
    get_env_path,
    get_onboarding_state_path,
    is_appdata_mode,
)

logger = logging.getLogger("rosy.onboarding")

router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])

DEFAULT_PERMISSIONS = {
    "microphone": True,
    "screen_vision": True,
    "browser_automation": True,
    "desktop_actuation": True,
    "autostart": False,
}


class ValidateKeyRequest(BaseModel):
    gemini_api_key: str


class CompleteOnboardingRequest(BaseModel):
    gemini_api_key: Optional[str] = None
    live_model: str = "gemini-3.1-flash-live-preview"
    permissions: Dict[str, bool] = DEFAULT_PERMISSIONS.copy()


def _is_playwright_chromium_ready() -> bool:
    """Checks whether Playwright Chromium binary is already installed locally."""
    try:
        from playwright.sync_api import sync_playwright  # noqa: F401
        local_app = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
        pw_cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", str(local_app / "ms-playwright")))
        if pw_cache.exists():
            for p in pw_cache.iterdir():
                if p.is_dir() and "chromium" in p.name.lower():
                    return True
    except Exception:
        pass
    return False


def load_onboarding_state() -> Dict[str, Any]:
    """Loads onboarding state from disk, preserving dev-mode auto-completion."""
    state_path = get_onboarding_state_path()
    has_key = bool(os.getenv("GEMINI_API_KEY", "").strip())

    if state_path.exists():
        try:
            data = json.loads(state_path.read_text(encoding="utf-8"))
            perms = {**DEFAULT_PERMISSIONS, **data.get("permissions", {})}
            return {
                "onboarding_complete": bool(data.get("onboarding_complete", False)) and has_key,
                "has_api_key": has_key,
                "model": os.getenv("LIVE_MODEL", "gemini-3.1-flash-live-preview"),
                "permissions": perms,
                "playwright_ready": _is_playwright_chromium_ready(),
            }
        except Exception as e:
            logger.warning(f"Failed to parse onboarding state: {e}")

    # In local source dev mode, if GEMINI_API_KEY is already set in .env, do not block dev flow
    auto_complete = (not is_appdata_mode()) and has_key
    return {
        "onboarding_complete": auto_complete,
        "has_api_key": has_key,
        "model": os.getenv("LIVE_MODEL", "gemini-3.1-flash-live-preview"),
        "permissions": DEFAULT_PERMISSIONS.copy(),
        "playwright_ready": _is_playwright_chromium_ready(),
    }


def is_permission_enabled(permission_name: str) -> bool:
    """Checks whether a specific capability permission is granted."""
    state = load_onboarding_state()
    return bool(state.get("permissions", {}).get(permission_name, True))


def _write_env_values(updates: Dict[str, str]) -> None:
    """Upserts key=value pairs into the active .env file without clobbering unrelated keys."""
    env_path = get_env_path()
    env_path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    seen = set()
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue
        key = line.split("=", 1)[0].strip()
        if key in updates:
            new_lines.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            new_lines.append(line)

    for key, val in updates.items():
        if key not in seen:
            new_lines.append(f"{key}={val}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def _configure_windows_autostart(enabled: bool) -> None:
    """Registers or removes HKCU Windows Run entry when running on Windows."""
    if os.name != "nt":
        return
    try:
        import winreg
        run_key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key_path, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"'
                else:
                    repo_root = Path(__file__).resolve().parents[2]
                    cmd = f'"{sys.executable}" "{repo_root / "run_desktop.py"}"'
                winreg.SetValueEx(key, "ROSY", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, "ROSY")
                except FileNotFoundError:
                    pass
    except Exception as e:
        logger.warning(f"Windows autostart registry note: {e}")


@router.get("/status")
async def get_onboarding_status():
    return load_onboarding_state()


@router.post("/validate-key")
async def validate_gemini_key(req: ValidateKeyRequest):
    key = (req.gemini_api_key or "").strip()
    if not key:
        return {"valid": False, "error": "API key cannot be empty."}

    def _check_sync():
        from google import genai
        client = genai.Client(api_key=key)
        # Lightweight models list check to confirm key authentication
        models = list(client.models.list(config={"page_size": 1}))
        return len(models) >= 0

    try:
        await asyncio.to_thread(_check_sync)
        return {"valid": True}
    except Exception as e:
        return {"valid": False, "error": str(e)}


@router.post("/complete")
async def complete_onboarding(req: CompleteOnboardingRequest):
    existing_key = os.getenv("GEMINI_API_KEY", "").strip()
    api_key = (req.gemini_api_key or existing_key).strip()
    if not api_key:
        raise HTTPException(status_code=400, detail="A valid GEMINI_API_KEY is required.")

    live_model = (req.live_model or "gemini-3.1-flash-live-preview").strip()
    _write_env_values({"GEMINI_API_KEY": api_key, "LIVE_MODEL": live_model})
    os.environ["GEMINI_API_KEY"] = api_key
    os.environ["LIVE_MODEL"] = live_model

    perms = {**DEFAULT_PERMISSIONS, **(req.permissions or {})}
    state_path = get_onboarding_state_path()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps({"onboarding_complete": True, "permissions": perms}, indent=2),
        encoding="utf-8",
    )

    _configure_windows_autostart(bool(perms.get("autostart", False)))
    logger.info("ROSY first-run onboarding completed and persisted.")
    return {"status": "success", "onboarding_complete": True, "permissions": perms}


@router.post("/install-browser")
async def install_playwright_browser():
    if _is_playwright_chromium_ready():
        return {"status": "ready", "message": "Chromium is already installed."}

    def _install_sync():
        import subprocess
        res = subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            capture_output=True,
            text=True,
            timeout=300,
        )
        return res.returncode, res.stdout, res.stderr

    try:
        code, out, err = await asyncio.to_thread(_install_sync)
        if code == 0:
            return {"status": "ready", "message": "Chromium installed successfully."}
        return {"status": "error", "message": err or out or "Installation failed."}
    except Exception as e:
        return {"status": "error", "message": str(e)}
