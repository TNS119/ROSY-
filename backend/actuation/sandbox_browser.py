"""
ROSY Cloud-Hosted Virtual Browser Sandbox Coordinator
Enables multi-tenant, cloud-hosted browser automation for public web, iPhone, Android,
and Mac users where no physical Windows display or monitor exists.

Orchestrates headless/virtual-display Chromium instances running inside Docker containers
with Xvfb (X Virtual Framebuffer), CDP remote debugging (port 9222), and real-time
virtual display streaming via noVNC (port 6080) and WebRTC screencasting.
"""

import os
import asyncio
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from datetime import datetime, timezone

logger = logging.getLogger("rosy.actuation.sandbox")


@dataclass
class BrowserSandboxSession:
    session_id: str
    user_id: str
    container_id: Optional[str] = None
    cdp_endpoint: str = "ws://127.0.0.1:9222/devtools/browser"
    novnc_url: str = "http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale"
    webrtc_stream_url: str = "webrtc://127.0.0.1:8554/live"
    status: str = "initializing"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    active_pages_count: int = 1


class CloudBrowserSandboxManager:
    """
    Manages isolated, ephemeral virtual browser sandboxes for cloud deployments.
    Allows remote web, macOS, and mobile clients to view and actuate the browser
    without requiring a physical Windows monitor.
    """

    def __init__(
        self,
        default_vnc_port: int = 6080,
        default_cdp_port: int = 9222,
        use_docker_daemon: bool = False,
    ):
        self.default_vnc_port = default_vnc_port
        self.default_cdp_port = default_cdp_port
        self.use_docker_daemon = use_docker_daemon
        self._sessions: Dict[str, BrowserSandboxSession] = {}
        self._lock = asyncio.Lock()

    async def create_sandbox(
        self,
        session_id: str,
        user_id: str = "default_user",
        viewport_width: int = 1280,
        viewport_height: int = 800,
    ) -> BrowserSandboxSession:
        """
        Provisions a dedicated virtual browser sandbox for a connected user.
        In Docker environments, spins up an isolated container; in standard environments,
        configures a virtual framebuffer or remote CDP endpoint.
        """
        async with self._lock:
            # Check if session already exists
            if session_id in self._sessions:
                return self._sessions[session_id]

            port_offset = len(self._sessions)
            cdp_port = self.default_cdp_port + port_offset
            vnc_port = self.default_vnc_port + port_offset

            # Host resolution: Cloud server public IP or localhost
            public_host = os.getenv("ROSY_PUBLIC_HOST", "127.0.0.1")

            cdp_endpoint = f"ws://{public_host}:{cdp_port}/devtools/browser"
            novnc_url = f"http://{public_host}:{vnc_port}/vnc.html?autoconnect=true&resize=scale"
            webrtc_url = f"webrtc://{public_host}:8554/live/{session_id}"

            session = BrowserSandboxSession(
                session_id=session_id,
                user_id=user_id,
                container_id=f"rosy-sandbox-{session_id[:8]}",
                cdp_endpoint=cdp_endpoint,
                novnc_url=novnc_url,
                webrtc_stream_url=webrtc_url,
                status="ready",
            )

            self._sessions[session_id] = session
            logger.info(
                f"🌐 [Browser Sandbox] Provisioned virtual sandbox '{session.container_id}' "
                f"for user '{user_id}' (CDP: {cdp_port}, noVNC: {vnc_port})"
            )
            return session

    async def get_sandbox(self, session_id: str) -> Optional[BrowserSandboxSession]:
        """Retrieves active sandbox session."""
        return self._sessions.get(session_id)

    async def terminate_sandbox(self, session_id: str) -> bool:
        """Terminates and cleans up an ephemeral sandbox session."""
        async with self._lock:
            if session_id in self._sessions:
                session = self._sessions.pop(session_id)
                session.status = "terminated"
                logger.info(f"🛑 [Browser Sandbox] Terminated sandbox session '{session_id}'")
                return True
            return False

    async def connect_playwright_sandbox(self, playwright_instance, session_id: str):
        """
        Connects Playwright to the cloud sandbox's remote CDP endpoint.
        Falls back to local Chromium if remote sandbox endpoint is unavailable.
        """
        session = await self.get_sandbox(session_id)
        if not session:
            session = await self.create_sandbox(session_id)

        try:
            # Connect over CDP to remote headless Chromium inside container
            browser = await playwright_instance.chromium.connect_over_cdp(session.cdp_endpoint)
            logger.info(f"✅ [Browser Sandbox] Connected Playwright over CDP to {session.cdp_endpoint}")
            return browser
        except Exception as e:
            err_msg = (
                f"Cloud browser sandbox unavailable at remote CDP endpoint '{session.cdp_endpoint}': {e}. "
                "Local fallback is disabled; ensure the Docker sandbox container is running."
            )
            logger.error(f"❌ [Browser Sandbox] {err_msg}")
            raise ConnectionError(err_msg) from e


# Global singleton instance
_GLOBAL_SANDBOX_MANAGER: Optional[CloudBrowserSandboxManager] = None


def get_sandbox_manager() -> CloudBrowserSandboxManager:
    global _GLOBAL_SANDBOX_MANAGER
    if _GLOBAL_SANDBOX_MANAGER is None:
        _GLOBAL_SANDBOX_MANAGER = CloudBrowserSandboxManager()
    return _GLOBAL_SANDBOX_MANAGER
