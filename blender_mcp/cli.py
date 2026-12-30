"""CLI entry point for Blender AI MCP (`blender-mcp` and `blender-mcp doctor`)."""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from typing import Any, Dict, List, Optional

from . import __version__
from .blender_client import BlenderClient, DEFAULT_BRIDGE_URL
from .operations.registry import get_default_registry
from .portability import (
    check_directory_writable,
    discover_blender,
    get_transfer_storage_dir,
    get_workflow_storage_dir,
)


def run_doctor(bridge_url: Optional[str] = None, auth_token: Optional[str] = None) -> Dict[str, Any]:
    """Run comprehensive cross-platform diagnostics and return structured results."""
    url = bridge_url or os.environ.get("BLENDER_BRIDGE_URL", DEFAULT_BRIDGE_URL)
    token = auth_token or os.environ.get("BLENDER_BRIDGE_AUTH_TOKEN", "").strip() or None
    allow_exec = os.environ.get("BLENDER_ALLOW_PYTHON_EXEC", "false").strip().lower() in ("true", "1", "yes")
    allow_non_loopback = os.environ.get("BLENDER_BRIDGE_ALLOW_NON_LOOPBACK", "false").strip().lower() in ("true", "1", "yes")

    blender_info = discover_blender()
    wf_check = check_directory_writable(get_workflow_storage_dir())
    tx_check = check_directory_writable(get_transfer_storage_dir())

    client = BlenderClient(bridge_url=url, timeout=3.0, auth_token=token)
    bridge_status = client.get_status()
    bridge_connected = bridge_status.get("status") == "connected"

    remediations: List[str] = []
    if not blender_info["found"]:
        remediations.append(blender_info.get("remediation", "Install Blender 3.6+ or set BLENDER_BIN."))
    if not bridge_connected:
        remediations.append(
            f"Blender bridge is not reachable at {url}. Open Blender and run blender_mcp/blender_bridge.py."
        )
    if not wf_check["writable"]:
        remediations.append(f"Workflow storage directory is not writable: {wf_check.get('error')}")
    if not tx_check["writable"]:
        remediations.append(f"File-transfer temp directory is not writable: {tx_check.get('error')}")

    return {
        "package": "blender-ai-mcp",
        "version": __version__,
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python_version": platform.python_version(),
        },
        "blender": blender_info,
        "bridge": {
            "url": url,
            "connected": bridge_connected,
            "auth_token_configured": token is not None,
            "allow_python_exec_env": allow_exec,
            "allow_non_loopback_env": allow_non_loopback,
            "status_payload": bridge_status,
        },
        "storage": {
            "workflow_dir": wf_check,
            "transfer_dir": tx_check,
        },
        "capabilities": {
            "structured_operations_count": len(get_default_registry().list_operations()),
            "structured_operations_work_without_python_exec": True,
            "supported_import_export_formats": ["stl", "obj", "fbx", "gltf", "glb", "ply"],
        },
        "healthy": blender_info["found"] and wf_check["writable"] and tx_check["writable"],
        "remediations": remediations,
    }


def main(argv: Optional[List[str]] = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    if not args_list:
        from .mcp_server import main as run_mcp_server

        run_mcp_server()
        return 0

    parser = argparse.ArgumentParser(
        prog="blender-mcp",
        description="Blender AI MCP server and diagnostics CLI.",
    )
    sub = parser.add_subparsers(dest="command")
    doc = sub.add_parser("doctor", help="Inspect environment, Blender discovery, bridge connectivity, and storage.")
    doc.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON output.")
    doc.add_argument("--bridge-url", default=None, help="Override Blender bridge URL.")
    sub.add_parser("serve", help="Start the FastMCP stdio server (default when no subcommand is passed).")

    parsed = parser.parse_args(args_list)
    if parsed.command == "doctor":
        report = run_doctor(bridge_url=parsed.bridge_url)
        if parsed.as_json:
            print(json.dumps(report, indent=2))
        else:
            print(f"blender-ai-mcp v{report['version']} ({report['platform']['system']} {report['platform']['machine']}, Python {report['platform']['python_version']})")
            print(f"Blender:  {'FOUND: ' + str(report['blender']['version']) + ' @ ' + str(report['blender']['path']) if report['blender']['found'] else 'NOT FOUND'}")
            print(f"Bridge:   {'CONNECTED' if report['bridge']['connected'] else 'DISCONNECTED'} ({report['bridge']['url']})")
            print(f"Exec Opt: BLENDER_ALLOW_PYTHON_EXEC={report['bridge']['allow_python_exec_env']} (structured ops: {report['capabilities']['structured_operations_count']})")
            print(f"Storage:  workflows={'OK' if report['storage']['workflow_dir']['writable'] else 'FAIL'}, transfers={'OK' if report['storage']['transfer_dir']['writable'] else 'FAIL'}")
            if report["remediations"]:
                print("Remediations:")
                for r in report["remediations"]:
                    print(f"  - {r}")
        return 0 if report["healthy"] else 1

    from .mcp_server import main as run_mcp_server

    run_mcp_server()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
