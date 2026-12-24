# Implementation Log

## 2026-12-24 — Optional Sculta geometry slice

### Added

- Decision record and layered responsibility map.
- Roadmap, acceptance gates, and interoperability test plan.
- Optional Sculta CLI discovery/version probe.
- Bounded Sculta-Pipe-to-GLB subprocess adapter.
- MCP status tool and additive GLB-to-Blender handoff tool.
- Unit tests for missing CLI, version probe, safe argv/stdin, no-filesystem
  mode, strict failure, input bounds, and timeout behavior.

### Safety boundaries

- No shell invocation.
- No vendored or linked Sculta code.
- 64 KiB script cap and 1–120 second runtime cap.
- no-fs and strict enabled by default.
- Temporary GLB handoff; existing Blender objects are not deleted or replaced.
- Blender import still requires the trusted-local Python execution setting.

### Verification state

- Repository work remains on feat/blender-ai-agent-platform.
- Actual Sculta CLI invocation and Blender runtime import require local smoke tests.
- CI verifies Python-side behavior; it does not prove a local Blender/Sculta runtime pass.

## 2026-12-24 — Blender-native agent architecture

### Added and retained

- Canonical capability metadata for Blender-local tools and the optional Sculta geometry route.
- Deterministic task planning that recommends a local capability without executing it.
- Compact workflow checkpoints with bounded recent tool summaries, provenance, warnings, and artifact references.
- Typed requirement levels: normative, project-target, and advisory.
- General analysis evidence describing engine, provenance, result type, warnings, and limitations.
- Existing architectural tools for scene intelligence, block-out modeling, procedural arrays, visual readiness, rendering setup, and read-only validation.

### Explicit scope

- No connection to, launch of, or federation with other desktop applications.
- No separate approval system or approval tokens.
- The existing Blender host security setting for arbitrary Python execution remains independent of task intent.
- The local task planner is deterministic and accepts an explicit task domain; natural-language intent classification is future work.
- No full architectural reasoning/alternatives engine is claimed yet.
