"""
Verification script: Launches dist/ROSY/ROSY.exe or python run_desktop.py,
captures a real screenshot of the desktop displaying the transparent ROSY companion and side menu,
and cleanly terminates the process.
"""

import os
import sys
import time
import subprocess
from pathlib import Path
from PIL import ImageGrab

ROOT_DIR = Path(__file__).resolve().parents[1]
EXE_PATH = ROOT_DIR / "dist" / "ROSY" / "ROSY.exe"
OUTPUT_DIR = Path(r"C:\Users\nikhi\.gemini\antigravity\brain\3c03c9c2-672c-41ac-8499-92ef3b6bde1c")

def main():
    print(f"Target executable: {EXE_PATH}")
    if not EXE_PATH.exists():
        print("ERROR: ROSY.exe does not exist in dist/ROSY/")
        sys.exit(1)

    print("Launching dist/ROSY/ROSY.exe in background...")
    proc = subprocess.Popen([str(EXE_PATH)], cwd=str(ROOT_DIR / "dist" / "ROSY"))

    try:
        print("Waiting 10 seconds for ROSY companion and WebView2 runtime initialization...")
        time.sleep(10)

        # Capture the screen
        print("Capturing desktop screen...")
        screenshot = ImageGrab.grab()
        screen_shot_path = OUTPUT_DIR / "rosy_desktop_transparent_verified.png"
        screenshot.save(str(screen_shot_path))
        print(f"Screenshot successfully saved to: {screen_shot_path}")

    finally:
        print("Terminating test ROSY process...")
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        print("Process terminated.")

if __name__ == "__main__":
    main()
