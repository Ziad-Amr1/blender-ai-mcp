"""MCP tools for optional Sculta-to-Blender geometry handoff."""
from pathlib import Path
import tempfile
from typing import Annotated, Any, Dict

from mcp.types import ToolAnnotations
from pydantic import Field

from .sculta_client import (
    DEFAULT_TIMEOUT_SECONDS,
    MAX_SCRIPT_BYTES,
    MAX_TIMEOUT_SECONDS,
    ScultaClient,
)


def register_sculta_tools(mcp, blender_client) -> None:
    """Register optional Sculta tools without changing the existing Blender bridge."""
    sculta = ScultaClient()

    @mcp.tool(
        name="blender_sculta_status",
        description="Check whether the optional external Sculta CLI is installed and report its version.",
        annotations=ToolAnnotations(
            readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
        ),
    )
    async def blender_sculta_status() -> Dict[str, Any]:
        return sculta.get_status()

    @mcp.tool(
        name="blender_sculta_model_to_scene",
        description=(
            "Evaluate a bounded Sculta-Pipe script with filesystem imports disabled and strict geometry checks enabled by default; "
            "export all named parts to a temporary GLB; then append that GLB to the connected Blender scene. "
            "Requires the Sculta CLI, a connected local Blender bridge, and BLENDER_ALLOW_PYTHON_EXEC=true on that trusted host. "
            "This operation does not delete or replace existing Blender objects."
        ),
        annotations=ToolAnnotations(
            readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False
        ),
    )
    async def blender_sculta_model_to_scene(
        script: Annotated[str, Field(
            description=f"Sculta-Pipe geometry script (not Python). Maximum size: {MAX_SCRIPT_BYTES} UTF-8 bytes.",
            min_length=1,
            max_length=MAX_SCRIPT_BYTES,
        )],
        unit: Annotated[str, Field(description="Initial model unit: m, cm, mm, um, in, or ft.")] = "m",
        strict: Annotated[bool, Field(description="Reject invalid geometry when true. Default: true.")] = True,
        critique: Annotated[bool, Field(description="Include Sculta craftsmanship and part-contact diagnostics.")] = True,
        timeout_seconds: Annotated[int, Field(
            description=f"Maximum Sculta runtime in seconds (1-{MAX_TIMEOUT_SECONDS})."
        )] = DEFAULT_TIMEOUT_SECONDS,
    ) -> Dict[str, Any]:
        status = blender_client.get_status()
        if status.get("status") != "connected":
            return {
                "success": False,
                "stage": "blender_connection",
                "error": "Blender bridge is not connected. Start the local bridge before requesting a handoff.",
                "bridge": status,
            }

        cli_status = sculta.get_status()
        if not cli_status.get("available"):
            return {
                "success": False,
                "stage": "sculta_discovery",
                "error": cli_status.get("error", "Sculta CLI is unavailable."),
                "sculta": cli_status,
            }

        with tempfile.TemporaryDirectory(prefix="blender-ai-sculta-") as temp_dir:
            output_path = Path(temp_dir) / "sculta_handoff.glb"
            evaluated = sculta.evaluate_to_glb(
                script=script,
                output_path=str(output_path),
                unit=unit,
                strict=strict,
                critique=critique,
                timeout_seconds=timeout_seconds,
            )
            if not evaluated.get("success"):
                return evaluated

            imported = blender_client.import_model(str(output_path))
            if imported.get("success") is False or imported.get("http_code") == 403:
                return {
                    "success": False,
                    "stage": "blender_import",
                    "error": (
                        "Sculta generated the GLB, but Blender did not import it. "
                        "Check BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local Blender host."
                    ),
                    "sculta": evaluated,
                    "blender_import": imported,
                }

            validation = blender_client.validate_scene()
            return {
                "success": True,
                "stage": "complete",
                "sculta": {
                    "observation": evaluated.get("observation"),
                    "unit": evaluated.get("unit"),
                    "strict": evaluated.get("strict"),
                    "critique": evaluated.get("critique"),
                    "glb_size_bytes": evaluated.get("size_bytes"),
                },
                "blender_import": imported,
                "blender_validation": validation,
                "handoff": "Temporary GLB imported additively; temporary file is removed after the import call.",
                "non_destructive_to_existing_scene": True,
            }
