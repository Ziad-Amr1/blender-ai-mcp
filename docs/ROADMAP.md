# Sculta Integration Roadmap

**Branch:** feat/blender-ai-agent-platform  
**Parent PR:** https://github.com/Ziad-Amr1/blender-ai-mcp/pull/1  
**Status:** Sculta adapter implemented; cross-project routing foundation added; the new commit's CI and native runtime verification are separate gates.

## Guiding rule

Build the architectural decision-making layer here. Reuse Sculta for the
headless geometry work it already performs well. Keep Blender for the scene and
presentation tasks that require Blender. Do not duplicate a geometry kernel
unless a measured gap requires it.

## Phase 0 — Architecture and risk lock

**State: documented**

- [x] Record Sculta-versus-Blender decision.
- [x] Define responsibilities and interchange boundary.
- [x] Document GPL/MIT separation and no-vendoring rule.
- [x] Define proof-of-concept cases and acceptance gates.

## Phase 1 — Optional Sculta CLI adapter

**State: implemented; verification pending**

- [x] Discover Sculta through SCULTA_BIN or PATH.
- [x] Probe executable/version without shell invocation.
- [x] Evaluate bounded Sculta-Pipe from stdin.
- [x] Disable filesystem imports for the evaluation call.
- [x] Request strict geometry invariants and optional critique.
- [x] Export all named parts into a temporary GLB.
- [x] Append generated geometry to the live Blender scene.
- [x] Run the existing read-only Blender validation after import.
- [x] Add adapter unit tests and MCP registration assertions.
- [x] Add read-only backend capability discovery and deterministic route planning.
- [x] Reuse compact workflow checkpoints, canonical action hashing, and tagged lighting provenance contracts.
- [ ] Confirm the 25-tool inventory and new routing tests in CI.
- [ ] Confirm the generated GLB imports in an actual local Blender runtime.
- [ ] Verify meter/mm scaling, Z-up/Y-up conversion, normals, part names,
      materials, and multiple disconnected parts with measured fixtures.

## Phase 1B — Cross-project architecture reuse

**State: foundation implemented; provider federation pending**

- [x] Reuse Revit's canonical capability metadata pattern.
- [x] Reuse the plan/execute separation as a read-only route planner.
- [x] Reuse DIALux's execute / ask-user / blocked capability routing.
- [x] Add compact resumable workflow state and canonical action payload hashing.
- [x] Add typed requirement levels and evidence provenance contracts.
- [ ] Connect RevitAI Studio and DIALux AI Studio through explicit MCP client federation.
- [ ] Add durable expiring approval snapshots and host-native rollback for Blender writes.

## Phase 2 — Interoperability and geometry QA

- [ ] Create deterministic fixtures: one box, two named solids, a facade-fin
      array, a stair/terrace massing study, and a small space-frame segment.
- [ ] Compare expected dimensions and bounding boxes before and after GLB import.
- [ ] Record vertex/face counts, connected components, non-manifold edges,
      degenerate faces, and volume deltas where measurable.
- [ ] Detect and report lost material assignments or part names.
- [ ] Add explicit unit and coordinate-system metadata to handoff reports.
- [ ] Add output-retention mode only after safe path and overwrite rules are set.

## Phase 3 — Architectural intelligence above the engines

- [ ] Define normalized architectural task schema: project, site, program,
      spaces, occupants, adjacency, circulation, constraints, levels, units.
- [ ] Add requirement completeness checks before geometry generation.
- [ ] Add semantic object IDs and metadata that survive backend handoffs where
      supported.
- [ ] Separate architectural rule checks from geometry-kernel checks.
- [ ] Build solution alternatives and compare them against explicit criteria.
- [ ] Ground standards-based dimensions in traceable sources; never treat a
      mesh-validity report as proof of code compliance.

## Phase 4 — Agent planning and backend selection

- [ ] Add a planner that maps task intent to backend capability, not brand names.
- [ ] Example: parametric solid/CSG → Sculta; existing scene/material/light/render
      work → Blender; algorithmic parametric exploration → Rhino/Grasshopper;
      native rooms/levels/schedules/families → Revit/BIM API.
- [x] Add first-stage runtime preconditions and task-domain route recommendations.
- [ ] Add durable execution permissions, timeout budgets, host-native checkpoint/rollback,
      and approval enforcement for every destructive action.
- [ ] Return evidence, assumptions, warnings, and uncompleted checks with each run.

## Phase 5 — Evaluation harness and architectural proof of concept

- [ ] Facade test: create a repeated fin system and vary spacing, depth, and count.
- [ ] Space-frame test: generate a small truss segment and inspect connectivity,
      member intersections, duplicate nodes, and imported geometry.
- [ ] Architectural handoff test: preserve dimensions, orientation, object names,
      and material assignments as far as the formats allow.
- [ ] Benchmark Sculta against the current Blender procedural route using equal
      inputs and hardware; record time, memory, topology, and editability.
- [ ] Use results to decide which workflows should route to Sculta by default.

## Phase 6 — Productization (only after evidence)

- [ ] Optional dependency/setup guidance and platform-specific executable checks.
- [ ] CI matrix for supported Python versions and operating systems.
- [ ] Runtime compatibility matrix for tested Sculta and Blender versions.
- [ ] Security review, license/distribution review, recovery behavior, and logs.
- [ ] Promote out of experimental status only after all acceptance gates pass.

## Definition of done

A natural-language architectural request is not done because a mesh exists.
The platform must be able to:
1. extract and validate requirements;
2. create an explicit plan and select the right backend;
3. generate geometry with traceable parameters;
4. validate geometric and architectural criteria separately;
5. preserve or report interchange losses;
6. compare alternatives against the stated brief;
7. explain assumptions, failures, and evidence;
8. request human approval before risky scene changes.

## Current non-goals

- Replacing Blender.
- Rewriting Sculta's geometry kernel.
- Bundling GPL binaries or copying upstream code.
- Claiming autonomous BIM authoring or architectural code compliance.
- Enabling arbitrary remote Python execution.
