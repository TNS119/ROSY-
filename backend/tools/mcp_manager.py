"""
ROSY Model Context Protocol (MCP) Client & Registry Manager
Provides zero-dependency JSON-RPC 2.0 MCP client support (Stdio & HTTP/SSE transports),
persistent server configuration, tool discovery, and non-blocking agent tool execution.
"""

import asyncio
import json
import logging
import os
import re
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("rosy.mcp")

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
MCP_CONFIG_PATH = DATA_DIR / "mcp_servers.json"


class _StdioMcpConnection:
    """Manages a persistent JSON-RPC 2.0 stdio subprocess connection to an MCP server."""

    def __init__(self, command: str, args: List[str], env: Optional[Dict[str, str]] = None):
        self.command = command
        self.args = args
        self.env = env or {}
        self.proc: Optional[asyncio.subprocess.Process] = None
        self._req_id = 0
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        merged_env = os.environ.copy()
        merged_env.update({str(k): str(v) for k, v in self.env.items()})
        creationflags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW on Windows
        self.proc = await asyncio.create_subprocess_exec(
            self.command,
            *self.args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=merged_env,
            creationflags=creationflags,
        )

    async def close(self) -> None:
        if self.proc and self.proc.returncode is None:
            try:
                self.proc.terminate()
                await asyncio.wait_for(self.proc.wait(), timeout=2.0)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
        self.proc = None

    async def request(self, method: str, params: Optional[Dict[str, Any]] = None, timeout: float = 15.0) -> Dict[str, Any]:
        async with self._lock:
            if not self.proc or self.proc.returncode is not None:
                await self.start()

            self._req_id += 1
            req_id = self._req_id
            payload = {"jsonrpc": "2.0", "id": req_id, "method": method}
            if params is not None:
                payload["params"] = params

            line = (json.dumps(payload) + "\n").encode("utf-8")
            assert self.proc.stdin is not None and self.proc.stdout is not None
            self.proc.stdin.write(line)
            await self.proc.stdin.drain()

            deadline = asyncio.get_running_loop().time() + timeout
            while True:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    raise TimeoutError(f"MCP stdio request '{method}' timed out after {timeout}s")
                raw = await asyncio.wait_for(self.proc.stdout.readline(), timeout=remaining)
                if not raw:
                    err_text = ""
                    if self.proc.stderr:
                        try:
                            err_bytes = await asyncio.wait_for(self.proc.stderr.read(1024), timeout=0.3)
                            err_text = err_bytes.decode("utf-8", errors="ignore").strip()
                        except Exception:
                            pass
                    raise ConnectionError(f"MCP stdio server closed stream ({err_text or 'EOF'})")
                text = raw.decode("utf-8", errors="ignore").strip()
                if not text:
                    continue
                try:
                    msg = json.loads(text)
                except json.JSONDecodeError:
                    continue
                if msg.get("id") == req_id:
                    if "error" in msg:
                        raise RuntimeError(f"MCP error: {msg['error']}")
                    return msg.get("result", {})

    async def notify(self, method: str, params: Optional[Dict[str, Any]] = None) -> None:
        if not self.proc or self.proc.returncode is not None:
            return
        payload: Dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        line = (json.dumps(payload) + "\n").encode("utf-8")
        assert self.proc.stdin is not None
        self.proc.stdin.write(line)
        await self.proc.stdin.drain()


def _http_jsonrpc_sync(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: float = 15.0) -> Dict[str, Any]:
    """Performs a synchronous JSON-RPC 2.0 POST over HTTP/HTTPS (handling JSON and SSE payloads)."""
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    req_headers.update({str(k): str(v) for k, v in (headers or {}).items()})
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="ignore").strip()
        if not raw:
            return {}
        if raw.startswith("event:") or "\ndata:" in raw or raw.startswith("data:"):
            # Parse SSE response blocks for the matching JSON-RPC payload
            for match in re.findall(r"^data:\s*(.+)$", raw, flags=re.MULTILINE):
                try:
                    parsed = json.loads(match.strip())
                    if "result" in parsed or "error" in parsed:
                        if "error" in parsed:
                            raise RuntimeError(f"MCP HTTP error: {parsed['error']}")
                        return parsed.get("result", {})
                except json.JSONDecodeError:
                    continue
            return {}
        parsed = json.loads(raw)
        if "error" in parsed:
            raise RuntimeError(f"MCP HTTP error: {parsed['error']}")
        return parsed.get("result", {})


class McpManager:
    """Singleton registry and runtime coordinator for external MCP servers."""

    def __init__(self, config_path: Path = MCP_CONFIG_PATH):
        self.config_path = Path(config_path)
        self._servers: Dict[str, Dict[str, Any]] = {}
        self._connections: Dict[str, _StdioMcpConnection] = {}
        self._load_config()

    def _load_config(self) -> None:
        if not self.config_path.exists():
            self._servers = {}
            return
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("servers"), list):
                for srv in data["servers"]:
                    sid = str(srv.get("id") or "").strip()
                    if sid:
                        srv.setdefault("status", "disconnected")
                        srv.setdefault("tools", [])
                        srv.setdefault("last_error", "")
                        self._servers[sid] = srv
        except Exception as e:
            logger.warning(f"[mcp] Failed to load MCP config from {self.config_path}: {e}")
            self._servers = {}

    def _save_config(self) -> None:
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            serializable = []
            for srv in self._servers.values():
                copy_srv = dict(srv)
                # Persist config & discovered tools cleanly
                serializable.append(copy_srv)
            self.config_path.write_text(json.dumps({"servers": serializable}, indent=2), encoding="utf-8")
        except Exception as e:
            logger.error(f"[mcp] Failed to save MCP config: {e}")

    def list_servers(self) -> List[Dict[str, Any]]:
        return [dict(s) for s in self._servers.values()]

    def get_server(self, server_id: str) -> Optional[Dict[str, Any]]:
        srv = self._servers.get(server_id)
        return dict(srv) if srv else None

    async def upsert_server(
        self,
        name: str,
        transport: str = "stdio",
        command: str = "",
        args: Optional[List[str]] = None,
        env: Optional[Dict[str, str]] = None,
        url: str = "",
        headers: Optional[Dict[str, str]] = None,
        enabled: bool = True,
        server_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Server name is required.")
        t_mode = transport.strip().lower()
        if t_mode not in ("stdio", "http"):
            raise ValueError("Transport must be 'stdio' or 'http'.")
        if t_mode == "stdio" and not command.strip():
            raise ValueError("Command is required for stdio MCP servers.")
        if t_mode == "http" and not url.strip():
            raise ValueError("URL is required for HTTP MCP servers.")

        sid = server_id or re.sub(r"[^a-z0-9_-]", "-", clean_name.lower()).strip("-") or str(uuid.uuid4())[:8]
        if sid in self._connections:
            await self.disconnect_server(sid)

        srv = {
            "id": sid,
            "name": clean_name,
            "transport": t_mode,
            "command": command.strip(),
            "args": list(args or []),
            "env": dict(env or {}),
            "url": url.strip(),
            "headers": dict(headers or {}),
            "enabled": bool(enabled),
            "status": "disconnected",
            "last_error": "",
            "tools": [],
        }
        self._servers[sid] = srv
        self._save_config()

        if srv["enabled"]:
            return await self.connect_server(sid)
        return dict(srv)

    async def connect_server(self, server_id: str) -> Dict[str, Any]:
        srv = self._servers.get(server_id)
        if not srv:
            raise KeyError(f"MCP server '{server_id}' not found.")

        try:
            init_params = {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "ROSY", "version": "1.0.0"},
            }
            if srv["transport"] == "stdio":
                conn = self._connections.get(server_id)
                if not conn:
                    conn = _StdioMcpConnection(srv["command"], srv.get("args", []), srv.get("env", {}))
                    self._connections[server_id] = conn
                await conn.request("initialize", init_params, timeout=15.0)
                await conn.notify("notifications/initialized")
                tools_res = await conn.request("tools/list", {}, timeout=15.0)
            else:
                init_payload = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": init_params}
                await asyncio.to_thread(_http_jsonrpc_sync, srv["url"], srv.get("headers", {}), init_payload, 15.0)
                notif_payload = {"jsonrpc": "2.0", "method": "notifications/initialized"}
                try:
                    await asyncio.to_thread(_http_jsonrpc_sync, srv["url"], srv.get("headers", {}), notif_payload, 5.0)
                except Exception:
                    pass
                list_payload = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
                tools_res = await asyncio.to_thread(_http_jsonrpc_sync, srv["url"], srv.get("headers", {}), list_payload, 15.0)

            raw_tools = tools_res.get("tools", []) if isinstance(tools_res, dict) else []
            srv["tools"] = [
                {
                    "name": t.get("name", ""),
                    "description": t.get("description", ""),
                    "inputSchema": t.get("inputSchema", {}),
                }
                for t in raw_tools
                if t.get("name")
            ]
            srv["status"] = "connected"
            srv["last_error"] = ""
            logger.info(f"[mcp] Connected '{srv['name']}' ({srv['transport']}): {len(srv['tools'])} tools discovered.")
        except Exception as e:
            srv["status"] = "error"
            srv["last_error"] = str(e)
            logger.warning(f"[mcp] Connection error for '{srv['name']}': {e}")
            if server_id in self._connections:
                await self._connections[server_id].close()
                del self._connections[server_id]

        self._save_config()
        return dict(srv)

    async def disconnect_server(self, server_id: str) -> Optional[Dict[str, Any]]:
        if server_id in self._connections:
            await self._connections[server_id].close()
            del self._connections[server_id]
        srv = self._servers.get(server_id)
        if srv:
            srv["status"] = "disconnected"
            self._save_config()
            return dict(srv)
        return None

    async def toggle_server(self, server_id: str, enabled: bool) -> Dict[str, Any]:
        srv = self._servers.get(server_id)
        if not srv:
            raise KeyError(f"MCP server '{server_id}' not found.")
        srv["enabled"] = bool(enabled)
        self._save_config()
        if enabled:
            return await self.connect_server(server_id)
        await self.disconnect_server(server_id)
        return dict(srv)

    async def delete_server(self, server_id: str) -> bool:
        await self.disconnect_server(server_id)
        if server_id in self._servers:
            del self._servers[server_id]
            self._save_config()
            return True
        return False

    async def connect_all_enabled(self) -> None:
        for sid, srv in list(self._servers.items()):
            if srv.get("enabled"):
                await self.connect_server(sid)

    def get_enabled_tools_catalog(self) -> List[Dict[str, Any]]:
        catalog = []
        for srv in self._servers.values():
            if not srv.get("enabled"):
                continue
            for t in srv.get("tools", []):
                catalog.append({
                    "server_id": srv["id"],
                    "server_name": srv["name"],
                    "tool_name": t["name"],
                    "description": t.get("description", ""),
                    "inputSchema": t.get("inputSchema", {}),
                })
        return catalog

    async def call_tool(self, server_name_or_id: str, tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        target_srv = None
        needle = server_name_or_id.strip().lower()
        for srv in self._servers.values():
            if srv["id"].lower() == needle or srv["name"].lower() == needle:
                target_srv = srv
                break
        if not target_srv:
            # Fallback: locate server owning tool_name among enabled servers
            for srv in self._servers.values():
                if srv.get("enabled") and any(t.get("name") == tool_name for t in srv.get("tools", [])):
                    target_srv = srv
                    break

        if not target_srv:
            return {"status": "failed", "error": f"No enabled MCP server found for '{server_name_or_id}' / '{tool_name}'."}
        if not target_srv.get("enabled"):
            return {"status": "failed", "error": f"MCP server '{target_srv['name']}' is currently disabled in Settings."}

        sid = target_srv["id"]
        if target_srv["status"] != "connected":
            await self.connect_server(sid)
            if target_srv["status"] != "connected":
                return {"status": "failed", "error": target_srv.get("last_error") or "Failed to connect to MCP server."}

        call_params = {"name": tool_name, "arguments": arguments or {}}
        try:
            if target_srv["transport"] == "stdio":
                conn = self._connections.get(sid)
                if not conn:
                    await self.connect_server(sid)
                    conn = self._connections.get(sid)
                res = await conn.request("tools/call", call_params, timeout=25.0)
            else:
                payload = {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": call_params}
                res = await asyncio.to_thread(_http_jsonrpc_sync, target_srv["url"], target_srv.get("headers", {}), payload, 25.0)

            content_blocks = res.get("content", []) if isinstance(res, dict) else []
            text_parts = [b.get("text", "") for b in content_blocks if isinstance(b, dict) and b.get("type") == "text"]
            output_text = "\n".join(p for p in text_parts if p).strip() or json.dumps(res)
            return {
                "status": "success",
                "server": target_srv["name"],
                "tool": tool_name,
                "output": output_text,
                "raw": res,
            }
        except Exception as e:
            logger.error(f"[mcp] Tool execution failed ({target_srv['name']}.{tool_name}): {e}")
            return {"status": "failed", "server": target_srv["name"], "tool": tool_name, "error": str(e)}


_mcp_manager: Optional[McpManager] = None


def get_mcp_manager() -> McpManager:
    global _mcp_manager
    if _mcp_manager is None:
        _mcp_manager = McpManager()
    return _mcp_manager


async def mcp_list_available_tools() -> Dict[str, Any]:
    """Lists all enabled external MCP servers and their available tools configured in Settings."""
    mgr = get_mcp_manager()
    tools = mgr.get_enabled_tools_catalog()
    return {
        "status": "success",
        "count": len(tools),
        "tools": tools,
        "message": f"{len(tools)} MCP tools available across enabled servers." if tools else "No MCP tools are currently enabled in Settings.",
    }


async def mcp_execute_tool(server_name: str, tool_name: str, arguments_json: str = "{}") -> Dict[str, Any]:
    """Executes an external MCP tool configured in the Settings window.

    Args:
        server_name: Name or ID of the enabled MCP server (e.g. 'filesystem', 'github').
        tool_name: Exact name of the MCP tool to call.
        arguments_json: JSON object string of arguments for the tool (e.g. '{"path": "C:/notes.txt"}').
    """
    try:
        parsed_args = json.loads(arguments_json) if arguments_json else {}
        if not isinstance(parsed_args, dict):
            parsed_args = {}
    except Exception:
        parsed_args = {}
    mgr = get_mcp_manager()
    return await mgr.call_tool(server_name, tool_name, parsed_args)


MCP_AGENT_TOOLS = [mcp_list_available_tools, mcp_execute_tool]
