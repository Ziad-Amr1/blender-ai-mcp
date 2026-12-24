# Sculta Interoperability Test Plan

## Test environments

- Python package: this branch, installed with test dependencies.
- Sculta: separately installed native CLI; record exact version output.
- Blender: separately installed local runtime; record exact version.
- Bridge: loopback only, isolated test port/document, no production file open.
- Permission: enable Blender Python execution only on the trusted local test host.

## Gate A — Adapter tests (CI-safe)

| Case | Setup | Expected result |
|---|---|---|
| CLI missing | Remove SCULTA_BIN and PATH entry | Status returns unavailable; no exception |
| Version probe | Fake executable response | Version text returned |
| Valid script | Mock successful JSON + GLB | CLI gets stdin, no-fs, strict, scene export; GLB reported |
| Invalid unit/path | Supply unsupported unit or non-GLB path | Input rejected before process launch |
| Oversized script | Script exceeds 64 KiB | Input rejected before process launch |
| Strict failure | CLI exit code 3 | No Blender import occurs |
| Timeout | Process exceeds configured timeout | Clear timeout error; no Blender import |
| Shell safety | Inspect subprocess call | shell=False and argv list; no shell string |

## Gate B — Real Sculta CLI, no Blender mutation

1. Run a one-box script and export GLB.
2. Run a two-part script and export with scene mode.
3. Run an intentionally invalid/open geometry case and confirm strict rejection.
4. Record CLI version, exit code, observation JSON, stderr, GLB file size, and
   output file hash. Keep artifacts outside the repository.

## Gate C — Blender handoff

1. Open a new factory-startup test file in a local Blender instance.
2. Connect the local bridge on loopback using a dedicated port.
3. Import one-part and multi-part GLB outputs.
4. Compare expected and imported bounding-box dimensions (initial target:
   1e-5 m for simple primitives; adjust only with measured evidence).
5. Verify vertical axis/orientation, part separation, face normals, object names,
   and material assignment.
6. Run blender_validate_scene after import and capture warnings.
7. Confirm original scene objects remain present.
8. Confirm temporary GLB files are removed after the tool returns.

## Gate D — Architectural proof-of-concept

### 1. Facade fins

- Generate a host wall plus a repeated fin array with named parts.
- Change fin count, spacing, depth, and overall width.
- Verify the generated envelope and each fin remains within the facade boundary.
- Compare Sculta generation and Blender Array/Geometry Nodes on equal inputs.

### 2. Space-frame segment

- Generate a small, bounded space-frame module with named members and nodes.
- Check connected components, duplicate or coincident nodes, member clashes,
  unsupported intersections, and overall envelope.
- Do not claim structural adequacy from geometric connectivity alone.

### 3. Design-to-Blender handoff

- Export all parts into GLB and import additively.
- Compare axes, scale, bounding boxes, names, materials, and object count.
- Record known losses; do not infer parametric editability from a mesh import.

## Result template

- Date / machine / OS:
- Sculta version:
- Blender version:
- Python version:
- Input script + SHA-256:
- Sculta exit code / strict result:
- GLB size + SHA-256:
- Imported object count:
- Expected vs actual dimensions:
- Unit / axis result:
- Geometry validation:
- Material / naming preservation:
- Temporary-file cleanup:
- Pass / fail + evidence links:


## Gate E — Cross-engine capability routing

| Case | Runtime evidence | Expected route |
|---|---|---|
| Sculta CLI + connected Blender + Python execution enabled | Both providers report ready | Geometry recommends Sculta → Blender |
| Sculta absent + Blender mutation ready | Sculta unavailable, Blender ready | Geometry falls back to Blender procedural tools |
| Blender connected but Python execution disabled | Read-only bridge status | Mutating geometry asks for explicit local setup; read-only QA remains available |
| Revit provider not federated | No Revit MCP client in this server | BIM task is handed off; never reported as executed |
| DIALux provider not federated | No DIALux MCP client in this server | Lighting task is handed off; native calculation remains a manual/version-specific step |
| Native DIALux API not verified | Audit evidence only | Capability stays manual handoff, not ready |
| Architectural planning layer absent | No task reasoner registered | Route is blocked with the missing capability identified |

All route-planning tests must verify `execution_performed=false`: route selection is
not execution. Provider federation tests are separate and must use disposable
projects and explicit approval.
