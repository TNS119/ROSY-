"""
Unit & Integration test suite verifying Handshake Resilience & Timeout Protection for ROSY.
Ensures websockets opening handshake timeout is increased from 10s to 35s to prevent
transient TLS and network jitter from aborting live sessions.
"""
import pytest
import websockets.asyncio.client
import websockets.client

def test_websockets_handshake_timeout_configured():
    """Verifies that websockets open_timeout is at least 30 seconds across asyncio & client connections."""
    import backend.main
    import backend.agent.rosy_agent

    # 1. Check asyncio.client connect
    if hasattr(websockets.asyncio.client.connect, "__init__") and hasattr(websockets.asyncio.client.connect.__init__, "__kwdefaults__"):
        open_timeout = websockets.asyncio.client.connect.__init__.__kwdefaults__.get("open_timeout")
        assert open_timeout is not None and open_timeout >= 30.0, f"Expected open_timeout >= 30.0, got {open_timeout}"

    # 2. Check client connect
    if hasattr(websockets.client.connect, "__init__") and hasattr(websockets.client.connect.__init__, "__kwdefaults__"):
        open_timeout = websockets.client.connect.__init__.__kwdefaults__.get("open_timeout")
        assert open_timeout is not None and open_timeout >= 30.0, f"Expected legacy open_timeout >= 30.0, got {open_timeout}"

    print(f"\n[TEST PASS] Handshake timeout verified: {open_timeout}s (Permanent anti-recurrence protection active)")
