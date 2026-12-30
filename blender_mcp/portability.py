"""Cross-platform portability utilities and Blender executable discovery.

No user-specific absolute paths or Windows-only assumptions are hard-coded here.
All paths use pathlib.Path, environment variables, shutil.which, and OS-aware
standard install roots.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional


def candidate_blender_paths() -> List[Path]:
    """Return OS-appropriate candidate paths where Blender may be installed."""
    candidates: List[Path] = []
    env_bin = os.environ.get("BLENDER_BIN", "").strip()
    if env_bin:
        candidates.append(Path(env_bin))

    which_bin = shutil.which("blender")
    if which_bin:
        candidates.append(Path(which_bin))

    system = platform.system().lower()
    if system == "windows":
        program_files = [
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        ]
        for root_str in program_files:
            base = Path(root_str) / "Blender Foundation"
            if base.is_dir():
                for child in sorted(base.iterdir(), reverse=True):
                    exe = child / "blender.exe"
                    if exe.is_file():
                        candidates.append(exe)
    elif system == "darwin":
        mac_app = Path("/Applications/Blender.app/Contents/MacOS/Blender")
        if mac_app.is_file():
            candidates.append(mac_app)
    else:
        for p in (
            Path("/usr/bin/blender"),
            Path("/usr/local/bin/blender"),
            Path("/snap/bin/blender"),
            Path.home() / ".local" / "bin" / "blender",
        ):
            if p.is_file():
                candidates.append(p)

    # Deduplicate preserving order
    seen = set()
    unique: List[Path] = []
    for c in candidates:
        key = str(c)
        if key not in seen:
            seen.add(key)
            unique.append(c)
    return unique


def discover_blender() -> Dict[str, Any]:
    """Discover a runnable Blender executable and probe its version string."""
    for cand in candidate_blender_paths():
        if not cand.is_file():
            continue
        version_str: Optional[str] = None
        try:
            proc = subprocess.run(
                [str(cand), "--version"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                version_str = proc.stdout.strip().splitlines()[0]
        except Exception:
            version_str = None
        return {
            "found": True,
            "path": str(cand),
            "version": version_str,
        }
    return {
        "found": False,
        "path": None,
        "version": None,
        "remediation": "Install Blender 3.6+ or set BLENDER_BIN to the Blender executable path.",
    }


def get_workflow_storage_dir() -> Path:
    """Resolve portable workflow checkpoint storage directory."""
    env_dir = os.environ.get("BLENDER_WORKFLOW_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.home() / ".blender-ai-mcp" / "workflows").resolve()


def get_transfer_storage_dir() -> Path:
    """Resolve sandboxed temporary file-transfer root directory."""
    env_dir = os.environ.get("BLENDER_BRIDGE_TRANSFER_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path(tempfile.gettempdir()) / "blender_ai_mcp_transfers").resolve()


def check_directory_writable(directory: Path) -> Dict[str, Any]:
    """Verify a directory can be created and written to safely."""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / f".probe_{os.getpid()}"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return {"path": str(directory), "writable": True}
    except Exception as exc:
        return {"path": str(directory), "writable": False, "error": str(exc)}
