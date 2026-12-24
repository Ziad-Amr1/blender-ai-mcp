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


## 2026-12-24 — Structured architectural agent and workflow

### Added

- Normalized brief schema for projects, sites, users, spaces, adjacency,
  circulation, constraints, and design intent.
- Deterministic staged architectural task plan with completeness checks.
- Persistent workflow checkpoints and progress/history tools.
- Scene inspection now exposes world dimensions, bounds, collections, and
  filtered `ai_*` semantic properties.
- Architectural geometry supports beams, roof slabs, ramp wedges,
  window/door assemblies, railings, and `space_id` / level / role metadata.
- Read-only architectural QA for tagged spaces, floor areas, circulation
  widths, and adjacency center-distance proxies.
- Unit tests for schema validation, planner steps, QA evidence, and workflow
  persistence.

### Boundaries

- The host AI agent interprets natural language and fills the structured brief;
  the MCP planner does not pretend to be an LLM.
- QA reports only checks supported by object metadata and marks missing
  evidence as not evaluable.
- Adjacency center-distance is a proxy, not proof of functional adjacency.
- Visual QA remains metadata-based; pixel-semantic rendering review is not
  claimed as automated.
- Real Blender/Sculta runtime tests were not added or run in this scope.


## 2026-12-24 — Building levels and alternative comparison

### Added

- Building-level records with elevations and floor-to-floor heights.
- Typed requirement targets in the architectural brief; normative requirements
  require a source reference.
- Numeric alternative comparison with maximize/minimize/target criteria,
  weights, target tolerances, per-criterion breakdowns, and incomplete-data
  reporting.
- Architectural plan now includes alternative development, comparison, and
  design-direction selection stages.
- Architectural modeling can tag circulation origin, destination, and clear
  width so QA can evaluate explicit route requirements.
- Floor-footprint QA prefers world bounds over unrotated local dimensions.

### Boundaries

- The host AI model proposes alternatives and supplies metrics; the comparator
  does not create or visually judge those alternatives.
- Relative maximize/minimize scores depend on the alternatives being compared.
- Pixel-semantic render evaluation and multi-step Blender rollback remain
  future work.
