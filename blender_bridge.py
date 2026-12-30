"""Compatibility entry point for the hardened package bridge.

Do not maintain a second HTTP bridge implementation here. The package module
owns authentication, execution opt-in, host-binding policy and main-thread
dispatch. Run this file from Blender's Text Editor when using the legacy path.
"""
from blender_mcp import blender_bridge  # noqa: F401
