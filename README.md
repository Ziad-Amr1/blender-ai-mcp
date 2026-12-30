# Blender AI MCP Server & Live Bridge

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![MCP Protocol](https://img.shields.io/badge/MCP-1.0+-green.svg)](https://modelcontextprotocol.io/)

An AI Model Context Protocol (MCP) server and bidirectional live bridge for **Blender 3D**. Connect AI assistants (such as Google Antigravity, Claude Desktop, Cursor, or OpenCode) directly to an active Blender session for real-time 3D scene inspection, geometry creation, Python script execution, and rendering.

---

## Architecture Overview

```
+-------------------------------------------------------------+
| AI Agent / Client (Claude, Antigravity, Cursor)             |
+-------------------------------------------------------------+
                               |
                        MCP Protocol (JSON-RPC stdio)
                               v
+-------------------------------------------------------------+
| Blender FastMCP Server (mcp_server.py)                      |
| Exposes standard MCP tools                                  |
+-------------------------------------------------------------+
                               |
                        HTTP REST API (Port 9876)
                               v
+-------------------------------------------------------------+
| Blender Live Bridge (blender_bridge.py / blender_addon.py)  |
| Main-Thread Execution Queue (bpy.app.timers)                |
+-------------------------------------------------------------+
                               |
                               v
+-------------------------------------------------------------+
| Blender 3D Engine (bpy / bmesh / cycles / eevee)            |
+-------------------------------------------------------------+
```

---

## Features

- **Structured Operations Engine (`POST /operate`, 30 native operations)**: All standard modeling, transforms, modifiers, Booleans, procedural arrays, parametric components, semantic tagging, face classification, filtered scene inspection, `bmesh` geometry QA, `BVHTree` collision checking, scoped snapshots/recovery, deterministic rendering, and asset import/export work **natively with `BLENDER_ALLOW_PYTHON_EXEC=false`**.
- **Hardened Thread-Safe Live Bridge**: `ThreadingHTTPServer` with constant-time token verification (`hmac.compare_digest`), body-size limits (`413`), `Content-Type` enforcement (`415`), bounded task queue (`503`), loopback-only default CORS, and strict main-thread `bpy`/`bmesh` dispatch via `bpy.app.timers`.
- **43 Annotated MCP Tools**: Full FastMCP tool schemas covering general-purpose 3D modeling, geometry QA, collision checks, snapshots/recovery, scene intelligence, optional architectural workflow planning, and opt-in Python scripting.
- **Cross-Platform Portability & Diagnostics**: Zero hardcoded user paths, SHA-256-verified managed file transfer (`/files/*`), and `blender-mcp doctor` (`blender-mcp doctor --json`) for environment and bridge diagnostics.
- **Safe Companion Add-on**: Legacy unauthenticated add-on HTTP server is disabled; `blender_addon.py` provides safe setup guidance only.

### Architecture & Engineering Docs
- [Evolution Blueprint](docs/architecture/EVOLUTION_BLUEPRINT.md) · [System Architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) · [ADRs](docs/architecture/ARCHITECTURAL_DECISIONS.md)
- [Security Review](docs/security/SECURITY_REVIEW.md) · [Platform Compatibility](docs/testing/PLATFORM_COMPATIBILITY.md) · [Final Engineering Report](docs/FINAL_ENGINEERING_REPORT.md)

### Diagnostics CLI
```bash
blender-mcp doctor
blender-mcp doctor --json
```

---

## Installation & Quickstart

### 1. Install Package
```bash
git clone https://github.com/Ziad-Amr1/blender-ai-mcp.git
cd blender-ai-mcp
pip install -e .
```

### 2. Start the Live Bridge inside Blender

#### Option A: Quick Script (No installation needed)
1. Open Blender.
2. Go to the **Scripting** workspace.
3. Open `blender_bridge.py` and click **Run Script** (Alt+P).
4. The bridge starts listening on `http://127.0.0.1:9876`.

#### Companion Add-on (guidance only)
The add-on can be installed to display secure setup instructions in the 3D Viewport sidebar. It intentionally does not start a server. The previous embedded server was unauthenticated and allowed arbitrary Python execution.

---

## MCP Client Configuration

Add the server to your MCP client configuration file:

### Claude Desktop (`claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "blender": {
      "command": "blender-mcp",
      "env": {
        "BLENDER_BRIDGE_URL": "http://127.0.0.1:9876"
      }
    }
  }
}
```

### Antigravity (`agy` / `settings.json`)
```json
{
  "mcp": {
    "servers": {
      "blender": {
        "command": "blender-mcp"
      }
    }
  }
}
```

---

## Security & Configuration

The Blender AI Bridge executes code directly within your Blender environment. It incorporates strict security defaults:

### 1. Python Execution Control (`BLENDER_ALLOW_PYTHON_EXEC`)
- **Default:** `false` (arbitrary Python script execution is disabled by default).
- When disabled, requests to `/execute` return **HTTP 403 Forbidden** before any code is parsed or queued. Read-only inspection and validation (`/status`, `/inspect`, `/validate`) remain functional.
- To enable automation scripting in trusted environments, start Blender with:
  ```bash
  set BLENDER_ALLOW_PYTHON_EXEC=true
  blender --python blender_bridge.py
  ```

### 2. Network Binding & Remote Deployment
- **Default Host:** `127.0.0.1` (loopback only).
- **Transport Security Warning:** The bridge server communicates over plain HTTP. Setting an authentication token does **not** make plain HTTP secure on an untrusted network, as tokens and commands are transmitted in cleartext.
- **Non-Loopback Binding:** To bind to an external interface (e.g. `0.0.0.0`), you must explicitly provide:
  1. `BLENDER_BRIDGE_ALLOW_NON_LOOPBACK=true`
  2. `BLENDER_BRIDGE_AUTH_TOKEN=<secret>` (minimum 16 characters).
- **Token Generation:** Generate cryptographically secure tokens using Python's `secrets` module:
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(32))"
  ```
  *(Note: A 16+ character count alone does not guarantee high entropy; always use a cryptographically secure random generator).*
- **Encrypted Transport Requirement:** Remote or cross-host deployments **must** terminate TLS using a reverse proxy (e.g. Nginx, Caddy) or connect through an encrypted tunnel (SSH port forwarding or WireGuard/VPN):
  ```bash
  # Example: Secure local port forwarding over SSH
  ssh -L 9876:localhost:9876 user@remote-gpu-workstation
  ```

---

## Recommended 3D Modeling & Rendering Workflow

To build and render 3D scenes reliably, execute tools in this sequence:

```
[blender_get_connection_status]       -> Verify bridge connection on port 9876
         |
[blender_inspect_scene]               -> Survey scene hierarchy, poly counts, and cameras
         |
+--------+----------------------------+
|                                     |
v                                     v
[blender_create_primitive]            [blender_import_model]
(Spawn parametric cube/sphere/plane)   (Import .obj/.stl/.fbx/.gltf/.ply)
         |                                    |
         +-----------------+------------------+
                           |
                           v
         [blender_transform_object]   -> Position, rotate, scale (absolute or relative)
                           |
         [blender_apply_modifier]     -> Add procedural bevel, subsurf, boolean, solidify
                           |
         [blender_create_material]    -> Assign Principled BSDF PBR shader (color, roughness)
                           |
         [blender_setup_camera_light] -> Position camera with tracking constraint and lights
                           |
         +-----------------+------------------+
         |                                    |
         v                                    v
[blender_render_viewport]             [blender_export_model]
(Render image via EEVEE/Cycles)       (Export scene/selected to .obj/.stl/.gltf)
```

---

## Exposed MCP Tools

The server exposes 30 tools with full MCP `ToolAnnotations` metadata:

| Tool Name | Type | Annotations | Description |
| :--- | :--- | :--- | :--- |
| `blender_get_connection_status` | Inspection | `readOnly: true`, `destructive: false` | Verify Blender live HTTP bridge status, version, and object counts. |
| `blender_inspect_scene` | Inspection | `readOnly: true`, `destructive: false` | Retrieve full hierarchy of objects, world transforms, modifiers, and poly counts. |
| `blender_execute_python` | Automation | `readOnly: false`, `destructive: true`, `openWorld: true` | Run arbitrary `bpy`/`bmesh` Python code safely on Blender's main thread. |
| `blender_query_objects` | Search | `readOnly: true`, `destructive: false` | Filter scene objects by name substring or type ('MESH', 'LIGHT', 'CAMERA'). |
| `blender_select_objects` | Selection | `readOnly: false`, `destructive: false` | Select objects by name, set active object, and optionally deselect others. |
| `blender_create_primitive` | Modeling | `readOnly: false`, `destructive: false` | Spawn parametric primitive geometry ('cube', 'sphere', 'cylinder', 'plane', 'cone'). |
| `blender_transform_object` | Modeling | `readOnly: false`, `destructive: false` | Move, rotate (degrees), or scale objects in world or relative coordinates. |
| `blender_apply_modifier` | Modeling | `readOnly: false`, `destructive: false` | Add/configure modifiers (Subsurf, Bevel, Boolean, Mirror, Solidify) or bake them. |
| `blender_setup_camera_light` | Staging | `readOnly: false`, `destructive: false` | Position camera aimed at a target point and configure scene lighting. |
| `blender_create_material` | Shading | `readOnly: false`, `destructive: false` | Create PBR Principled BSDF materials with custom surface parameters. |
| `blender_delete_objects` | Cleanup | `readOnly: false`, `destructive: true` | Safely remove scene objects and purge orphan mesh datablocks. |
| `blender_render_viewport` | Rendering | `readOnly: false`, `destructive: true` | Capture still render from camera to disk using EEVEE or Cycles. |
| `blender_import_model` | Exchange | `readOnly: false`, `destructive: false` | Import standard 3D formats (.stl, .obj, .fbx, .gltf, .glb, .ply). |
| `blender_export_model` | Exchange | `readOnly: false`, `destructive: true` | Export scene or selected objects to STL, OBJ, FBX, or GLTF. |

---

## Optional Sculta Geometry Engine

Sculta can be installed separately and exposed through two additional MCP tools:

- **blender_sculta_status** checks whether the external Sculta CLI is available and reports its version.
- **blender_sculta_model_to_scene** evaluates a bounded Sculta-Pipe script in an isolated subprocess, requests strict geometry checks, exports a temporary multi-part GLB, and appends that GLB to the active Blender scene.

Configure the native Sculta executable with the SCULTA_BIN environment variable (or put the sculta executable on PATH). This integration does not install, bundle, or copy Sculta into this repository.

The Blender bridge must be running on the local host. Importing the generated GLB uses the existing Blender execution endpoint, so it also requires BLENDER_ALLOW_PYTHON_EXEC=true on that trusted local host. The tool is additive: it does not delete or replace existing Blender objects. It applies a script-size limit, a bounded timeout, no-filesystem evaluation, and strict validation by default.

Sculta remains an optional external process. The projects retain separate source trees and licenses; review Sculta's GPL-3.0-or-later terms before redistributing its executable or creating a combined distribution. See docs/SCULTA_INTEGRATION_DECISION.md and docs/ROADMAP.md.

---

## Blender-Local Architectural Task Planning

The server exposes a structured architectural workflow:

- **blender_plan_architectural_task** validates a normalized brief including building levels and typed requirements, creates a staged task plan, and persists its first checkpoint.
- **blender_compare_design_alternatives** ranks two or more proposed alternatives using explicit numeric criteria, weights, and measured or clearly labeled estimated values. Missing metrics are not guessed.
- **blender_validate_architecture** compares explicit brief requirements with
  tagged Blender scene objects.
- **blender_get_workflow_checkpoint** retrieves saved task context and progress.
- **blender_update_workflow_checkpoint** records completed steps, decisions,
  blockers, and the next action.
- **blender_capability_status** reports implemented Blender capabilities and
  runtime readiness.
- **blender_plan_task** recommends a local capability for a declared domain.

The task plan is non-executing: the host AI agent interprets the user's request,
fills the normalized brief, invokes the plan tool, and then executes its listed
Blender MCP tools in sequence. No external desktop applications are launched
or connected, and there is no additional user-approval workflow.

The internal capability registry uses stable capability IDs, explicit runtime
status, mutability, prerequisites, tool names, and limitations. The planner can
choose Blender-native tools or the optional Sculta-to-Blender geometry handoff.
It does not connect to or launch other desktop applications.

The architectural workflow now accepts a normalized brief (project, site,
building levels, users, spaces, adjacency, circulation, typed requirements,
constraints, and design intent), checks completeness, and creates a staged
alternatives/comparison/modeling/QA/render plan. The plan is persisted
as a JSON workflow checkpoint under `BLENDER_WORKFLOW_DIR` (default:
`~/.blender-ai-mcp/workflows`). Use `blender_get_workflow_checkpoint` and
`blender_update_workflow_checkpoint` to resume and record progress.

Architectural geometry can be tagged with `space_id`, `level`, semantic
roles, and optional circulation origin/destination/clear-width values. Scene inspection now returns world dimensions, world bounds, and
`ai_*` custom properties. `blender_validate_architecture` checks tagged space
presence and floor areas, verifies explicitly tagged circulation widths, and
reports adjacency center-distance proxies without pretending those proxies
prove functional adjacency or code compliance.

Requirement levels distinguish normative standards, project targets, and
advisory values. Analysis evidence records its engine, provenance, result type,
warnings, and limitations. Visual checks still use scene metadata; no automatic
pixel-semantic image interpretation is claimed.

This adds no separate user-approval workflow: the user's task instruction is
the task direction. The existing `BLENDER_ALLOW_PYTHON_EXEC` host setting
remains a runtime security control, not an agent approval step.


---

## License
Open source under the MIT License.


---

## Architectural AI Agent Layers (feature branch)

The MCP server provides architectural-agent tools across scene intelligence, modeling, procedural design, visual readiness, rendering, planning, workflow tracking, and validation:

| Layer | MCP entry points | Current scope |
|---|---|---|
| Scene Intelligence | `blender_scene_intelligence` | Collections, parent hierarchy, world bounds, dimensions, modifiers, materials and mesh statistics |
| Architectural Modeling | `blender_architectural_create` | Walls, floors, columns, beams, roof slabs, ramps, stairs, facade fins, window/door assemblies, railings, furniture, and semantic space tags |
| Procedural Design | `blender_procedural_array`, `blender_geometry_nodes_array` | Non-destructive Array modifier and Geometry Nodes Mesh Line instancing |
| Visual Intelligence | `blender_visual_intelligence` | Camera, lights, render settings and missing-material readiness checks |
| Rendering Intelligence | `blender_rendering_setup` | Starter architectural camera and three-point area-light rig |
| Validation & QA | `blender_validate_scene`, `blender_validate_architecture` | Geometry checks plus evidence-based checks for tagged spaces, floor areas, circulation widths and adjacency proxies |

These are initial functional tools, not a claim of a complete autonomous architectural designer. The modeling tool creates clean block-out geometry; it does not replace a detailed BIM authoring workflow. Visual Intelligence currently evaluates scene metadata and does not semantically interpret rendered pixels. Validation reports issues but does not silently repair or overwrite geometry.

### Security and bridge entry points

- `blender_mcp/blender_bridge.py` is the maintained bridge implementation.
- The root-level `blender_bridge.py` is now a compatibility entry point to that implementation; the duplicate legacy server has been removed.
- The root-level `blender_client.py` re-exports the maintained package client.
- The old embedded HTTP server in the companion add-on was unauthenticated and allowed arbitrary Python execution. It has been disabled. The add-on now provides setup guidance only.
- Arbitrary Python execution remains disabled by default. Because the current client routes modeling and rendering mutations through the execution endpoint, those tools require explicit opt-in with `BLENDER_ALLOW_PYTHON_EXEC=true` on a trusted local Blender host. Do not expose this endpoint to untrusted networks. For remote use, deploy an authenticated encrypted tunnel/proxy as described in the security section above.

### Verification status

The MCP registration test has been updated for the expanded tool set. Unit and live Blender integration tests must still be run in a Python environment with the declared dependencies and a supported Blender installation. A successful GitHub write is not evidence that Blender runtime execution passed.
