# Test & Verification Results — `blender-ai-mcp`

**Date:** 2026-12-30  
**Host:** Windows 11 (AMD64) · Python `3.12.10` · Blender `5.3.0` (`02f0899d78e3`)

## 1. Automated Test Suite

- **Command:** `python -m pytest -q --tb=short`
- **Result:** **96 passed, 0 failed** (verified on Windows 11 + Python 3.12.10 + Blender 5.3.0)
- **Breakdown:**
  - **85 pure-Python unit/contract/security/MCP tests:** 85/85 passed (including concurrent `ManagedFileStore` uploads, Boolean `apply=False, remove_cutter=True` rejection, and all 43 MCP tool annotations).
  - **6 live headless Blender 5.3 bridge tests (`tests/test_live_integration.py`):** 6/6 passed.
  - **5 live headless Blender 5.3 secure-mode platform tests (`tests/test_live_platform_runtime.py`, `BLENDER_ALLOW_PYTHON_EXEC=false`):** 5/5 passed (HTTP 403/413/415, native modeling/Booleans/arrays/parametric/face classification, `bmesh` QA & `BVHTree` collision & snapshot rollback, Cycles PNG render & `/files/*` SHA-256 transfer, and `ai_*` tag parity + parent-child snapshot restoration).

## 2. Static Checks & Packaging

- **`ruff check` (all new platform modules):** `All checks passed!` (0 warnings)
- **`python -m compileall -q blender_mcp tests`:** Exit code `0`
- **`python -m build`:** Successfully built `.tar.gz` and `.whl`
- **`python -m blender_mcp.cli doctor --json`:** Discovered `Blender 5.3.0`, reported `structured_operations_count: 30`, `structured_operations_work_without_python_exec: true`, writable storage dirs, `healthy: true`.
