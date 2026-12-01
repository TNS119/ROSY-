"""
Test suite for ROSY Security Permission Layer
Verifies multi-modal permission resolution via voice utterances and UI button callbacks,
and ensures sensitive desktop apps and browser closing are strictly guarded.
"""
import asyncio
import pytest
from backend.security.permission_guard import perm_guard, CRITICAL_BUTTON_KEYWORDS, SENSITIVE_DESKTOP_APPS
from backend.tools.desktop_tools import desktop_open_app
from backend.tools.browser_tools import browser_close

@pytest.mark.asyncio
async def test_permission_guard_voice_approval():
    dispatched = []
    perm_guard.set_dispatcher(lambda msg: dispatched.append(msg))

    # Request permission in background
    req_task = asyncio.create_task(
        perm_guard.request_permission(
            action="browser_close",
            description="Close all tabs permanently",
            details={"tabs": 3},
            timeout=5.0,
        )
    )

    await asyncio.sleep(0.05)
    assert perm_guard.has_pending() is True
    assert len(dispatched) == 1
    assert dispatched[0]["type"] == "permission_request"
    assert dispatched[0]["action"] == "browser_close"

    # Resolve via voice approval ("Yes, proceed")
    result = perm_guard.resolve_by_voice("Yes, proceed please!")
    assert result is True

    # Await future
    approved = await req_task
    assert approved is True
    assert perm_guard.has_pending() is False
    assert any(d.get("type") == "permission_resolved" and d.get("approved") is True for d in dispatched)

@pytest.mark.asyncio
async def test_permission_guard_voice_denial():
    dispatched = []
    perm_guard.set_dispatcher(lambda msg: dispatched.append(msg))

    req_task = asyncio.create_task(
        perm_guard.request_permission(
            action="browser_click",
            description="Click 'Delete Database'",
            details={"target": "Delete Database"},
            timeout=5.0,
        )
    )

    await asyncio.sleep(0.05)
    assert perm_guard.has_pending() is True

    # Resolve via voice denial ("No, cancel!")
    result = perm_guard.resolve_by_voice("No, cancel that right now!")
    assert result is False

    approved = await req_task
    assert approved is False
    assert perm_guard.has_pending() is False
    assert any(d.get("type") == "permission_resolved" and d.get("approved") is False for d in dispatched)

@pytest.mark.asyncio
async def test_permission_guard_ui_click_resolution():
    dispatched = []
    perm_guard.set_dispatcher(lambda msg: dispatched.append(msg))

    req_task = asyncio.create_task(
        perm_guard.request_permission(
            action="desktop_open_app",
            description="Launch Command Prompt",
            details={"app": "cmd"},
            timeout=5.0,
        )
    )

    await asyncio.sleep(0.05)
    req_id = dispatched[-1]["request_id"]

    # Resolve via UI approve click
    resolved = perm_guard.resolve_permission(req_id, approved=True)
    assert resolved is True

    approved = await req_task
    assert approved is True
    assert perm_guard.has_pending() is False

@pytest.mark.asyncio
async def test_sensitive_desktop_app_interception():
    dispatched = []
    perm_guard.set_dispatcher(lambda msg: dispatched.append(msg))

    # Calling desktop_open_app with "cmd" should trigger permission request
    app_task = asyncio.create_task(desktop_open_app(app_name="cmd"))

    await asyncio.sleep(0.05)
    assert perm_guard.has_pending() is True
    req_id = dispatched[-1]["request_id"]

    # User clicks Deny
    perm_guard.resolve_permission(req_id, approved=False)
    result = await app_task

    assert result["status"] == "denied"
    assert "Permission denied" in result["message"]

@pytest.mark.asyncio
async def test_permission_guard_timeout_auto_termination():
    dispatched = []
    perm_guard.set_dispatcher(lambda msg: dispatched.append(msg))

    # Request permission with a 0.2s timeout
    req_task = asyncio.create_task(
        perm_guard.request_permission(
            action="browser_close",
            description="Close all tabs permanently",
            details={"tabs": 2},
            timeout=0.2,
        )
    )

    await asyncio.sleep(0.05)
    assert perm_guard.has_pending() is True

    # User does NOT respond within the countdown period
    approved = await req_task
    assert approved is False
    assert perm_guard.has_pending() is False

    # Verify that a timeout resolution notice was dispatched to the client
    timeout_notices = [d for d in dispatched if d.get("type") == "permission_resolved" and d.get("reason") == "timeout"]
    assert len(timeout_notices) == 1
    assert timeout_notices[0]["approved"] is False
