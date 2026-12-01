"""
ROSY Master Desktop Application Launcher (Dedicated Electron Companion Architecture)
Single-click launcher coordinating FastAPI backend and native DirectComposition
Electron Desktop Companion with zero taskbar footprint and fluid frameless dragging.
"""

import logging
import os
import sys
import threading
import time
import subprocess
import urllib.request
from pathlib import Path
from dotenv import load_dotenv

# Suppress Chroma telemetry thread creation
os.environ["ANONYMIZED_TELEMETRY"] = "False"

# Setup root search path
ROOT_DIR = Path(__file__).resolve().parent
for cand_path in [str(ROOT_DIR), str(Path(sys.executable).parent)]:
    if cand_path and cand_path not in sys.path:
        sys.path.insert(0, cand_path)

from backend.config.paths import get_env_path, get_log_path

log_file = get_log_path()


class FlushFileHandler(logging.FileHandler):
    def emit(self, record):
        super().emit(record)
        self.flush()


handlers = [FlushFileHandler(str(log_file), mode="a", encoding="utf-8")]
if sys.stdout:
    handlers.append(logging.StreamHandler(sys.stdout))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=handlers,
)
logger = logging.getLogger("rosy.launcher")

# Discover and load .env (AppData first in frozen mode, then local fallbacks)
for cand in [get_env_path(), Path.cwd() / ".env", ROOT_DIR / ".env"]:
    if cand.exists():
        load_dotenv(cand, override=False)
        break

import uvicorn
from backend.main import app


def find_available_port(host: str = "127.0.0.1", preferred_port: int = 8000, max_attempts: int = 20) -> int:
    """Finds an available TCP port starting from preferred_port to prevent address conflicts."""
    import socket
    for p in range(preferred_port, preferred_port + max_attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host, p))
                return p
            except OSError:
                continue
    return preferred_port


def start_fastapi_server(host="127.0.0.1", port=8000):
    """Runs Uvicorn FastAPI server inside a background daemon thread with dedicated event loop."""
    try:
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        config = uvicorn.Config(
            app=app,
            host=host,
            port=port,
            log_level="warning",
            access_log=False,
            log_config=None,
            loop="asyncio",
            http="auto",
            ws="auto",
        )
        server = uvicorn.Server(config)
        logger.info(f"FastAPI Uvicorn server running on http://{host}:{port}")
        loop.run_until_complete(server.serve())
    except Exception as e:
        logger.exception(f"Fatal exception in FastAPI server thread: {e}")


def wait_for_server_healthy(host="127.0.0.1", port=8000, timeout=15.0) -> bool:
    """Blocks until local FastAPI health check and /widget endpoint return 200."""
    health_url = f"http://{host}:{port}/api/health"
    widget_url = f"http://{host}:{port}/widget"
    start = time.time()
    while time.time() - start < timeout:
        try:
            req_h = urllib.request.Request(health_url)
            with urllib.request.urlopen(req_h, timeout=1.0) as resp_h:
                if resp_h.status == 200:
                    try:
                        req_w = urllib.request.Request(widget_url)
                        with urllib.request.urlopen(req_w, timeout=1.0) as resp_w:
                            if resp_w.status == 200:
                                logger.info(f"FastAPI backend and /widget route verified healthy on port {port}.")
                                return True
                    except Exception:
                        pass
        except Exception:
            pass
        time.sleep(0.2)
    return False


# Keep mutex handle alive in module global scope so Windows doesn't release it
_SINGLE_INSTANCE_MUTEX = None


def acquire_single_instance_lock() -> bool:
    """
    Acquires a Win32 Named Mutex to guarantee that clicking ROSY.exe multiple
    times only opens one instance of the application. If another instance is already
    running, brings its window to the foreground and returns False.
    """
    global _SINGLE_INSTANCE_MUTEX
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        MUTEX_NAME = "Local\\ROSY_DESKTOP_SINGLE_INSTANCE_MUTEX"
        _SINGLE_INSTANCE_MUTEX = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        last_error = kernel32.GetLastError()
        if last_error == 183:  # ERROR_ALREADY_EXISTS
            logger.info("Another instance of ROSY is already running. Activating existing instance...")
            hwnd = user32.FindWindowW(None, "ROSY")
            if not hwnd:
                hwnd = user32.FindWindowW(None, "ROSY: Multimodal AI Agent")
            if hwnd:
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.SetForegroundWindow(hwnd)
            return False
        return True
    except Exception as e:
        logger.debug(f"Single instance check note: {e}")
        return True


def cleanup_stale_electron_processes():
    """Terminates orphaned Electron companion processes from prior unclean shutdowns."""
    try:
        import psutil
        cur_pid = os.getpid()
        for p in psutil.process_iter(["pid", "name", "cmdline"]):
            if p.info["pid"] == cur_pid:
                continue
            name = (p.info["name"] or "").lower()
            if "electron" in name:
                cmd = " ".join(p.info["cmdline"] or []).lower()
                if "desktop_electron" in cmd or "rosy" in cmd:
                    try:
                        p.kill()
                        logger.info(f"Cleaned up stale Electron process {p.info['pid']}")
                    except Exception:
                        pass
    except Exception as e:
        logger.debug(f"Process cleanup notice: {e}")


def main():
    logger.info("Starting ROSY Multimodal Desktop Companion (Dedicated Electron Engine)...")

    # Enforce strictly one instance across rapid multi-clicks
    if not acquire_single_instance_lock():
        logger.info("ROSY is already active. Exiting redundant launch request.")
        sys.exit(0)

    # Clean up any leftover orphaned electron instances from prior sessions
    cleanup_stale_electron_processes()

    host = "127.0.0.1"
    port = find_available_port(host=host, preferred_port=8000)
    logger.info(f"Targeting backend host {host}:{port}")

    # 1. Start FastAPI server thread
    server_thread = threading.Thread(
        target=start_fastapi_server,
        args=(host, port),
        name="rosy_fastapi_daemon",
        daemon=True,
    )
    server_thread.start()

    # 2. Wait for backend to boot
    if not wait_for_server_healthy(host, port):
        logger.error("Failed to connect to internal FastAPI backend.")
        sys.exit(1)

    # 3. Locate Electron Runtime & App Directory
    electron_app_dir = None
    for cand_app in [
        ROOT_DIR / "desktop_electron",
        Path(sys.executable).parent / "desktop_electron",
        ROOT_DIR.parent / "desktop_electron",
    ]:
        if cand_app.exists() and (cand_app / "main.js").exists():
            electron_app_dir = cand_app
            break

    if not electron_app_dir:
        logger.error("desktop_electron directory not found.")
        sys.exit(1)

    electron_exe = None
    cand_bins = [
        electron_app_dir / "node_modules" / "electron" / "dist" / "electron.exe",
        ROOT_DIR / "desktop_electron" / "node_modules" / "electron" / "dist" / "electron.exe",
    ]
    for cb in cand_bins:
        if cb.exists():
            electron_exe = str(cb)
            break
    if not electron_exe:
        import shutil
        if shutil.which("electron"):
            electron_exe = "electron"
        elif shutil.which("npx"):
            electron_exe = "npx"

    if not electron_exe:
        logger.error("Electron executable not found. Please run 'npm install' in desktop_electron.")
        sys.exit(1)

    logger.info("🚀 Launching Dedicated Electron Desktop Companion (100% DirectComposition Alpha & Zero Taskbar)...")
    env = os.environ.copy()
    env["ROSY_BACKEND_URL"] = f"http://{host}:{port}"
    if electron_exe == "npx":
        cmd = ["npx.cmd" if sys.platform == "win32" else "npx", "electron", str(electron_app_dir)]
    else:
        cmd = [electron_exe, str(electron_app_dir)]

    try:
        proc = subprocess.run(cmd, env=env, cwd=str(ROOT_DIR))
        logger.info(f"Electron companion exited with code {proc.returncode}.")
    except KeyboardInterrupt:
        logger.info("Shutdown requested.")
    except Exception as e:
        logger.error(f"Error running Electron companion: {e}")
    finally:
        logger.info("ROSY Desktop shutdown complete.")
        cleanup_stale_electron_processes()
        os._exit(0)


if __name__ == "__main__":
    main()
