# Test & Verification Results — `blender-ai-mcp`

**Date:** 2026-12-30  
**Host:** Windows 11 (AMD64) · Python `3.12.10` · Blender `5.3.0` (`02f0899d78e3`)

## 1. Automated Test Suite

- **Command:** `python -m pytest -q --tb=short`
- **Result:** **93 passed, 0 failed** in `22.50s`
- **Breakdown:**
  - **83 pure-Python unit/contract/security/MCP tests:** 83/83 passed (operations validation, boundary NaN/Inf/enum inputs, `ManagedFileStore` SHA-256 & path traversal, safe `ast.literal_eval`, `blender-mcp doctor`, 43 MCP tool annotations, architectural planning/QA/scoring, workflow persistence, bridge security & queue draining).
  - **6 live headless Blender 5.3 bridge tests (`tests/test_live_integration.py`):** 6/6 passed (connection, main-thread proof, lifecycle create/transform/export/delete, concurrent requests, `BLENDER_ALLOW_PYTHON_EXEC=false` refusal, auth token enforcement).
  - **4 live headless Blender 5.3 secure-mode platform tests (`tests/test_live_platform_runtime.py`, `BLENDER_ALLOW_PYTHON_EXEC=false`):** 4/4 passed:
    1. HTTP 403 on `/execute`, HTTP 415 on invalid `Content-Type`, HTTP 413 on oversized body.
    2. Native primitive creation, transform, Boolean `DIFFERENCE`, semantic tagging, world-normal face classification, parametric wall, linear array, and filtered scene inspection.
    3. Native `bmesh` `geometry.validate`, narrow-phase `BVHTree` `scene.check_collisions`, and `snapshot.create` / `snapshot.diff` / `snapshot.restore` rollback.
    4. Native STL export, `/files/upload` + `/files/download` SHA-256 round-trip + `/files/delete`, and deterministic Cycles PNG render + `render.validate_output`.

## 2. Static Checks & Packaging

- **`ruff check` (all new platform modules):** `All checks passed!` (0 warnings)
- **`python -m compileall -q blender_mcp tests`:** Exit code `0`
- **`python -m build`:** Successfully built `.tar.gz` and `.whl`
- **`python -m blender_mcp.cli doctor --json`:** Discovered `Blender 5.3.0`, reported `structured_operations_count: 30`, `structured_operations_work_without_python_exec: true`, writable storage dirs, `healthy: true`.
