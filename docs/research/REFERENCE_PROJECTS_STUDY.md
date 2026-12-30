# Reference Projects Engineering Study

**Study Date:** 2026-12-30  
**Policy:** Study concepts and architectural patterns only. Zero source code, assets, or runtime dependencies are copied or vendored from any reference project.

---

## 1. Sculta (`wrong-nebula/sculta`)

1. **Problem it solves:** Eliminates fragile integer mesh-index scripting, verbose imperative boilerplate, and silent non-manifold mesh corruption when AI agents generate 3D geometry.
2. **Architecture:** Lightweight Rust B-rep/CSG kernel with a token-efficient declarative pipe syntax (`sculta-pipe`), semantic selectors (`top_rim`, `vertical`), built-in strict geometry validation, and dual CLI/MCP interfaces.
3. **Most useful engineering ideas:**
   - **Semantic selectors** instead of brittle numeric face/edge indices.
   - **Declarative, composable geometry pipelines** with validated parameters.
   - **Strict-mode mesh invariant validation** returning structured defect diagnostics directly to the agent for closed-loop self-correction.
4. **Limitations:** Headless-only CAD/B-rep subset; lacks Blender's full DCC ecosystem (Cycles/EEVEE, Geometry Nodes, modifiers, shaders, animation, scene graph).
5. **What we learn:** Agents perform far better when they invoke typed, declarative geometry operations with semantic tags and receive immediate mesh-validity diagnostics.
6. **What we implement natively in `blender-ai-mcp`:**
   - Native declarative & parametric geometry builders (`blender_mcp/geometry_engine.py`) using `bpy` + `bmesh`.
   - Semantic object/face classification (`top`, `bottom`, `vertical`, `sloped`, custom properties).
   - Native Boolean/CSG operations with operand validation and mesh QA feedback.
7. **What is unsuitable:** Requiring the external Sculta Rust CLI binary as a core dependency or replacing Blender's native mesh/modifier pipeline.
8. **Licensing & attribution:** Upstream Sculta is GPL-3.0-or-later. We do not vendor or copy any Sculta code; all native geometry code in `blender-ai-mcp` is original Python written against Blender's API.

---

## 2. Baku (`anomalyco/baku`)

1. **Problem it solves:** Avoids slow cold-start CLI Blender runs and unsafe arbitrary `bpy` execution by giving AI agents a managed, persistent, rollback-capable Blender runtime.
2. **Architecture:** Warm background Blender daemon per session, decoupled GPU render workers, restricted scene language (`Psychoscript` with zero ambient FS/network access), transactional snapshots/exact rollback, and dual CLI/MCP interfaces.
3. **Most useful engineering ideas:**
   - **Zero-arbitrary-Python default:** Structured scene operations that do not expose ambient OS/filesystem/network access.
   - **Snapshots and rollback checkpoints** so failed or hallucinated agent edits can be reverted cleanly.
   - **Session state & diagnostics** separating scene editing state from long-running render jobs.
4. **Limitations:** Introduces a custom scripting language (`Psychoscript`) and daemon infrastructure that diverges from standard Blender Python workflows.
5. **What we learn:** Standard modeling operations must work natively without arbitrary `exec()`, and destructive operations need explicit snapshot/rollback checkpoints.
6. **What we implement natively in `blender-ai-mcp`:**
   - Typed `POST /operate` structured operations engine working with `BLENDER_ALLOW_PYTHON_EXEC=false`.
   - Scoped scene snapshot, diff, and rollback recovery subsystem (`blender_mcp/recovery.py`) using Blender data/temp checkpoints.
   - Structured render job state and output verification.
7. **What is unsuitable:** Building a custom JavaScript-like DSL (`Psychoscript`) or copying GPL-derived daemon code.
8. **Licensing & attribution:** No Baku code is copied or depended upon; architectural concepts only.

---

## 3. Blood (`anomalyco/blood`)

1. **Problem it solves:** Systems programming with compile-time ownership, explicit capability/effect dependencies (`needs`/`provide`), structured concurrency, and content-addressed incremental verification.
2. **Architecture:** Native LLVM/Wasm compiler with explicit effect injection, scope-bound concurrency, and deterministic testing primitives.
3. **Most useful engineering ideas:**
   - **Explicit service/capability injection** (`needs`/`provide` -> clean dependency injection in Python so tests mock the bridge/filesystem cleanly without global state mutation).
   - **Structured concurrency & explicit resource lifecycles** (bounded queues, clean shutdown draining, timeout propagation).
   - **Property-based / invariant testing** for geometry and input contracts.
4. **Limitations:** A separate systems programming language; unsuitable for migrating a Python/Blender MCP server.
5. **What we learn:** Explicit contracts, bounded lifecycles, and invariant-driven tests make Python agent platforms dramatically more reliable.
6. **What we implement natively in `blender-ai-mcp`:**
   - Explicit `OperationRegistry` with typed contracts, input validation, and dependency-injected executors.
   - Bounded bridge task queue with guaranteed event signaling on shutdown/timeout.
   - Property-based / boundary invariant tests for geometry, schemas, and serialization.
7. **What is unsuitable:** Rewriting any part of `blender-ai-mcp` in Blood or requiring the Blood toolchain.
8. **Licensing & attribution:** Engineering principles only; no Blood code or binaries used.

---

## 4. Bloodshot (`anomalyco/bloodshot`)

1. **Problem it solves:** Deterministic, reproducible, code-first procedural rendering and frame-level asset verification.
2. **Architecture:** Code-first 3D/rendering pipeline with deterministic clocks, shardable frame output, and runtime parameter overrides (`--set`).
3. **Most useful engineering ideas:**
   - **Deterministic, reproducible render configurations** (explicit engine, samples, seed, resolution, color management, file format).
   - **Parameter-driven render presets** and post-render output file verification (existence, non-zero size, dimensions/format metadata).
4. **Limitations:** Replaces Blender's native rendering ecosystem rather than integrating with it.
5. **What we learn:** Rendering tools for AI agents should expose deterministic presets, record render configuration metadata, and verify output artifacts on disk.
6. **What we implement natively in `blender-ai-mcp`:**
   - Structured `render.configure`, `render.preview`, `render.execute`, and `render.validate_output` operations driving Blender's native EEVEE / Cycles engines reproducibly.
7. **What is unsuitable:** Replacing Blender's renderer or requiring Bloodshot as an external binary.
8. **Licensing & attribution:** Conceptual inspiration only; zero code copied.
