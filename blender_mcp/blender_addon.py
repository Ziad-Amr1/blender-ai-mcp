"""Safe companion panel for Blender AI MCP.

The old add-on embedded a second unauthenticated HTTP server and arbitrary
Python execution endpoint. That implementation has been intentionally
removed. Use the maintained blender_mcp/blender_bridge.py entry point, which
enforces authentication policy, explicit Python-execution opt-in and
main-thread dispatch.
"""
bl_info = {
    "name": "Blender AI MCP Bridge",
    "author": "Ziad Amr",
    "version": (2, 0, 0),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar > AI Bridge",
    "description": "Safe setup guidance for the maintained Blender AI MCP bridge.",
    "category": "Development",
}

import bpy  # noqa: E402


class VIEW3D_PT_AIBridgePanel(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "AI Bridge"
    bl_label = "Blender AI MCP"

    def draw(self, context):
        layout = self.layout
        box = layout.box()
        box.label(text="Legacy embedded server disabled", icon="ERROR")
        box.label(text="The old add-on exposed unauthenticated Python execution.")
        box.label(text="Use the hardened package bridge instead.")
        box.separator()
        box.label(text="1. Open the repository folder in Blender.")
        box.label(text="2. Open blender_mcp/blender_bridge.py in the Text Editor.")
        box.label(text="3. Run Script to start the protected bridge.")
        box.label(text="4. Start the MCP server from your AI client.")
        box.separator()
        box.label(text="Python execution is disabled by default.")
        box.label(text="Enable it only for a trusted local workflow.")


CLASSES = (VIEW3D_PT_AIBridgePanel,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
