# ADR-001 — Sculta as an Optional Geometry Engine

**Status:** Accepted for a guarded proof of concept  
**Date:** 2026-12-24  
**Applies to:** feat/blender-ai-agent-platform  
**Decision owner:** Project maintainer

## 1. Decision

Sculta is **not a replacement for Blender** and will not become the product's
architectural brain. It will be integrated as an optional, separately installed,
headless geometry engine behind a small adapter. Blender remains the interactive
scene, materials, lighting, rendering, asset-editing, and presentation environment.

This repository owns the agent orchestration and architectural intelligence:
requirements, spatial/functional relationships, design constraints, semantic
meaning, engine selection, and evaluation. Geometry engines are replaceable
execution backends.

## 2. Why this boundary

Sculta's upstream repository documents a Rust-based headless modeling CLI and
MCP server. Its CLI supports Sculta-Pipe evaluation from stdin, strict geometry
invariant checks, craftsmanship/contact critique, and multi-part GLB export.
The documented internal coordinate system is right-handed Z-up and the default
unit is meters; glTF/GLB export converts to the format's Y-up convention.

Blender remains the broader content-creation environment for interactive scene
editing, existing blend files, organic sculpting, rigging, skinning, animation,
texture painting, compositor work, and Blender-native rendering. A GLB handoff
is an interchange boundary, not a promise of lossless round-tripping of every
Blender-specific feature.

Upstream references:
- https://github.com/wrong-nebula/sculta
- https://github.com/wrong-nebula/sculta/blob/main/docs/reference/cli.md
- https://github.com/wrong-nebula/sculta/blob/main/docs/reference/language-and-formats.md
- https://github.com/wrong-nebula/sculta/blob/main/Cargo.toml
- https://www.blender.org/features/

## 3. Responsibility map

| Layer | Owner | Responsibility |
|---|---|---|
| Architectural Intelligence | This project | Program, users, requirements, adjacency, circulation, zoning, design rules, constraints, architectural knowledge |
| Agent Orchestrator | This project | Planning, task decomposition, backend selection, bounded execution, error recovery, evidence collection |
| Geometry Backend | Sculta (optional) | Headless procedural solids/meshes, CSG, parametric scripts, strict mesh invariants, geometry critique |
| Scene & Presentation Backend | Blender | Existing scenes, Blender object workflow, materials, UV/texture work, rigging/animation, lighting, rendering and compositing |
| Future Computational Backend | Rhino/Grasshopper | Algorithmic form-finding and node-based parametric workflows where they add measurable value |
| Future BIM Backend | Revit or another BIM API | Native BIM elements, levels, rooms/spaces, schedules, parameters, relationships, model QA |
| Evaluation | This project | Architectural correctness, geometry validity, interoperability, visual quality, human approval gates |

## 4. First integration contract

The initial integration uses an **external-process + GLB handoff**. It does not
embed Sculta source code or link its Rust libraries into this Python package.

1. Discover the executable from SCULTA_BIN, then PATH.
2. Run a version probe without a shell.
3. Accept bounded Sculta-Pipe text, not arbitrary Python.
4. Evaluate through stdin with filesystem imports disabled.
5. Enable strict geometry checks by default and request optional critique.
6. Export all named parts to a temporary GLB.
7. Import the GLB additively into the connected local Blender scene.
8. Run the existing Blender read-only validation and return both reports.
9. Remove the temporary exchange file after the import call.

The integration has a 64 KiB script limit and a 1–120 second execution window.
It does not silently repair invalid geometry, replace scene objects, or enable
arbitrary Python execution. Import into Blender still uses the existing bridge
execution endpoint; therefore the local bridge must explicitly permit Python
execution for this import operation. Keep the bridge bound to loopback.

## 5. License and distribution boundary

This repository declares MIT. Sculta's upstream workspace declares
GPL-3.0-or-later. The implementation here does not copy Sculta source code,
link its Rust crates, or bundle its binary. It launches a separately installed
executable and exchanges a standard GLB file.

That separation is a deliberate engineering boundary, **not legal advice or a
guarantee about every distribution scenario**. Before redistributing Sculta or
shipping a combined installer, container, or application, review the upstream
GPL terms and obtain appropriate legal advice. Do not vendor Sculta source or
binary in this repository as part of this decision.

## 6. Known limitations and risks

- GLB may not preserve source metadata, parametric editability, constraints,
  node history, or every application-specific material behavior.
- Axis conversion and unit interpretation must be verified with measured fixtures.
- Mesh validity does not establish architectural, structural, code, or BIM validity.
- Sculta may be absent or may have a different version; integration is optional.
- A timeout limits wall-clock execution but is not a complete CPU/memory sandbox.
- Blender import still depends on the existing Python-execution opt-in.
- No real Blender runtime smoke test or Sculta installation test is claimed here.

## 7. Acceptance gates

The adapter remains experimental until:
- Sculta discovery and failure paths pass unit tests;
- representative one-part and multi-part GLBs import with expected dimensions,
  orientation, and part separation;
- strict rejection prevents failed geometry from being imported;
- Blender validation runs after handoff;
- CI passes, followed by a real local Sculta + Blender smoke test;
- license and distribution boundaries are documented and reviewed.
