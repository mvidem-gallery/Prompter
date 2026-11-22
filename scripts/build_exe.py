"""Build a standalone Windows executable for Prompter using PyInstaller.

Default behavior:
1. Builds the React/Vite frontend bundle in ``src/frontend/dist``
   (unless ``--skip-frontend-build`` is passed).
2. Runs PyInstaller in ``--onedir --windowed`` mode (or ``--onefile`` when
   requested) with ``workpath`` and ``specpath`` placed in a temporary
   directory so ``build/`` and ``*.spec`` never clutter the repository,
   bundling ``src/frontend/dist`` and ``scripts/remote_whisper_server.py``.
3. In ``--onedir`` mode, copies ``config.json`` and ``keys.py`` from the
   repository root into ``dist/<name>/`` if they exist on disk.
4. Optionally creates a Windows Desktop ``.lnk`` shortcut pointing to the
   generated ``Prompter.exe`` when ``--shortcut`` is passed.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_APP_NAME = "Prompter"
RUNTIME_CONFIG_FILES: tuple[str, ...] = ("config.json", "keys.py")

HIDDEN_IMPORTS: tuple[str, ...] = (
    # FastAPI / Uvicorn / WebSocket stack
    "fastapi",
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "websockets",
    "httpx",
    "webview",
    # Prompter backend & providers
    "backend",
    "backend.core",
    "backend.core.config",
    "backend.core.events",
    "backend.core.logging",
    "backend.audio",
    "backend.audio.devices",
    "backend.audio.recorder",
    "backend.audio.transcriber",
    "backend.providers",
    "backend.providers.base",
    "backend.providers.gemini",
    "backend.providers.openai_whisper",
    "backend.providers.remote_whisper",
    "backend.providers.whisper_local",
    "backend.server",
    "backend.server.app",
    "backend.server.schemas",
    "backend.server.ws",
    "backend.session",
    "backend.session.context_files",
    "backend.session.exporter",
    "backend.session.store",
    "custom_speech_recognition",
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the Prompter executable build script."""
    parser = argparse.ArgumentParser(
        description="Build Prompter.exe with PyInstaller (--onedir by default)."
    )
    parser.add_argument(
        "--skip-frontend-build",
        action="store_true",
        help="Skip running 'npm run build' in src/frontend (requires existing src/frontend/dist).",
    )
    parser.add_argument(
        "--onefile",
        action="store_true",
        help="Build a single-file executable instead of --onedir.",
    )
    parser.add_argument(
        "--console",
        action="store_true",
        help="Keep console window visible instead of --windowed.",
    )
    parser.add_argument(
        "--shortcut",
        action="store_true",
        help="Create a Windows Desktop .lnk shortcut pointing to the built executable.",
    )
    parser.add_argument(
        "--name",
        default=DEFAULT_APP_NAME,
        help=f"Output executable/bundle name (default: {DEFAULT_APP_NAME}).",
    )
    parser.add_argument(
        "--dist-dir",
        type=Path,
        default=REPO_ROOT / "dist",
        help="Output directory for the built bundle (default: ./dist).",
    )
    return parser.parse_args(argv)


def build_frontend(repo_root: Path) -> Path:
    """Build src/frontend into src/frontend/dist using npm."""
    frontend_dir = repo_root / "src" / "frontend"
    pkg_json = frontend_dir / "package.json"
    if not pkg_json.is_file():
        raise FileNotFoundError(f"Frontend package.json not found: {pkg_json}")

    npm_exe = shutil.which("npm")
    if npm_exe is None:
        raise RuntimeError("npm executable not found in PATH. Install Node.js/npm or pass --skip-frontend-build.")

    if not (frontend_dir / "node_modules").is_dir():
        install_cmd = (
            [npm_exe, "ci"]
            if (frontend_dir / "package-lock.json").is_file()
            else [npm_exe, "install"]
        )
        print(f"[build_exe] Installing frontend dependencies ({' '.join(install_cmd)})...")
        subprocess.run(install_cmd, cwd=frontend_dir, check=True)

    print("[build_exe] Building React/Vite frontend (npm --prefix src/frontend run build)...")
    subprocess.run([npm_exe, "--prefix", str(frontend_dir), "run", "build"], cwd=repo_root, check=True)

    dist_dir = frontend_dir / "dist"
    if not dist_dir.is_dir():
        raise RuntimeError(f"Frontend build did not produce {dist_dir}")
    return dist_dir


def build_pyinstaller_command(
    *,
    repo_root: Path,
    frontend_dist: Path,
    dist_dir: Path,
    work_dir: Path,
    spec_dir: Path,
    app_name: str,
    onefile: bool,
    windowed: bool,
) -> list[str]:
    """Assemble the PyInstaller CLI command."""
    entrypoint = repo_root / "main.py"
    src_dir = repo_root / "src"
    remote_whisper_script = repo_root / "scripts" / "remote_whisper_server.py"
    if not remote_whisper_script.is_file():
        raise FileNotFoundError(
            f"Remote Whisper server script not found: {remote_whisper_script}"
        )

    add_data_args = (
        f"{frontend_dist}{os.pathsep}frontend/dist",
        f"{remote_whisper_script}{os.pathsep}scripts",
    )

    cmd: list[str] = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile" if onefile else "--onedir",
        "--windowed" if windowed else "--console",
        "--name",
        app_name,
        "--paths",
        str(src_dir),
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
    ]
    for add_data_arg in add_data_args:
        cmd.extend(["--add-data", add_data_arg])
    for hidden_import in HIDDEN_IMPORTS:
        cmd.extend(["--hidden-import", hidden_import])

    cmd.append(str(entrypoint))
    return cmd


def resolve_built_executable(dist_dir: Path, app_name: str, onefile: bool) -> Path:
    """Return the expected path to the built Prompter executable."""
    exe_name = f"{app_name}.exe" if sys.platform == "win32" else app_name
    if onefile:
        return dist_dir / exe_name
    return dist_dir / app_name / exe_name


def copy_runtime_files(repo_root: Path, bundle_dir: Path) -> list[Path]:
    """Copy optional runtime config/key files from repo_root into bundle_dir if present."""
    copied: list[Path] = []
    for filename in RUNTIME_CONFIG_FILES:
        src = repo_root / filename
        if src.is_file():
            dst = bundle_dir / filename
            shutil.copy2(src, dst)
            copied.append(dst)
    return copied


def create_desktop_shortcut(target_exe: Path, shortcut_name: str = DEFAULT_APP_NAME) -> Path:
    """Create a Windows Desktop .lnk shortcut pointing to target_exe."""
    if sys.platform != "win32":
        raise RuntimeError("--shortcut is only supported on Windows.")
    if not target_exe.is_file():
        raise FileNotFoundError(f"Cannot create shortcut; executable not found: {target_exe}")

    desktop_dir = Path.home() / "Desktop"
    if not desktop_dir.is_dir():
        raise FileNotFoundError(f"Desktop directory not found: {desktop_dir}")

    shortcut_path = desktop_dir / f"{shortcut_name}.lnk"
    ps_target = str(target_exe).replace("'", "''")
    ps_workdir = str(target_exe.parent).replace("'", "''")
    ps_shortcut = str(shortcut_path).replace("'", "''")

    ps_script = (
        "$WshShell = New-Object -ComObject WScript.Shell; "
        f"$Shortcut = $WshShell.CreateShortcut('{ps_shortcut}'); "
        f"$Shortcut.TargetPath = '{ps_target}'; "
        f"$Shortcut.WorkingDirectory = '{ps_workdir}'; "
        "$Shortcut.Description = 'Prompter - Live Transcription and AI Assistant'; "
        "$Shortcut.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
        check=True,
    )
    return shortcut_path


def main(argv: list[str] | None = None) -> int:
    """Build Prompter.exe and optionally create a Desktop shortcut."""
    args = parse_args(argv)
    dist_dir = args.dist_dir.resolve()

    if args.skip_frontend_build:
        frontend_dist = REPO_ROOT / "src" / "frontend" / "dist"
        if not frontend_dist.is_dir():
            print(
                f"[build_exe] ERROR: {frontend_dist} does not exist. Run without --skip-frontend-build.",
                file=sys.stderr,
            )
            return 1
    else:
        frontend_dist = build_frontend(REPO_ROOT)

    with tempfile.TemporaryDirectory(prefix="prompter-pyinstaller-") as tmp_dir:
        tmp_path = Path(tmp_dir)
        work_dir = tmp_path / "build"
        spec_dir = tmp_path / "spec"
        work_dir.mkdir(parents=True, exist_ok=True)
        spec_dir.mkdir(parents=True, exist_ok=True)

        cmd = build_pyinstaller_command(
            repo_root=REPO_ROOT,
            frontend_dist=frontend_dist,
            dist_dir=dist_dir,
            work_dir=work_dir,
            spec_dir=spec_dir,
            app_name=args.name,
            onefile=args.onefile,
            windowed=not args.console,
        )
        print(f"[build_exe] Running PyInstaller ({' '.join(cmd[:8])} ...)...")
        subprocess.run(cmd, cwd=REPO_ROOT, check=True)

    exe_path = resolve_built_executable(dist_dir, args.name, args.onefile)
    if not exe_path.is_file():
        print(f"[build_exe] ERROR: Expected executable not found at {exe_path}", file=sys.stderr)
        return 1

    print(f"[build_exe] Successfully built: {exe_path}")

    if not args.onefile:
        for copied_file in copy_runtime_files(REPO_ROOT, exe_path.parent):
            print(f"[build_exe] Copied runtime file: {copied_file}")

    if args.shortcut:
        shortcut_path = create_desktop_shortcut(exe_path, shortcut_name=args.name)
        print(f"[build_exe] Created Desktop shortcut: {shortcut_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
