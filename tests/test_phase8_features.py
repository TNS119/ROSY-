"""
Automated Verification Suite for Phase 8:
- Productivity Tool Calling Suite (Gmail, Calendar, To-Do List)
- Cloud-Hosted Virtual Browser Sandboxes (CDP & noVNC endpoints)
- High-DPI Sub-Region Zoom OCR (Supersampling & Price Grid Localization)
- Dual-Layer Integration (ADK Root Agent tools + DDAE Fast-Path Actuation)
"""

import pytest
import asyncio
from PIL import Image, ImageDraw

from backend.tools.productivity_tools import (
    todo_add_task,
    todo_list_tasks,
    todo_complete_task,
    todo_delete_task,
    calendar_list_events,
    calendar_create_event,
    calendar_check_availability,
    gmail_read_inbox,
    gmail_search_emails,
    gmail_draft_email,
    gmail_send_email,
)
from backend.tools.subregion_ocr import (
    crop_and_enhance_subregion,
    parse_price_grid_heuristic,
    browser_subregion_zoom_ocr,
)
from backend.actuation.sandbox_browser import (
    get_sandbox_manager,
    CloudBrowserSandboxManager,
)
from backend.tools.desktop_tools import detect_desktop_actuation
from backend.agent.rosy_agent import root_agent


def test_todo_suite_crud():
    """Verifies complete To-Do task lifecycle (create, read, complete, delete)."""
    # 1. Add Task
    add_res = todo_add_task("Prepare Phase 8 executive briefing", priority="high", due_date="2026-11-25")
    assert add_res["status"] == "success"
    task_id = add_res["task_id"]
    assert task_id > 0

    # 2. List Tasks
    list_res = todo_list_tasks(status="pending")
    assert list_res["status"] == "success"
    matching = [t for t in list_res["tasks"] if t["id"] == task_id]
    assert len(matching) == 1
    assert matching[0]["priority"] == "high"

    # 3. Complete Task
    comp_res = todo_complete_task(str(task_id))
    assert comp_res["status"] == "success"

    # 4. Verify completed
    list_comp = todo_list_tasks(status="completed")
    comp_matches = [t for t in list_comp["tasks"] if t["id"] == task_id]
    assert len(comp_matches) == 1

    # 5. Delete Task
    del_res = todo_delete_task(str(task_id))
    assert del_res["status"] == "success"


def test_calendar_suite():
    """Verifies Calendar scheduling, listing, and availability checking."""
    # 1. Create Event
    ev_res = calendar_create_event(
        title="ROSY Multimodal Sprint Review",
        start_time="2026-11-26 15:00",
        end_time="2026-11-26 16:00",
        description="Demo of Gmail, Calendar, and Sub-Region Zoom OCR",
        location="Virtual Google Meet",
    )
    assert ev_res["status"] == "success"
    assert ev_res["event_id"] > 0

    # 2. List Events
    list_res = calendar_list_events(days_ahead=7, query="Sprint Review")
    assert list_res["status"] == "success"
    assert any("Sprint Review" in e["title"] for e in list_res["events"])

    # 3. Check Availability
    avail_res = calendar_check_availability("2026-11-26")
    assert avail_res["status"] == "success"
    assert len(avail_res["busy_slots"]) >= 1


def test_gmail_suite():
    """Verifies Gmail inbox reading, search, draft creation, and sending."""
    # 1. Read Inbox
    inbox_res = gmail_read_inbox(max_results=5)
    assert inbox_res["status"] == "success"
    assert len(inbox_res["emails"]) >= 1

    # 2. Search
    search_res = gmail_search_emails("ROSY")
    assert search_res["status"] == "success"

    # 3. Draft Email
    draft_res = gmail_draft_email(
        to="architect@rosy.internal",
        subject="Phase 8 Productivity Architecture",
        body="All Gmail, Calendar, and To-Do tools are operational.",
    )
    assert draft_res["status"] == "success"
    assert draft_res["draft_id"] > 0

    # 4. Send Email
    send_res = gmail_send_email(
        to="stakeholder@company.com",
        subject="Release Update",
        body="Phase 8 has been integrated with dual-layer native and DDAE support.",
    )
    assert send_res["status"] == "success"
    assert send_res["sent_id"] > 0


def test_subregion_zoom_ocr():
    """Verifies high-DPI image supersampling and optical grid parsing."""
    # 1. Synthetic test canvas
    img = Image.new("RGB", (400, 200), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 50, 250, 150], fill=(240, 240, 240))

    # 2. Crop and supersample with Lanczos
    box = {"x": 50, "y": 50, "width": 200, "height": 100}
    enhanced = crop_and_enhance_subregion(img, box=box, zoom_factor=2.0)
    assert enhanced.width == 400
    assert enhanced.height == 200

    # 3. Test price grid parsing
    sample_ocr_text = (
        "Apple iPhone 15 Pro Max 256GB\n"
        "$1,199.00 $1,299.00 8% off 4.9 out of 5 stars\n"
        "Samsung Galaxy S24 Ultra\n"
        "$1,299.00 $1,419.00 12% off 4.7 out of 5 stars\n"
    )
    parsed_rows = parse_price_grid_heuristic(sample_ocr_text)
    assert len(parsed_rows) == 2
    assert parsed_rows[0]["price"] == "$1,199.00"
    assert parsed_rows[0]["discount"] == "8% off"
    assert parsed_rows[1]["price"] == "$1,299.00"


@pytest.mark.asyncio
async def test_subregion_zoom_ocr_async_tool():
    """Verifies async tool fails explicitly with clear reason when no image source is available (zero fake fallback)."""
    res = await browser_subregion_zoom_ocr(zoom_factor=2.0)
    assert res["status"] == "error"
    assert res["error_code"] == "NO_IMAGE_SOURCE"
    assert "no active browser page or screenshot image" in res["error"].lower()
    assert res["structured_grid"] == []


@pytest.mark.asyncio
async def test_cloud_browser_sandbox_manager():
    """Verifies Cloud-Hosted Virtual Browser Sandbox orchestration."""
    mgr = get_sandbox_manager()
    session = await mgr.create_sandbox("session-test-p8", user_id="test_user")

    assert session.session_id == "session-test-p8"
    assert "9222" in session.cdp_endpoint
    assert "6080" in session.novnc_url
    assert session.status == "ready"

    # Terminate sandbox
    terminated = await mgr.terminate_sandbox("session-test-p8")
    assert terminated is True

    # Check non-existent
    non_existent = await mgr.get_sandbox("session-test-p8")
    assert non_existent is None


def test_ddae_actuation_detection_phase8():
    """Verifies user spoken intent routing for all Phase 8 capabilities."""
    assert detect_desktop_actuation("check my calendar") == ("calendar_list", "")
    assert detect_desktop_actuation("what's on my calendar") == ("calendar_list", "")

    assert detect_desktop_actuation("what are my tasks") == ("todo_list", "")
    assert detect_desktop_actuation("check my todo list") == ("todo_list", "")
    act, task_arg = detect_desktop_actuation("add task Review Documentation to my todo list")
    assert act == "todo_add"
    assert task_arg.lower() == "review documentation"

    assert detect_desktop_actuation("check my emails") == ("gmail_inbox", "")
    assert detect_desktop_actuation("read my inbox") == ("gmail_inbox", "")
    assert detect_desktop_actuation("search emails for invoices") == ("gmail_search", "invoices")

    assert detect_desktop_actuation("zoom in on this grid") == ("subregion_ocr", "")
    assert detect_desktop_actuation("read this price grid") == ("subregion_ocr", "")


def test_agent_tool_registration():
    """Verifies all Phase 8 tools are registered in the ADK root agent."""
    tool_names = set()
    for t in root_agent.tools:
        name = getattr(t, "name", None) or getattr(t, "__name__", str(t))
        tool_names.add(name)

    # Check Productivity tools registered
    assert "todo_add_task" in tool_names
    assert "todo_list_tasks" in tool_names
    assert "calendar_list_events" in tool_names
    assert "calendar_create_event" in tool_names
    assert "gmail_read_inbox" in tool_names
    assert "gmail_draft_email" in tool_names

    # Check OCR tools registered
    assert "browser_subregion_zoom_ocr" in tool_names
