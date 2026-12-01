"""
ROSY Security Permission Layer
Guards critical, irreversible, or high-impact actions (closing windows, clicking destructive buttons,
purchases/deletions, launching administrative tools).
Supports multi-modal resolution: verbal voice commands ("Yes proceed" / "Cancel") or UI dashboard button clicks.
"""
import asyncio
import logging
import uuid
from typing import Dict, Any, Optional, Callable, List

logger = logging.getLogger("rosy.security")

# Keywords that mark web actions as critical or irreversible
CRITICAL_BUTTON_KEYWORDS = [
    "delete", "remove", "erase", "drop",
    "buy", "purchase", "pay", "place order", "checkout", "confirm order",
    "terminate", "shutdown", "format",
    "cancel subscription", "deactivate",
]

# Sensitive desktop apps requiring explicit permission
SENSITIVE_DESKTOP_APPS = [
    "cmd", "command prompt", "powershell", "terminal", "windows terminal",
    "taskmgr", "task manager", "regedit",
]

class PermissionRequest:
    def __init__(self, request_id: str, action: str, description: str, details: Dict[str, Any]):
        self.request_id = request_id
        self.action = action
        self.description = description
        self.details = details
        self.future: asyncio.Future[bool] = asyncio.get_running_loop().create_future()
        self.resolved = False

class PermissionGuard:
    """Singleton permission manager guarding irreversible agent operations."""
    _instance: Optional["PermissionGuard"] = None
    _lock = asyncio.Lock()

    def __init__(self):
        self._pending_requests: Dict[str, PermissionRequest] = {}
        self._ws_dispatcher: Optional[Callable[[Dict[str, Any]], Any]] = None

    @classmethod
    async def get_instance(cls) -> "PermissionGuard":
        async with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def set_dispatcher(self, dispatcher: Callable[[Dict[str, Any]], Any]):
        """Sets the WebSocket callback to push permission prompts to the UI."""
        self._ws_dispatcher = dispatcher

    def has_pending(self) -> bool:
        """Returns True if any permission request is awaiting user decision."""
        return len(self._pending_requests) > 0

    def get_pending_summary(self) -> str:
        """Returns a brief summary of the oldest pending request."""
        if not self._pending_requests:
            return ""
        req = next(iter(self._pending_requests.values()))
        return f"{req.action}: {req.description}"

    async def request_permission(
        self,
        action: str,
        description: str,
        details: Optional[Dict[str, Any]] = None,
        timeout: float = 35.0,
    ) -> bool:
        """Requests explicit user permission before executing an irreversible or high-impact action.
        
        Args:
            action: Action identifier (e.g. 'browser_close', 'browser_click', 'desktop_open_app').
            description: Human-readable warning of what is about to happen.
            details: Contextual metadata (selector, URL, app name, etc.).
            timeout: Timeout in seconds to await approval before auto-denying.
            
        Returns:
            True if user explicitly approved (via voice or UI); False if denied or timed out.
        """
        request_id = f"perm-{uuid.uuid4().hex[:6]}"
        req = PermissionRequest(
            request_id=request_id,
            action=action,
            description=description,
            details=details or {},
        )
        self._pending_requests[request_id] = req
        logger.warning(f"🔒 [PERMISSION REQUIRED] Action '{action}': {description} (ID: {request_id})")

        # Emit permission_required to action_events so ROSY speaks verbal confirmation request immediately
        try:
            from backend.agent.rosy_agent import action_events
            loop = asyncio.get_running_loop()
            loop.create_task(
                action_events.put({
                    "tool": f"SECURITY PERMISSION: {action}",
                    "status": "permission_required",
                    "action": action,
                    "description": description,
                    "details": details or {},
                    "timeout": timeout,
                })
            )
        except Exception:
            pass

        # Dispatch visual permission card to the client dashboard
        if self._ws_dispatcher:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(
                    self._ws_dispatcher({
                        "type": "permission_request",
                        "request_id": request_id,
                        "action": action,
                        "description": description,
                        "details": details or {},
                        "timeout": timeout,
                    })
                )
            except Exception as e:
                logger.error(f"Failed to dispatch permission card over WebSocket: {e}")

        # Await user approval via UI click or voice confirmation
        try:
            approved = await asyncio.wait_for(req.future, timeout=timeout)
            logger.info(f"🔒 [PERMISSION DECISION] Request {request_id} -> {'APPROVED' if approved else 'DENIED'}")
            return approved
        except asyncio.TimeoutError:
            logger.warning(f"🔒 [PERMISSION TIMEOUT] Request {request_id} timed out after {timeout}s. Automatically terminated and reverted.")
            self._notify_resolved(request_id, approved=False, reason="timeout")
            try:
                from backend.agent.rosy_agent import action_events
                loop = asyncio.get_running_loop()
                loop.create_task(
                    action_events.put({
                        "tool": f"SECURITY PERMISSION: {action}",
                        "status": "failed",
                        "message": f"Action terminated: Countdown expired ({int(timeout)}s) without user response. Irreversible task safely aborted and reverted.",
                    })
                )
            except Exception:
                pass
            return False
        finally:
            self._pending_requests.pop(request_id, None)

    def resolve_permission(self, request_id: str, approved: bool, reason: str = "") -> bool:
        """Resolves a pending permission request by ID (called from UI button click or timeout)."""
        req = self._pending_requests.get(request_id)
        if req and not req.future.done():
            req.resolved = True
            req.future.set_result(approved)
            self._notify_resolved(request_id, approved, reason=reason)
            return True
        return False

    def _notify_resolved(self, request_id: str, approved: bool, reason: str = ""):
        """Notifies the UI that the permission request has been resolved."""
        if self._ws_dispatcher:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(
                    self._ws_dispatcher({
                        "type": "permission_resolved",
                        "request_id": request_id,
                        "approved": approved,
                        "reason": reason,
                    })
                )
            except Exception:
                pass

    def resolve_by_voice(self, user_speech: str) -> Optional[bool]:
        """Resolves the active pending permission request via voice utterance.
        
        Returns:
            True if voice confirmed approval, False if denied, or None if utterance was neutral.
        """
        if not self._pending_requests:
            return None

        speech_lower = user_speech.lower().strip()
        approve_phrases = [
            "yes", "proceed", "approve", "confirm", "go ahead", "do it",
            "yes proceed", "yes do it", "sare", "sare proceed", "okay",
            "confirm action", "permission granted", "allow",
        ]
        deny_phrases = [
            "no", "cancel", "deny", "stop", "abort", "don't", "dont do it",
            "vaddu", "oddu", "aagu", "permission denied", "reject",
        ]

        # Check approval
        if any(p in speech_lower for p in approve_phrases):
            # Resolve the oldest pending request
            req = next(iter(self._pending_requests.values()))
            if not req.future.done():
                req.resolved = True
                req.future.set_result(True)
                self._notify_resolved(req.request_id, True)
                logger.info(f"🔒 [VOICE APPROVAL] User verbally approved {req.request_id} ('{user_speech}')")
                return True

        # Check denial
        if any(p in speech_lower for p in deny_phrases):
            req = next(iter(self._pending_requests.values()))
            if not req.future.done():
                req.resolved = True
                req.future.set_result(False)
                self._notify_resolved(req.request_id, False)
                logger.info(f"🔒 [VOICE DENIAL] User verbally denied {req.request_id} ('{user_speech}')")
                return False

        return None

# Global Singleton
perm_guard = PermissionGuard()
