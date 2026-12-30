# Changelog

All notable changes to `blender-ai-mcp` are documented here.

## [Unreleased / PR #1 — `feat/blender-ai-agent-platform`]

### Security
- Disabled the legacy unauthenticated HTTP server and `exec()` path in `blender_addon.py`.
- Replaced stale root `blender_bridge.py` and `blender_client.py` duplicates with thin shims delegating to `blender_mcp.*`.
- Removed unsafe `eval()` in `blender_client.py`; replaced with structured JSON responses and safe `ast.literal_eval()` fallback.
- Upgraded bridge to `ThreadingHTTPServer` with `BLENDER_BRIDGE_MAX_BODY_BYTES` (HTTP 413), `Content-Type: application/json` enforcement (HTTP 415), bounded `TASK_QUEUE` (HTTP 503), and loopback-restricted default CORS.
- Added `SECURITY.md` and `.github/dependabot.yml`.

### Added
- **Structured Operations Engine (`blender_mcp/operations/`, `blender_mcp/blender_ops_executor.py`, `POST /operate`, `GET /operations`):** 30 native Blender operations working with **`BLENDER_ALLOW_PYTHON_EXEC=false`**.
- **Native Geometry & Parametric Modeling:** Primitives, transforms, duplicate/rename/parent/visibility, custom mesh creation, native Boolean CSG (`UNION`/`DIFFERENCE`/`INTERSECT`), linear/radial/grid arrays, parametric architectural/3D components, semantic tagging, and world-normal face classification (`top`/`bottom`/`vertical`/`sloped`).
- **Scene Intelligence & Geometry QA:** Filtered `scene.inspect`, read-only `bmesh` mesh integrity checks (`geometry.validate`), and broad-phase AABB + narrow-phase `BVHTree` collision/clearance checks (`scene.check_collisions`).
- **Snapshots & Recovery:** Scoped scene checkpoints (`snapshot.create`, `snapshot.list`, `snapshot.diff`, `snapshot.restore`) with optional temporary `.blend` backup rollback.
- **Deterministic Rendering & Output Validation:** `render.configure`, `render.execute`, `render.validate_output` with SHA-256 verification.
- **Portability & Diagnostics:** Cross-platform Blender discovery (`portability.py`), SHA-256-verified managed file transfer (`file_transfer.py`, `/files/*`), and `blender-mcp doctor` CLI (`cli.py`).
- **13 New Platform MCP Tools (`platform_tools.py`):** Expanding the server to 43 annotated MCP tools.

## [1.1.1] - 2026-11-28
- Enhanced all MCP tool descriptions and parameter schemas for Glama TDQS compliance and added `glama.json`.

## [1.1.0] - 2026-11-27
- Added `BLENDER_ALLOW_PYTHON_EXEC=false` default, main-thread identity proof, constant-time auth token validation, and live headless Blender integration tests.

## [1.0.0] - 2026-11-20
- Initial general-purpose Blender AI MCP release.
