"""
Blender AI MCP Package
======================
Model Context Protocol (MCP) server and live bidirectional bridge for Blender 3D.

Note: MCP server imports (`mcp`, `pydantic`) are loaded lazily so Blender's
bundled Python runtime can import stdlib-only bridge modules (`blender_bridge`,
`blender_ops_executor`, `operations`, `file_transfer`, `portability`) without
installing external MCP dependencies inside Blender.
"""

__version__ = "1.2.0"
__author__ = "Ziad Amr"

from .blender_client import BlenderClient

try:
    from .mcp_server import mcp, main
except ImportError:  # pragma: no cover - Blender bundled Python without mcp installed
    mcp = None
    main = None

__all__ = ["BlenderClient", "mcp", "main", "__version__"]
