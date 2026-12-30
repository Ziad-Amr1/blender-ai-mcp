# Architectural Decision Records (ADRs)

## ADR-001: Native Structured Operations (`POST /operate`) over Raw Python Execution
- **Status:** Accepted
- **Context:** Previously, high-level modeling tools (`create_primitive`, `transform_object`, `apply_modifier`, `render_viewport`, `import_model`, `export_model`, `architectural_create`) generated Python source strings and sent them to `POST /execute`. Under the secure default `BLENDER_ALLOW_PYTHON_EXEC=false`, all standard modeling operations failed with HTTP 403.
- **Decision:** Introduce a typed `OperationRegistry` and `POST /operate` bridge endpoint backed by native Blender main-thread handlers (`blender_ops_executor.py`). Keep `POST /execute` strictly as an optional, opt-in advanced escape hatch.
- **Consequences:** Standard modeling, QA, recovery, rendering, and asset I/O work safely by default without arbitrary code execution.

## ADR-002: Native Geometry Engine Instead of External CLI Dependency
- **Status:** Accepted
- **Context:** Draft PR #1 introduced an optional external `sculta` CLI adapter (`sculta_client.py`). The core platform must not depend on external geometry engines or GPL-licensed binaries.
- **Decision:** Implement native declarative/parametric geometry, Booleans, procedural arrays, semantic face classification, and mesh validation directly in Python using `bpy`, `bmesh`, `mathutils.bvhtree`, and Geometry Nodes. Keep `sculta_client.py` strictly optional/unrequired so existing tests remain compatible while native tools are the primary path.

## ADR-003: `ThreadingHTTPServer` + Bounded Queue + Body Limits on Bridge
- **Status:** Accepted
- **Context:** Single-threaded `HTTPServer` blocks concurrent requests while waiting on a main-thread task; unbounded `queue.Queue()` and unbounded `Content-Length` reads create DoS and memory-exhaustion risks.
- **Decision:** Upgrade to `ThreadingHTTPServer` with `daemon_threads = True`, enforce `BLENDER_BRIDGE_MAX_BODY_BYTES` (default 10 MiB), `BLENDER_BRIDGE_MAX_QUEUE_SIZE` (default 64), `Content-Type: application/json` validation on POST, and restrictive CORS (`127.0.0.1`/`localhost` only unless explicitly configured).

## ADR-004: Safe JSON Deserialization Only (Zero `eval()`)
- **Status:** Accepted
- **Context:** `blender_client.py:128` used `eval(res["result"])` on fallback inspection responses.
- **Decision:** Eliminate `eval()` completely; use `json.loads()` / `ast.literal_eval()` with strict type checks.

## ADR-005: Scoped Checkpoints Over Blender Undo API Claims
- **Status:** Accepted
- **Context:** Blender's `bpy.ops.ed.undo()` does not guarantee transactional rollback in headless/background mode or across arbitrary data-block mutations.
- **Decision:** Implement an explicit snapshot/checkpoint manager capturing object/transform/mesh/material state (and optional temp `.blend` checkpoints) with clear, honest limitations documented.

## ADR-006: Preserve Existing `LICENSE` File Pending Maintainer Decision
- **Status:** Accepted
- **Context:** `LICENSE` contains a 3-line custom permissive notice while `pyproject.toml` and `glama.json` declare `MIT`.
- **Decision:** Do not silently alter legal license text during technical engineering work. Document the discrepancy clearly in `BASELINE_AUDIT.md`, `SECURITY_REVIEW.md`, and `FINAL_ENGINEERING_REPORT.md` for maintainer resolution.
