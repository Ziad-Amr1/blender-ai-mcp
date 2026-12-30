# Test Strategy — `blender-ai-mcp`

## Test Layers

1. **Unit & Contract Tests (`tests/test_operations_and_portability.py`, `tests/test_blender_client.py`, `tests/test_bridge_security.py`, `tests/test_mcp_tools.py`, `tests/test_architectural_*.py`, `tests/test_workflow_*.py`, `tests/test_capability_registry.py`, `tests/test_domain_contracts.py`, `tests/test_alternative_evaluator.py`, `tests/test_sculta_client.py`):**
   - Pure Python, runs on every OS and Python 3.10–3.12 in CI without requiring a Blender installation.
   - Covers typed operation validation, boundary/NaN/Inf/invalid-enum inputs, `ManagedFileStore` SHA-256 & path-traversal rejection, safe `ast.literal_eval` fallback, `blender-mcp doctor`, workflow lifecycle states, and all 43 MCP tool annotations.
2. **Live Headless Blender Runtime Tests (`tests/test_live_integration.py`, `tests/test_live_platform_runtime.py`):**
   - Discovers Blender cross-platform via `blender_mcp.portability.discover_blender()` (skips cleanly with `pytest.mark.skipif` when Blender is absent, e.g. on standard GitHub Actions runners).
   - Verifies real main-thread `bpy` execution, HTTP 403/413/415 security boundaries, native primitives/transforms/Booleans/arrays/parametric components/face classification/filtered inspection/`bmesh` QA/`BVHTree` collisions/scoped snapshots & rollback/deterministic Cycles rendering/STL export & SHA-256 file transfer **with `BLENDER_ALLOW_PYTHON_EXEC=false`**.
3. **Static & Packaging Verification:**
   - `python -m compileall blender_mcp tests`
   - `ruff check`
   - `python -m build` + `twine check dist/*`
