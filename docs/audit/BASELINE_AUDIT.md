# Baseline Audit — `blender-ai-mcp`

**Audit Date:** 2026-12-30  
**Repository:** `E:\course\03_Programming_Data\AI\Projects\blender-ai-mcp` (`https://github.com/Ziad-Amr1/blender-ai-mcp`)  
**Audited Branches:**
- `main` (`1e468f8`, tagged `v1.1.1`)
- `fix/audit-security-hygiene` (`afc8b04`, local checkpoint branch preserved untouched)
- `feat/blender-ai-agent-platform` (`ff77759`, Draft PR #1 — active development baseline)

---

## 1. Environment & Runtime Inventory

| Component | Baseline Value |
| :--- | :--- |
| **Operating System** | Windows (x86_64) |
| **Python** | `3.12.10` |
| **Blender Runtime** | `Blender 5.3.0` (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`, build `02f0899d78e3`) |
| **External Reference Tools Installed** | `sculta`: not installed · `baku`: not installed · `blood`: not installed · `bloodshot`: not installed |
| **Static / Test Tools Installed** | `pytest` (9.1.1), `ruff` |

---

## 2. Git & GitHub Baseline

- **Remote:** `origin` -> `https://github.com/Ziad-Amr1/blender-ai-mcp.git`
- **Tags:** `v1.0.0`, `v1.1.0`, `v1.1.1`
- **Open PR:** Draft PR #1 (`feat/blender-ai-agent-platform`, 30 commits ahead of `main`, +3,539 / -959 lines)
- **CI Status:** GitHub Actions CI green on both `main` (`46127315091`) and PR #1 (`51642897543`)
- **Branch Protection:** Not enabled on `main` (HTTP 404)
- **License Note:** `LICENSE` contains a 3-line custom permissive notice (`GitHub licenseInfo: Other`), whereas `pyproject.toml` and `glama.json` declare `MIT`. Per policy, the existing `LICENSE` text is preserved untouched until the maintainer explicitly confirms the desired legal license.

---

## 3. Codebase & Test Baseline (`feat/blender-ai-agent-platform` @ `ff77759`)

- **Registered MCP Tools:** 30
  - Core 14 tools in `blender_mcp/mcp_server.py`
  - 7 agent tools in `blender_mcp/agent_tools.py`
  - 5 architectural workflow/QA tools in `blender_mcp/architectural_agent_tools.py`
  - 2 capability tools in `blender_mcp/capability_tools.py`
  - 2 optional Sculta tools in `blender_mcp/sculta_tools.py`
- **Pytest Baseline (`python -m pytest --cov=blender_mcp`):**
  - **69 passed, 0 failed** in 22.25s (including 6 live headless Blender 5.3 tests in `tests/test_live_integration.py`)
  - **Total Statement Coverage:** 60% (1,459 statements, 589 missed; bridge code runs in a separate Blender subprocess)

---

## 4. Key Gaps Identified in Baseline

1. **Security & Bridge Hardening (Phase 02):**
   - `blender_client.py:128` still uses `eval(res["result"])` on fallback scene inspection.
   - `blender_bridge.py` uses single-threaded `HTTPServer` rather than `ThreadingHTTPServer`, lacks `MAX_BODY_BYTES` / `Content-Type` validation, lacks bounded `TASK_QUEUE(maxsize=...)`, and sets permissive `Access-Control-Allow-Origin: *` unconditionally.
2. **Structured Operations Coupling (Phase 03):**
   - All modeling, transform, modifier, material, camera/light, render, and import/export operations still generate Python code strings and submit them to `POST /execute`, making them unusable under the secure default `BLENDER_ALLOW_PYTHON_EXEC=false`.
3. **Native Geometry, Scene Intelligence, QA & Collision (Phases 04–06):**
   - No native typed Boolean/CSG, semantic face/edge classification, filtered spatial scene queries, or narrow-phase `BVHTree` collision detection.
4. **Transactions, Snapshots & Recovery (Phase 07):**
   - No native scene snapshot/checkpoint/rollback mechanism.
5. **Portability, File Locality & Diagnostics (Phase 10):**
   - No cross-platform Blender discovery utility, no remote/portable file-transfer contract with SHA-256 verification, and no `blender-mcp doctor` CLI.
6. **Metadata Sync (Phase 12–13):**
   - `glama.json` is out of sync with the expanded toolset on PR #1.
