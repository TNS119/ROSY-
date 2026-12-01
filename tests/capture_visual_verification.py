import asyncio
import os
import sys
import subprocess
from pathlib import Path
from playwright.async_api import async_playwright

WORKSPACE = Path(__file__).parent.parent
WIDGET_PATH = (WORKSPACE / "frontend" / "widget.html").resolve()
OUTPUT_DIR = Path(r"C:\Users\nikhi\.gemini\antigravity\brain\3c03c9c2-672c-41ac-8499-92ef3b6bde1c")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

async def main():
    print(f"Loading widget from: {WIDGET_PATH.as_uri()}")
    async with async_playwright() as p:
        # Launch Chromium with WebGL enabled
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--enable-webgl",
                "--enable-unsafe-webgpu",
                "--use-gl=angle",
                "--use-angle=gl",
                "--disable-gpu-sandbox"
            ]
        )
        page = await browser.new_page(viewport={"width": 700, "height": 490})
        
        console_logs = []
        page.on("console", lambda msg: console_logs.append(f"[{msg.type}] {msg.text}"))
        page.on("pageerror", lambda err: console_logs.append(f"[ERROR] {err}"))

        await page.goto(WIDGET_PATH.as_uri())
        await page.wait_for_timeout(1800)

        # Print console logs
        for log in console_logs:
            print(f"Browser: {log}")

        # Capture 1: Smooth Surface Frost (0.00)
        smooth_shot = OUTPUT_DIR / "rosy_smooth_surface.png"
        await page.screenshot(path=str(smooth_shot), omit_background=True)
        print(f"Captured Smooth Mode screenshot: {smooth_shot}")

        # Toggle to Hard Mode (1.00)
        await page.evaluate("setFrostMode('hard')")
        await page.wait_for_timeout(800)

        # Capture 2: Hard Surface Frost (1.00)
        hard_shot = OUTPUT_DIR / "rosy_hard_surface.png"
        await page.screenshot(path=str(hard_shot), omit_background=True)
        print(f"Captured Hard Mode screenshot: {hard_shot}")

        # Open Side Menu
        await page.evaluate("openMenu()")
        await page.wait_for_timeout(400)

        # Capture 3: Controls Menu Open Outside Widget
        menu_shot = OUTPUT_DIR / "rosy_controls_menu.png"
        await page.screenshot(path=str(menu_shot), omit_background=True)
        print(f"Captured Menu Open screenshot: {menu_shot}")

        # Close side menu for motion recording
        await page.evaluate("closeMenu()")
        await page.evaluate("setFrostMode('smooth')")
        await page.wait_for_timeout(300)

        # Capture sequence of frames for motion preview (2 seconds at 15 fps = 30 frames)
        frames_dir = OUTPUT_DIR / "temp_frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        print("Recording 30 animation frames for living water ripple preview...")
        for i in range(30):
            frame_path = frames_dir / f"frame_{i:03d}.png"
            await page.screenshot(path=str(frame_path), omit_background=True)
            await page.wait_for_timeout(66) # ~15 fps

        await browser.close()

    # Compile animated GIF and MP4 using ffmpeg
    gif_output = OUTPUT_DIR / "rosy_motion_preview.gif"
    mp4_output = OUTPUT_DIR / "rosy_motion_preview.mp4"
    
    # Generate GIF
    cmd_gif = [
        "ffmpeg", "-y",
        "-framerate", "15",
        "-i", str(frames_dir / "frame_%03d.png"),
        "-vf", "split[s0][s1];[s0]palettegen=max_colors=128[p];[s1][p]paletteuse",
        str(gif_output)
    ]
    subprocess.run(cmd_gif, check=True)
    print(f"Generated Motion Preview GIF: {gif_output}")

    # Generate MP4
    cmd_mp4 = [
        "ffmpeg", "-y",
        "-framerate", "15",
        "-i", str(frames_dir / "frame_%03d.png"),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        str(mp4_output)
    ]
    subprocess.run(cmd_mp4, check=True)
    print(f"Generated Motion Preview MP4: {mp4_output}")

    # Clean up temp frames
    for f in frames_dir.glob("*.png"):
        f.unlink()
    frames_dir.rmdir()
    print("Verification capture complete!")

if __name__ == "__main__":
    asyncio.run(main())
