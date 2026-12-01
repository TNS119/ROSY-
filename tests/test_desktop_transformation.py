"""
Unit & Integration Tests for ROSY Desktop Companion (Electron Native Architecture)
Verifies Electron DirectComposition geometry, zero-emoji tray typography,
audio AnalyserNode bindings, and widget HTTP endpoints.
"""

import os
import re
import json
from pathlib import Path
import pytest

from run_desktop import find_available_port


def test_electron_desktop_companion_specs():
    """Verifies that Electron Desktop Companion enforces transparent, frameless, and skipTaskbar invariants."""
    root_dir = Path(__file__).resolve().parents[1]
    main_js_file = root_dir / "desktop_electron" / "main.js"
    preload_js_file = root_dir / "desktop_electron" / "preload.js"
    pkg_json_file = root_dir / "desktop_electron" / "package.json"

    assert main_js_file.exists(), "desktop_electron/main.js must exist"
    assert preload_js_file.exists(), "desktop_electron/preload.js must exist"
    assert pkg_json_file.exists(), "desktop_electron/package.json must exist"

    main_content = main_js_file.read_text(encoding="utf-8")

    # Anti-Recurrence Invariants:
    assert "transparent: true" in main_content, "Companion window must configure transparent: true for DirectComposition"
    assert "frame: false" in main_content, "Companion window must be frameless"
    assert "skipTaskbar: true" in main_content, "Companion window must configure skipTaskbar: true (Zero taskbar footprint)"
    assert "enable-transparent-visuals" in main_content, "Electron must enable transparent visuals switch"
    assert "set-widget-size" in main_content, "Electron must handle set-widget-size IPC for dynamic sizing"
    assert "open-settings" in main_content, "Electron must handle open-settings IPC"

    preload_content = preload_js_file.read_text(encoding="utf-8")
    assert "toggle_controls_menu" in preload_content, "preload.js must expose toggle_controls_menu"
    assert "set_widget_size" in preload_content, "preload.js must expose set_widget_size"
    assert "get_companion_state" in preload_content, "preload.js must expose get_companion_state"
    assert "open_settings" in preload_content, "preload.js must expose open_settings"


def test_system_tray_zero_emojis_compliance():
    """Strictly enforces User Rule 4: System tray menus must have clean professional typography with zero emojis."""
    root_dir = Path(__file__).resolve().parents[1]
    main_js_file = root_dir / "desktop_electron" / "main.js"
    main_content = main_js_file.read_text(encoding="utf-8")

    # Extract all label properties in tray context menu
    tray_labels = re.findall(r"label:\s*['\"]([^'\"]+)['\"]", main_content)
    assert len(tray_labels) > 0, "Tray must define menu labels"

    emoji_pattern = re.compile(
        r"[\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2300-\u23ff]|[\u2b50-\u2b55]"
    )
    for label in tray_labels:
        assert not emoji_pattern.search(label), f"User Rule 4 Violation: Found emoji in tray label: '{label}'"


def test_companion_canvas_and_pcm_analyser_contract():
    """Verifies that pcm-player.js and companion.js implement the real-time audio visualizer contract."""
    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    pcm_player_file = frontend_dir / "public" / "pcm-player.js"
    companion_file = frontend_dir / "companion.js"
    widget_file = frontend_dir / "widget.html"

    assert pcm_player_file.exists(), "pcm-player.js must exist"
    assert companion_file.exists(), "companion.js must exist"
    assert widget_file.exists(), "widget.html must exist"

    pcm_content = pcm_player_file.read_text(encoding="utf-8")
    assert "createAnalyser" in pcm_content, "pcm-player.js must create an AnalyserNode"
    assert "getFrequencyData" in pcm_content, "pcm-player.js must expose getFrequencyData()"
    assert "getRMS" in pcm_content, "pcm-player.js must expose getRMS()"

    comp_content = companion_file.read_text(encoding="utf-8")
    assert "CompanionRenderer" in comp_content, "companion.js must define CompanionRenderer"
    assert "renderFogBed" in comp_content, "companion.js must render atmospheric volumetric fog bed"
    assert "renderAcousticRings" in comp_content, "companion.js must render voice-reactive acoustic rings"
    assert "renderSphericalCore" in comp_content, "companion.js must render spherical plasma core"
    assert "#38BDF8" in comp_content or "#7DD3FC" in comp_content, "companion.js must use sky-cyan palette"

    widget_content = widget_file.read_text(encoding="utf-8")
    assert 'id="companionCanvas"' in widget_content, "widget.html must contain companion canvas"
    assert 'id="messagePopup"' in widget_content, "widget.html must contain glassy message popup"
    assert 'id="roseContainer"' in widget_content, "widget.html must contain rose container"
    assert 'id="widgetDock"' not in widget_content, "widget.html must have dock removed per design specification"


def test_widget_side_menu_zero_emojis_compliance():
    """Strictly enforces User Rule 4 on widget context menu: clean professional labels without emojis."""
    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    menu_file = frontend_dir / "menu.html"
    content = menu_file.read_text(encoding="utf-8")

    # Check button and span labels in menu.html
    btn_labels = re.findall(r'<button[^>]*>(.*?)</button>', content, re.DOTALL)
    for raw_label in btn_labels:
        clean_label = re.sub(r'<[^>]+>', ' ', raw_label).strip()
        emoji_pattern = re.compile(
            r"[\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2300-\u23ff]|[\u2b50-\u2b55]"
        )
        assert not emoji_pattern.search(clean_label), f"User Rule 4 Violation: Found emoji in menu label: '{clean_label}'"


def test_widget_endpoint_and_assets():
    """Verifies that FastAPI serves widget.html, menu.html, and audio worklet assets."""
    from fastapi.testclient import TestClient
    from backend.main import app

    client = TestClient(app)

    res_w = client.get("/widget")
    assert res_w.status_code == 200
    assert "companionCanvas" in res_w.text

    res_m = client.get("/menu")
    assert res_m.status_code == 200
    assert "ROSY Controls" in res_m.text

    res_h = client.get("/api/health")
    assert res_h.status_code == 200
    assert res_h.json().get("status") == "healthy"


def test_find_available_port_and_conflict_avoidance():
    """Verifies port discovery functionality."""
    p1 = find_available_port(host="127.0.0.1", preferred_port=8000)
    assert p1 >= 8000


def test_unblockable_application_exit_contract():
    """Verifies that Electron and Python implement unblockable clean application exit (Anti-Recurrence)."""
    root_dir = Path(__file__).resolve().parents[1]
    main_js_file = root_dir / "desktop_electron" / "main.js"
    run_desktop_file = root_dir / "run_desktop.py"

    main_js = main_js_file.read_text(encoding="utf-8")
    assert "function exitAppCompletely()" in main_js, "main.js must define centralized exitAppCompletely()"
    assert "if (!isAppQuitting)" in main_js, "Window close handlers must check !isAppQuitting before e.preventDefault()"
    assert "tray.destroy()" in main_js, "exitAppCompletely must destroy tray icon immediately"
    assert "process.exit(0)" in main_js, "exitAppCompletely must include hard process exit fallback"
    assert "exitAppCompletely()" in main_js, "Tray and shortcuts must invoke exitAppCompletely()"

    run_py = run_desktop_file.read_text(encoding="utf-8")
    assert "cleanup_stale_electron_processes()" in run_py, "run_desktop.py must clean stale electron processes"
    assert "os._exit(0)" in run_py, "run_desktop.py must enforce os._exit(0) in shutdown block"


def test_anti_stub_wiring_and_bidirectional_sync_contracts():
    """
    Verifies that all controls (tray mute/standby, settings hub mute/adaptive/stats,
    and widget hardware mute) invoke real actuators and sync state bidirectionally.
    """
    root_dir = Path(__file__).resolve().parents[1]
    main_js = (root_dir / "desktop_electron" / "main.js").read_text(encoding="utf-8")
    index_html = (root_dir / "frontend" / "index.html").read_text(encoding="utf-8")
    widget_html = (root_dir / "frontend" / "widget.html").read_text(encoding="utf-8")
    main_js_frontend = (root_dir / "frontend" / "main.js").read_text(encoding="utf-8")

    # 1. Electron Tray must invoke real widget actuators and sync all windows
    assert "window.toggleMute" in main_js, "Tray mute must invoke window.toggleMute"
    assert "window.toggleStandby" in main_js, "Tray standby must invoke window.toggleStandby"
    assert "syncStateToAllWindows()" in main_js, "Tray actions must broadcast syncStateToAllWindows()"

    # 2. Widget must support explicit forceState parameter for toggleMute
    assert "window.toggleMute = function(forceState)" in widget_html, "Widget toggleMute must support forceState"

    # 3. Settings Hub must bind Mute, Adaptive, and State Sync
    assert "btnHubMute" in index_html, "Settings Hub must declare btnHubMute"
    assert "toggle_mute" in index_html, "Settings Hub must invoke toggle_mute"
    assert "btnAdaptiveToggle" in index_html, "Settings Hub must declare btnAdaptiveToggle"
    assert "toggleAdaptiveColor" in index_html, "Settings Hub must invoke toggleAdaptiveColor"
    assert "on_state_sync" in index_html, "Settings Hub must listen to on_state_sync"
    assert "/api/system/stats" in index_html, "Settings Hub must query real /api/system/stats"

    # 4. Settings Vision deck must notify Electron of camera/screen state changes
    assert "notify_state_update" in main_js_frontend, "Frontend main.js must notify Electron on vision state changes"


