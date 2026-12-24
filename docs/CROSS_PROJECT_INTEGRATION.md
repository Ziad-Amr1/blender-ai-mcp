# Cross-Project Integration — RevitAI Studio and DIALux AI Studio

**Status:** Pattern reuse implemented; direct provider federation not implemented.  
**Date:** 2026-12-24  
**Target branch:** feat/blender-ai-agent-platform

## Repositories reviewed

- [RevitAI Studio](https://github.com/Ziad-Amr1/revitai-studio) — FastAPI agent/backend, canonical BIM capability registry, action schemas, approval lifecycle, Revit C# ExternalEvent queue, and transaction handling.
- [DIALux AI Studio](https://github.com/Ziad-Amr1/dialux-ai-studio) — capability routing, compact workflow checkpoints, structured lighting requirements, external IES/facade calculations, IFC/GLDF handoff, and allow-listed UI Automation.
- [Blender AI MCP](https://github.com/Ziad-Amr1/blender-ai-mcp) — the receiving multi-engine MCP tool server.

Only patterns and interface ideas were used. No Revit or DIALux application code, private assemblies, binaries, or project files were copied into this repository.

## 1. What is reused from RevitAI Studio

### 1.1 Canonical capability registry

RevitAI Studio separates a capability's canonical identity, execution engine,
risk level, approval requirement, prerequisites, status, and input/output schema.
The Blender project now has a lighter registry with the same separation.

The registry marks only local features as ready when their runtime prerequisites
are actually met. It reports RevitAI Studio as an external provider that is not
connected to this Blender MCP process.

### 1.2 Plan before execution

RevitAI Studio separates a proposed action plan from approved execution. Its
approval design binds a snapshot to the canonical action payload hash, plan
version, document identity, and authenticated client/session context.

This project now includes:
- deterministic backend route planning that is read-only;
- a canonical SHA-256 helper for action payloads;
- explicit mutability and approval hints in capability metadata.

**Not implemented yet:** a durable approval database, expiring approval token,
receiver-side replay protection, or an execution endpoint that verifies the
token before every Blender mutation. The hash helper alone does not authorize
execution and must never be presented as an approval token.

### 1.3 Host-native execution context

Revit uses ExternalEvent to schedule Revit API work on Revit's allowed UI/API
context and groups multi-step model mutations in transactions with rollback.

The transferable principle is to keep host API work inside the host's allowed
execution context. The exact Revit C# queue and TransactionGroup are **not**
copied into Blender. Blender keeps its own main-thread timer queue and bridge.
A future Blender multi-action plan needs a Blender-specific undo/rollback and
identity strategy.

## 2. What is reused from DIALux AI Studio

### 2.1 Honest capability routing

The DIALux project distinguishes execute, ask-user, configure, and blocked
routes. It avoids repeatedly retrying unsupported work and prefers a concise
human handoff when local desktop access is required.

The Blender registry exposes equivalent states for:
- local Blender capabilities;
- optional Sculta availability and Blender handoff prerequisites;
- RevitAI Studio provider connectivity;
- DIALux AI Studio provider connectivity;
- native DIALux calculation handoff;
- capabilities not yet implemented in this server.

### 2.2 Checkpoints and compact evidence

The DIALux workflow session stores a compact task checkpoint and only recent
tool summaries, provenance, warnings, and artifact references. This project now
has a serializable `WorkflowSession` and canonical action-hash helper. The
session is currently in-memory/serializable; persistent workflow storage is
future work.

### 2.3 Requirement levels and provenance

Lighting requirements now have a typed contract with:
- metric and value;
- explicit unit;
- level: `normative`, `project-target`, or `advisory`;
- source/reference for normative targets.

Analysis evidence carries the producing engine, provenance, native-result flag,
warnings, and limitations. This prevents an external IES estimate or layout
proposal from being mislabeled as a native DIALux calculation.

## 3. DIALux-specific integration boundary

The reviewed DIALux project itself records an important limitation: no
supported public automation API was established in its feasibility audit.
Its integration decision favors supported IFC/GLDF file exchange and an
allow-listed, version-gated UI Automation backend. Internal reflection,
decompilation-based calls, or generic "invoke any method" RPC are explicitly
out of scope.

The reviewed lighting engine also distinguishes:
- external direct-light IES calculations;
- external luminaire placement proposals;
- native DIALux reports returned after a user exports them.

Those result types are not interchangeable. In particular, the external
horizontal-plane calculator omits interreflection, obstructions and daylight;
it is not a standards-compliance certificate. Facade calculations have their
own explicit limitations.

This Blender MCP process **does not currently invoke DIALux AI Studio**. It
reports DIALux as a separate provider/handoff. The native DIALux calculate
operation remains a manual/version-specific path until the DIALux project
verifies it on the actual installed build.

## 4. Current backend map

| Task | Preferred backend | Status from this process |
|---|---|---|
| Procedural solids / CSG / strict mesh checks | Sculta → Blender GLB handoff | Ready only when CLI, Blender bridge, and local Python opt-in are all present |
| Existing scene, materials, camera, lighting, rendering | Blender | Requires live bridge; mutations require local Python opt-in |
| Native rooms, levels, families, schedules, BIM data | RevitAI Studio | External provider not connected here |
| Lighting requirements, IES proposals, IFC/GLDF handoff | DIALux AI Studio | Separate project/provider not connected here |
| Native DIALux calculation and report export | DIALux evo | Manual/version-specific handoff; not verified by this process |
| Architectural reasoning and alternatives | Future architectural agent | Not implemented in this MCP server |
| Node-based computational design | Rhino/Grasshopper | External provider not connected here |

## 5. Tools and contracts added

- `blender_backend_status` — live local readiness plus explicit external-provider statuses.
- `blender_plan_backend_route` — deterministic routing for a declared task domain.
- `WorkflowSession` — compact checkpoint and recent tool evidence state.
- `canonical_action_hash` — stable hash over action JSON; not an approval token.
- `RequirementTarget` and `AnalysisEvidence` — lighting target and provenance contracts.

The route planner is not an LLM intent classifier. The caller must provide the
declared task domain. It recommends a route only and does not execute the chosen
tool.

## 6. Next engineering gates

1. Add explicit MCP-client federation to RevitAI Studio and DIALux AI Studio,
   with provider health checks, allow-listed tools, and separate credentials.
2. Introduce durable, expiring approval snapshots bound to plan version,
   action hash, target project/document identity, and authenticated session.
3. Add host-native transactional execution boundaries for multi-action Blender
   changes, including rollback and duplicate-request protection.
4. Define a normalized architectural task schema (site, program, spaces,
   occupants, adjacency, circulation, levels, constraints, units).
5. Add DIALux provider tests against real IES files and version-specific UIA
   handoffs; keep native DIALux claims tied to exported native reports.
6. Evaluate the same geometry through Sculta and Blender before making a
   default routing decision.
