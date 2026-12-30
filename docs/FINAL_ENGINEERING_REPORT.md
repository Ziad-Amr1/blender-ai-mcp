# Final Engineering Report — Blender AI MCP Evolution

**Date:** 2026-12-30  
**Repository:** `E:\course\03_Programming_Data\AI\Projects\blender-ai-mcp` (`https://github.com/Ziad-Amr1/blender-ai-mcp`)  
**Branch:** `feat/blender-ai-agent-platform` (Draft PR #1; `main` untouched)

---

## A. Project Evolution

- **Original Architecture (`main` / `v1.1.1`):** 14 MCP tools backed by `blender_client.py` generating Python code strings and submitting them to `POST /execute`. Under the secure default `BLENDER_ALLOW_PYTHON_EXEC=false`, all modeling, transform, modifier, material, render, and asset I/O operations failed. Legacy `blender_addon.py` and root duplicate scripts bypassed v1.1.0 security controls.
- **New Architecture (`feat/blender-ai-agent-platform` / `v1.2.0`):** Modular, agent-first 3D automation platform with **43 annotated MCP tools** and **30 native structured Blender operations** (`blender_mcp/operations/`, `blender_mcp/blender_ops_executor.py`, `POST /operate`, `GET /operations`) executing natively on Blender's main thread with **`BLENDER_ALLOW_PYTHON_EXEC=false`**.
- **Reference Learnings Applied Natively (Zero External Dependencies):** Semantic selectors & strict mesh validation (inspired by Sculta), zero-arbitrary-Python default & snapshots/rollback (inspired by Baku), explicit operation contracts & bounded lifecycles (inspired by Blood), and deterministic render configuration & output verification (inspired by Bloodshot). See [REFERENCE_PROJECTS_STUDY.md](research/REFERENCE_PROJECTS_STUDY.md).

## B. Security

- **Addressed:** Disabled legacy unauthenticated `blender_addon.py` HTTP server; replaced root duplicates with thin shims; removed `eval()` in `blender_client.py`; upgraded bridge to `ThreadingHTTPServer` with `MAX_BODY_BYTES` (413), `Content-Type` validation (415), bounded `TASK_QUEUE` (503), and loopback-only default CORS; decoupled standard modeling from `POST /execute`; added `ManagedFileStore` (`/files/*`) with SHA-256 verification and extension allowlists; added `SECURITY.md` and `.github/dependabot.yml`.
- **Remaining Risks:** Opt-in `BLENDER_ALLOW_PYTHON_EXEC=true` is not a sandbox; non-loopback plain HTTP requires TLS/VPN/SSH tunneling; `LICENSE` custom text vs `MIT` SPDX metadata discrepancy preserved pending maintainer decision.

## C. Geometry and Modeling

- **Implemented & Verified in Blender 5.3 (`BLENDER_ALLOW_PYTHON_EXEC=false`):** Primitives, transforms, duplicate/rename/parent/visibility/select, custom mesh creation, native Boolean CSG (`UNION`, `DIFFERENCE`, `INTERSECT`), linear/radial/grid procedural arrays, parametric 3D/architectural components, semantic custom-property tagging, world-normal face classification (`top`/`bottom`/`vertical`/`sloped`), read-only `bmesh` mesh integrity validation, and broad-phase AABB + narrow-phase `BVHTree` collision/clearance checks.
- **Known Limitations:** `blender_geometry_nodes_array` still uses `POST /execute` (requires opt-in `BLENDER_ALLOW_PYTHON_EXEC=true`); architectural QA remains metadata-based and does not certify code or structural compliance.

## D. Agent Platform

- **Implemented:** 43 MCP tools across core, platform, scene intelligence, geometry QA, collision, recovery, capability planning, and optional architectural workflows; explicit 7-state workflow lifecycle (`planned`, `ready`, `running`, `completed`, `failed`, `blocked`, `cancelled`); scoped scene snapshots (`snapshot.create`/`list`/`diff`/`restore`) with optional temporary `.blend` backup rollback.

## E. Portability

- **Tested Locally:** Windows 11 (AMD64), Python 3.12.10, Blender 5.3.0 (all 93 tests including 10 live headless Blender tests passed).
- **CI Matrix:** Ubuntu & Windows on Python 3.10, 3.11, 3.12 (pure-Python suite + CLI doctor smoke test + package build/twine check).
- **Unverified Platforms:** macOS and Linux real Blender runtimes were not locally available and are explicitly marked unverified in [PLATFORM_COMPATIBILITY.md](testing/PLATFORM_COMPATIBILITY.md).

## F. Testing

- **Total:** **93 passed, 0 failed** in `22.50s` (83 unit/contract/security tests + 10 live headless Blender 5.3 runtime tests).
- **Static & Build:** `ruff check` passed (0 errors), `compileall` passed (0 errors), `python -m build` succeeded, `blender-mcp doctor --json` verified.

## G. GitHub & Release Readiness

- **`main`:** Untouched (`1e468f8`, `v1.1.1`).
- **Preserved Checkpoint Branch:** `fix/audit-security-hygiene` (`afc8b04`).
- **Active PR Branch:** `feat/blender-ai-agent-platform` (updated and pushed to PR #1 for review; NOT auto-merged to `main`).
- **Topic Typo Fixed:** Replaced `"3"` with `"3d"` on GitHub.

## H. Remaining Work

1. Maintainer legal decision on `LICENSE` file text vs `MIT` SPDX metadata (and migrating `pyproject.toml` `license = { text = "MIT" }` once confirmed).
2. Enable GitHub branch protection on `main` requiring CI checks.
3. Optional future work: migrate `blender_geometry_nodes_array` to a native structured operation; add macOS/Linux Blender runtime CI runners if needed.
