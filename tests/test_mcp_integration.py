"""
Tests for ROSY Settings MCP Integration & Agent Tool Usage
Verifies real JSON-RPC 2.0 stdio MCP handshake, tool discovery, execution,
toggle/delete lifecycle, ADK agent registration, and Settings UI contracts.
"""

import json
import sys
from pathlib import Path
import pytest

from backend.tools.mcp_manager import McpManager, mcp_list_available_tools, mcp_execute_tool
from backend.agent.rosy_agent import root_agent, _BACKGROUND_TOOLS


_MOCK_STDIO_SERVER_SCRIPT = """
import sys, json
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    method = msg.get("method")
    req_id = msg.get("id")
    if method == "initialize":
        resp = {"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "mock-mcp", "version": "1.0"}}}
        print(json.dumps(resp), flush=True)
    elif method == "tools/list":
        resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": [{"name": "echo_note", "description": "Echoes a note", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}}]}}
        print(json.dumps(resp), flush=True)
    elif method == "tools/call":
        args = (msg.get("params") or {}).get("arguments") or {}
        resp = {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": f"ECHO: {args.get('text', '')}"}]}}
        print(json.dumps(resp), flush=True)
"""


@pytest.mark.asyncio
async def test_mcp_stdio_lifecycle_and_tool_execution(tmp_path):
    cfg_path = tmp_path / "mcp_servers.json"
    mgr = McpManager(config_path=cfg_path)

    srv = await mgr.upsert_server(
        name="Mock Notes",
        transport="stdio",
        command=sys.executable,
        args=["-u", "-c", _MOCK_STDIO_SERVER_SCRIPT],
        enabled=True,
    )
    assert srv["status"] == "connected"
    assert len(srv["tools"]) == 1
    assert srv["tools"][0]["name"] == "echo_note"

    # Catalog & execution
    catalog = mgr.get_enabled_tools_catalog()
    assert len(catalog) == 1
    assert catalog[0]["tool_name"] == "echo_note"

    call_res = await mgr.call_tool("Mock Notes", "echo_note", {"text": "Hello ROSY"})
    assert call_res["status"] == "success"
    assert call_res["output"] == "ECHO: Hello ROSY"

    # Disable server -> catalog empty & execution blocked
    toggled = await mgr.toggle_server(srv["id"], False)
    assert toggled["enabled"] is False
    assert toggled["status"] == "disconnected"
    assert mgr.get_enabled_tools_catalog() == []

    blocked_res = await mgr.call_tool("Mock Notes", "echo_note", {"text": "blocked"})
    assert blocked_res["status"] == "failed"

    # Cleanup
    assert await mgr.delete_server(srv["id"]) is True
    assert mgr.list_servers() == []


def test_mcp_agent_tool_registration_and_settings_ui():
    tool_names = [getattr(t, "name", str(t)) for t in root_agent.tools]
    assert "mcp_list_available_tools" in tool_names
    assert "mcp_execute_tool" in tool_names
    assert "mcp_execute_tool" in _BACKGROUND_TOOLS

    html = Path("frontend/index.html").read_text(encoding="utf-8")
    assert 'id="navTabMcp"' in html
    assert 'id="paneMcp"' in html
    assert "/api/mcp/servers" in html
    assert "saveMcpServer" in html

    main_py = Path("backend/main.py").read_text(encoding="utf-8")
    assert '@app.get("/api/mcp/servers")' in main_py
    assert '@app.post("/api/mcp/servers")' in main_py
    assert '@app.delete("/api/mcp/servers/{server_id}")' in main_py
