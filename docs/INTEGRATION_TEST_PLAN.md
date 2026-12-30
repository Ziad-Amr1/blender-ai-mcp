# Blender Architectural Agent Verification Plan

## Test environments

- Python package: this branch, installed with test dependencies.
- Blender: separately installed local runtime; record exact version.
- Optional Sculta CLI: separately installed native CLI; record exact version output.
- Bridge: loopback only, isolated test port/document, no production file open.
- Python execution: enable only on the trusted local test host when mutation tests require it.

## Gate A — Optional Sculta adapter tests (CI-safe)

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
4. Compare expected and imported bounding-box dimensions with measured fixtures.
5. Verify vertical axis/orientation, part separation, face normals, object names,
   and material assignment.
6. Run blender_validate_scene after import and capture warnings.
7. Confirm original scene objects remain present.
8. Confirm temporary GLB files are removed after the tool returns.

## Gate D — Architectural proof of concept

### 1. Facade fins

- Generate a host wall plus a repeated fin array with named parts.
- Change fin count, spacing, depth, and overall width.
- Verify the generated envelope and each fin remains within the facade boundary.

### 2. Space-frame segment

- Generate a bounded space-frame module with named members and nodes.
- Check connected components, duplicate/coincident nodes, member clashes,
  unsupported intersections, and overall envelope.
- Do not claim structural adequacy from geometric connectivity alone.

### 3. Existing-scene edit

- Inspect a disposable scene.
- Apply a requested edit to named objects.
- Compare before/after object counts, names, transforms, and bounding boxes.
- Confirm unrelated scene objects remain unchanged.

## Gate E — Agent contracts and local task planning

| Case | Runtime evidence | Expected result |
|---|---|---|
| Blender bridge connected | Read-only status is available | Scene inspection and visual QA capabilities report ready |
| Blender bridge disconnected | No live Blender status | Mutating and read-only capabilities report bridge_disconnected |
| Python execution disabled | Connected bridge reports false | Read-only QA remains ready; mutation routes report configure |
| Optional Sculta unavailable | Sculta CLI missing | Geometry planning falls back to Blender-native geometry |
| Optional Sculta available | CLI and Blender handoff prerequisites pass | Geometry planning recommends Sculta → Blender |
| Structured architectural planning | Valid normalized brief | Staged plan created and checkpoint persisted |
| Incomplete architectural brief | Missing site/program/design inputs | Plan records missing information and does not proceed to modeling |
| Tagged space QA | Objects tagged with ai_space_id and ai_role | Required space presence and floor-area checks are reported |
| Circulation QA | Route objects tagged with origin, destination, and clear width | Tagged width compared with the brief; absent metadata reported not_evaluable |
| Adjacency QA | Space objects have world bounds | Center-distance proxy is reported without asserting functional adjacency |
| Workflow context | Multiple progress updates are recorded | Checkpoint is atomically persisted and history remains bounded |
| Requirement contract | Normative, project-target, advisory inputs | Levels remain distinct; normative values require a reference |
| Evidence contract | Native and external estimates | Provenance and limitations remain explicit |
| Building levels | Spaces reference known level IDs/names | Unknown level references are rejected |
| Normative requirements | Normative target has source reference | Missing reference is rejected |
| Alternative comparison | Two or more alternatives with complete numeric metrics | Weighted rank and per-criterion breakdown returned |
| Incomplete alternatives | Required metrics absent | Missing metrics reported; no unsupported score is invented |

Every planner result must set execution_performed=false. Tool execution happens
only when the agent invokes the suggested Blender MCP tool as a separate step.

## Result template

- Date / machine / OS:
- Blender version:
- Sculta version (if used):
- Python version:
- Input task + relevant constraints:
- Tool sequence:
- Before/after object count:
- Expected vs actual dimensions:
- Unit / axis result:
- Geometry validation:
- Material / naming preservation:
- Warnings and limitations:
- Pass / fail + evidence links:
