"""
ROSY Standalone Windows .exe Automated Build Pipeline (PyInstaller + Edge WebView2)
Bundles ROSY into a single-click native Windows executable with embedded assets and icons.
"""

import os
import subprocess
import sys
from pathlib import Path
from typing import Optional
from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parents[1]
ASSETS_DIR = ROOT_DIR / "assets"
ICON_PATH = ASSETS_DIR / "rosy_icon.ico"


def ensure_icon_exists() -> Path:
    """Uses official ROSY icon from App_icon or generates high-res icon."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    if ICON_PATH.exists():
        return ICON_PATH

    app_icon_png = ROOT_DIR / "App_icon" / "ROSY_icon.png"
    if app_icon_png.exists():
        print(f"Converting official {app_icon_png} to {ICON_PATH}...")
        img = Image.open(str(app_icon_png)).convert("RGBA")
        sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        img.save(str(ICON_PATH), format="ICO", sizes=sizes)
        return ICON_PATH

    print("Generating custom sky-cyan desktop app icon...")
    resolutions = [16, 32, 48, 64, 128, 256]
    images = []

    for size in resolutions:
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        pad = max(1, int(size * 0.1))
        # Outer Sky-Cyan glow
        draw.ellipse([pad, pad, size - pad, size - pad], fill=(56, 189, 248, 255), outline=(224, 242, 254, 230), width=max(1, int(size * 0.05)))
        # Specular highlight
        h_pad = max(2, int(size * 0.22))
        h_size = max(2, int(size * 0.2))
        draw.ellipse([h_pad, h_pad, h_pad + h_size, h_pad + h_size], fill=(255, 255, 255, 240))
        images.append(img)

    images[0].save(
        str(ICON_PATH),
        format="ICO",
        sizes=[(s, s) for s in resolutions],
        append_images=images[1:],
    )
    print(f"Icon generated at: {ICON_PATH}")
    return ICON_PATH


def ensure_pyinstaller() -> None:
    """Ensures pyinstaller package is installed in current Python environment."""
    try:
        import PyInstaller
        print(f"PyInstaller version {PyInstaller.__version__} is ready.")
    except ImportError:
        print("Installing PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller>=6.0"])


def build_exe(release: bool = False):
    """Compiles run_desktop.py into a standalone Windows executable."""
    ensure_pyinstaller()
    icon = ensure_icon_exists()

    dist_dir = ROOT_DIR / "dist" / "ROSY"
    build_dir = ROOT_DIR / "build" / "ROSY"
    import shutil
    for d in [dist_dir, build_dir]:
        if d.exists():
            try:
                shutil.rmtree(d, ignore_errors=True)
            except Exception:
                pass

    frontend_data = f"{ROOT_DIR / 'frontend'};frontend"
    backend_data = f"{ROOT_DIR / 'backend'};backend"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name=ROSY",
        "--noconsole",
        "--windowed",
        f"--icon={str(icon)}",
        f"--add-data={frontend_data}",
        f"--add-data={backend_data}",
        "--hidden-import=uvicorn",
        "--hidden-import=uvicorn.logging",
        "--hidden-import=uvicorn.loops",
        "--hidden-import=uvicorn.loops.auto",
        "--hidden-import=uvicorn.protocols",
        "--hidden-import=uvicorn.protocols.http",
        "--hidden-import=uvicorn.protocols.http.auto",
        "--hidden-import=uvicorn.protocols.websockets",
        "--hidden-import=uvicorn.protocols.websockets.auto",
        "--hidden-import=fastapi",
        "--hidden-import=websockets",
        "--collect-all=PIL",
        "--hidden-import=PIL",
        "--hidden-import=PIL.Image",
        "--hidden-import=PIL.ImageEnhance",
        "--hidden-import=PIL.ImageOps",
        "--hidden-import=PIL.ImageDraw",
        "--hidden-import=aiosqlite",
        "--collect-all=chromadb",
        "--collect-all=chromadb_rust_bindings",
        "--hidden-import=chromadb",
        "--hidden-import=chromadb.api.rust",
        "--hidden-import=chromadb_rust_bindings",
        "--hidden-import=onnxruntime",
        "--hidden-import=tokenizers",
        "--exclude-module=torch",
        "--exclude-module=torchvision",
        "--exclude-module=torchaudio",
        "--exclude-module=transformers",
        "--exclude-module=scipy",
        "--exclude-module=pandas",
        "--exclude-module=sklearn",
        "--exclude-module=matplotlib",
        "--exclude-module=sympy",
        "--exclude-module=shapely",
        "--exclude-module=pypdfium2",
        "--exclude-module=langchain",
        "--exclude-module=langchain_core",
        "--exclude-module=langchain_community",
        "--noconfirm",
        str(ROOT_DIR / "run_desktop.py"),
    ]

    print(f"Executing PyInstaller build command:\n{' '.join(cmd)}\n")
    subprocess.check_call(cmd, cwd=str(ROOT_DIR))

    dist_dir = ROOT_DIR / "dist" / "ROSY"
    exe_path = dist_dir / "ROSY.exe"

    # Multi-path asset immunity: Also place frontend and backend directly in dist/ROSY/
    import shutil
    frontend_target = dist_dir / "frontend"
    if (ROOT_DIR / "frontend").exists():
        try:
            if frontend_target.exists():
                shutil.rmtree(frontend_target)
            shutil.copytree(ROOT_DIR / "frontend", frontend_target)
            print(f"Verified duplicate root asset sync at: {frontend_target}")
        except Exception as e:
            print(f"Asset sync note: {e}")

    backend_target = dist_dir / "backend"
    if (ROOT_DIR / "backend").exists():
        try:
            if backend_target.exists():
                shutil.rmtree(backend_target)
            ignore_patterns = (
                shutil.ignore_patterns("data", "*.db", "*.db-wal", "*.db-shm", "chroma_db", "*.log", "__pycache__")
                if release
                else shutil.ignore_patterns("__pycache__")
            )
            shutil.copytree(ROOT_DIR / "backend", backend_target, ignore=ignore_patterns)
            print(f"Verified duplicate root backend sync at: {backend_target}")
        except Exception as eb:
            print(f"Backend sync note: {eb}")

    # Desktop Electron Engine sync: Copy desktop_electron into dist/ROSY/desktop_electron
    electron_target = dist_dir / "desktop_electron"
    if (ROOT_DIR / "desktop_electron").exists():
        try:
            if electron_target.exists():
                shutil.rmtree(electron_target)
            shutil.copytree(ROOT_DIR / "desktop_electron", electron_target)
            print(f"Verified duplicate root desktop_electron sync at: {electron_target}")
        except Exception as ee_el:
            print(f"Desktop electron sync note: {ee_el}")

    # Assets & Icons sync: Copy assets into dist/ROSY/assets for tray & app icons
    assets_target = dist_dir / "assets"
    if (ROOT_DIR / "assets").exists():
        try:
            if assets_target.exists():
                shutil.rmtree(assets_target)
            shutil.copytree(ROOT_DIR / "assets", assets_target)
            print(f"Verified duplicate root assets sync at: {assets_target}")
        except Exception as ea:
            print(f"Assets sync note: {ea}")

    # Environment configuration sync
    if release:
        env_example = ROOT_DIR / ".env.example"
        if env_example.exists():
            shutil.copy2(env_example, dist_dir / ".env.example")
        # Strip any PyInstaller-embedded backend/data or .env artifacts in _internal
        internal_data = dist_dir / "_internal" / "backend" / "data"
        if internal_data.exists():
            shutil.rmtree(internal_data, ignore_errors=True)
        # Zero-secret & zero-DB release audit
        leaked = [
            p for p in dist_dir.rglob("*")
            if p.name == ".env" or p.suffix in {".db", ".db-wal", ".db-shm"} or p.name == "chroma_db"
        ]
        if leaked:
            raise RuntimeError(f"Release build audit failed; sensitive/local files found: {leaked}")
        print("Verified zero-secret, zero-DB release bundle.")
    else:
        env_file = ROOT_DIR / ".env"
        if env_file.exists():
            try:
                shutil.copy2(env_file, dist_dir / ".env")
                print(f"Verified environment configuration sync at: {dist_dir / '.env'}")
            except Exception as ee:
                print(f"Env sync note: {ee}")

    if exe_path.exists():
        print(f"\nStandalone Windows executable built successfully at:\n{exe_path}")
        if not release:
            create_start_menu_shortcut(exe_path, icon)
    else:
        print(f"\nBuild finished. Check dist/ directory.")


def create_start_menu_shortcut(target_exe: Path, icon_path: Path) -> Optional[Path]:
    """Creates a Windows Start Menu shortcut (ROSY.lnk) with ROSY's official icon."""
    if os.name != "nt":
        return None
    try:
        programs_dir = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        if not programs_dir.exists():
            return None
        shortcut_path = programs_dir / "ROSY.lnk"
        ps_script = (
            f'$ws = New-Object -ComObject WScript.Shell; '
            f'$s = $ws.CreateShortcut("{str(shortcut_path)}"); '
            f'$s.TargetPath = "{str(target_exe)}"; '
            f'$s.WorkingDirectory = "{str(target_exe.parent)}"; '
            f'$s.IconLocation = "{str(icon_path)}"; '
            f'$s.Description = "ROSY Multimodal AI Companion"; '
            f'$s.Save()'
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=True)
        print(f"Created Windows Start Menu shortcut at: {shortcut_path}")
        return shortcut_path
    except Exception as e:
        print(f"Start Menu shortcut note: {e}")
        return None


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Build ROSY Windows executable")
    parser.add_argument("--release", action="store_true", help="Build clean zero-secret release bundle")
    args = parser.parse_args()
    build_exe(release=args.release)
