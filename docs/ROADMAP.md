# Blender Architectural Agent Roadmap

**Branch:** feat/blender-ai-agent-platform  
**Status:** Blender-native agent capabilities implemented in stages; runtime verification remains separate.

## Guiding rule

Keep the agent's understanding, task planning, scene operations, validation, and presentation workflow centered on Blender. Use the optional Sculta CLI only where its procedural geometry capabilities add value. Patterns such as canonical capability metadata, compact checkpoints, typed requirements, and evidence provenance are implemented locally; they do not create connections to other desktop applications.

## Phase 0 — Architecture and safety baseline

- [x] Keep one maintained Blender bridge implementation.
- [x] Keep the live bridge on loopback by default.
- [x] Disable arbitrary Python execution by default.
- [x] Route Blender API work through Blender's main-thread execution path.
- [x] Record clear boundaries between scene checks and architectural/structural validation.

## Phase 1 — Blender agent capabilities

- [x] Add scene intelligence and read-only scene validation.
- [x] Add architectural block-out creation tools.
- [x] Add procedural Array and Geometry Nodes workflows.
- [x] Add visual readiness checks and rendering setup.
- [x] Add a local capability registry and deterministic task-domain planner.
- [x] Keep optional Sculta discovery and GLB handoff as a separate geometry option.
- [x] Add a normalized architectural brief schema and requirement completeness checks.
- [x] Tag generated architectural geometry with space, level, and semantic-role metadata.
- [x] Add evidence-based architectural QA for tagged space presence, tagged floor areas, circulation widths, and adjacency proxies.
- [x] Add a staged brief-to-Blender plan and persisted workflow checkpoints.
- [ ] Verify local Blender/Sculta runtime behavior (not part of the requested CI-only scope).

## Phase 2 — Geometry and scene QA

- [ ] Create deterministic fixtures: one box, two named solids, a facade-fin
      array, a stair/terrace massing study, and a small space-frame segment.
- [ ] Compare expected dimensions and bounding boxes before and after GLB import.
- [ ] Record vertex/face counts, connected components, non-manifold edges,
      degenerate faces, and volume deltas where measurable.
- [ ] Detect and report lost material assignments or part names.
- [ ] Add explicit unit and coordinate-system metadata to geometry reports.
- [ ] Add repair operations only as explicit, separately testable Blender tools.

## Phase 3 — Architectural intelligence

- [x] Define a normalized architectural task schema: project, site, program,
      spaces, occupants, adjacency, circulation, constraints, levels, and units.
- [x] Add requirement completeness checks before geometry generation.
- [x] Add semantic object IDs and metadata to generated scene elements.
- [x] Add explicit circulation origin/destination and clear-width tags to modeled route objects.
- [ ] Separate architectural rule checks from geometry-kernel checks.
- [x] Add a staged alternative-generation and selection step to the architectural plan.
- [x] Compare two or more supplied alternatives using explicit numeric criteria, weights, target tolerances, and evidence completeness.
- [x] Ground normative requirement targets in traceable references; never treat a mesh-validity report as proof of code compliance.
- [ ] Add geometry-derived metrics for more design criteria after semantic evidence coverage expands.

## Phase 4 — Agent workflow quality

- [x] Add compact task checkpoints and bounded recent tool-result evidence.
- [x] Keep task decisions, constraints, blockers, and next action serializable.
- [x] Distinguish normative requirements, project targets, and advisory values.
- [x] Add building-level metadata and typed requirement targets to the brief.
- [x] Record analysis engine, provenance, result kind, warnings, and limitations.
- [x] Define an agent-facing structured brief and staged planning contract for natural-language requests.
- [x] Persist workflow checkpoints as bounded atomic JSON records.
- [ ] Add multi-step recovery and Blender-specific undo/rollback behavior.
- [x] Return assumptions, warnings, evidence, and incomplete checks in the plan and QA contracts.
- [ ] Add Blender-specific rollback for multi-step edit sequences.

## Phase 5 — Evaluation and productization

- [ ] Benchmark optional Sculta geometry against Blender-native modeling on equal inputs.
- [ ] Verify meter/mm scaling, axis conversion, normals, part names, and materials.
- [ ] Add CI coverage for supported Python versions and operating systems.
- [ ] Maintain a runtime compatibility matrix for tested Blender versions.
- [ ] Add automated pixel-semantic render inspection when the MCP host can supply image content to the model.
- [ ] Complete security, license/distribution, recovery, and logging reviews.

## Definition of done

A natural-language architectural request is not complete merely because a mesh exists. The agent should:
1. extract and validate the brief and measurable requirements;
2. inspect the existing scene before editing it;
3. break the task into clear operations and preserve task context;
4. create geometry with traceable parameters;
5. validate geometric and architectural criteria separately;
6. compare alternatives against the stated brief;
7. explain assumptions, failures, and evidence;
8. report exactly what changed in the Blender scene.

## Current non-goals

- Connecting to or launching other desktop applications.
- Building a multi-application orchestrator.
- Rewriting Sculta's geometry kernel.
- Bundling GPL binaries or copying upstream Sculta code.
- Claiming autonomous BIM authoring or architectural code compliance.
- Enabling arbitrary remote Python execution.
- Adding a separate approval workflow on top of the user's task instruction.
- Claiming that center-distance or metadata-based checks certify architectural quality.
