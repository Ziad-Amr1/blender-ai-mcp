"""Safe subprocess adapter for the optional Sculta CLI."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

SUPPORTED_UNITS = {"m", "cm", "mm", "um", "in", "ft"}
MAX_SCRIPT_BYTES = 64 * 1024
DEFAULT_TIMEOUT_SECONDS = 30
MAX_TIMEOUT_SECONDS = 120


class ScultaClient:
    """Launch Sculta as a separate process and exchange geometry through GLB."""

    def __init__(self, binary: Optional[str] = None) -> None:
        configured = binary or os.environ.get("SCULTA_BIN")
        self.executable = configured or shutil.which("sculta") or shutil.which("sculta.exe")

    def get_status(self) -> Dict[str, Any]:
        if not self.executable:
            return {
                "available": False,
                "executable": None,
                "error": "Sculta CLI was not found. Set SCULTA_BIN or add sculta to PATH.",
            }
        try:
            completed = subprocess.run(
                [self.executable, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                shell=False,
            )
        except FileNotFoundError:
            return {"available": False, "executable": self.executable,
                    "error": "Configured Sculta executable does not exist or cannot be launched."}
        except subprocess.TimeoutExpired:
            return {"available": False, "executable": self.executable,
                    "error": "Sculta version check timed out."}
        except OSError as exc:
            return {"available": False, "executable": self.executable,
                    "error": f"Sculta could not be launched: {exc}"}

        version_text = (completed.stdout or completed.stderr or "").strip()
        return {
            "available": completed.returncode == 0,
            "executable": self.executable,
            "version": version_text[:200] if version_text else None,
            "return_code": completed.returncode,
            "error": None if completed.returncode == 0 else (completed.stderr or "Version check failed")[-2000:],
            "integration": "external-process + GLB handoff",
        }

    def evaluate_to_glb(
        self,
        script: str,
        output_path: str,
        unit: str = "m",
        strict: bool = True,
        critique: bool = True,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> Dict[str, Any]:
        """Evaluate Sculta-Pipe from stdin, then export all named parts to GLB."""
        if not self.executable:
            return {"success": False, "stage": "sculta_discovery",
                    "error": "Sculta CLI was not found. Set SCULTA_BIN or add sculta to PATH."}
        if not isinstance(script, str) or not script.strip():
            return {"success": False, "stage": "input_validation",
                    "error": "Sculta script must be a non-empty string."}
        if len(script.encode("utf-8")) > MAX_SCRIPT_BYTES:
            return {"success": False, "stage": "input_validation",
                    "error": f"Sculta script exceeds the {MAX_SCRIPT_BYTES}-byte limit."}
        if unit not in SUPPORTED_UNITS:
            return {"success": False, "stage": "input_validation",
                    "error": f"Unsupported unit '{unit}'. Allowed units: {', '.join(sorted(SUPPORTED_UNITS))}."}
        if not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= MAX_TIMEOUT_SECONDS:
            return {"success": False, "stage": "input_validation",
                    "error": f"timeout_seconds must be an integer from 1 to {MAX_TIMEOUT_SECONDS}."}

        output = Path(output_path).expanduser().resolve()
        if output.suffix.lower() != ".glb":
            return {"success": False, "stage": "input_validation",
                    "error": "Sculta handoff output must use the .glb extension."}
        if output.exists():
            return {"success": False, "stage": "input_validation",
                    "error": "Refusing to overwrite an existing output file."}
        try:
            output.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return {"success": False, "stage": "output_setup",
                    "error": f"Could not prepare output directory: {exc}"}

        command = [
            self.executable, "eval", "--json", "--no-fs", "--unit", unit,
            "--scene", "--out", str(output), "--strict" if strict else "--no-strict",
        ]
        if critique:
            command.append("--critique")
        command.append("-")

        try:
            completed = subprocess.run(
                command,
                input=script,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_seconds,
                check=False,
                shell=False,
            )
        except subprocess.TimeoutExpired:
            return {"success": False, "stage": "sculta_evaluation",
                    "error": f"Sculta evaluation exceeded the {timeout_seconds}-second timeout.",
                    "timeout_seconds": timeout_seconds}
        except OSError as exc:
            return {"success": False, "stage": "sculta_evaluation",
                    "error": f"Sculta could not be launched: {exc}"}

        stdout = (completed.stdout or "").strip()
        stderr = (completed.stderr or "").strip()
        try:
            observation = json.loads(stdout) if stdout else None
        except json.JSONDecodeError:
            observation = None

        if completed.returncode != 0:
            return {
                "success": False,
                "stage": "sculta_evaluation",
                "exit_code": completed.returncode,
                "observation": observation,
                "stdout_excerpt": stdout[-4000:],
                "stderr_excerpt": stderr[-4000:],
                "error": "Sculta rejected the script or failed to export geometry.",
            }
        if not isinstance(observation, dict):
            return {"success": False, "stage": "sculta_evaluation",
                    "error": "Sculta did not return a JSON observation.",
                    "stdout_excerpt": stdout[-4000:], "stderr_excerpt": stderr[-4000:]}
        if not output.is_file():
            return {"success": False, "stage": "sculta_export",
                    "observation": observation,
                    "error": "Sculta reported success but did not create the requested GLB file.",
                    "stderr_excerpt": stderr[-4000:]}

        return {
            "success": True,
            "stage": "sculta_export",
            "observation": observation,
            "output_file": str(output),
            "size_bytes": output.stat().st_size,
            "stderr_excerpt": stderr[-2000:] if stderr else None,
            "strict": strict,
            "critique": critique,
            "unit": unit,
        }
