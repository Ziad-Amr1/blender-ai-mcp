# Component Responsibilities

| Layer | Module(s) | Responsibility |
| :--- | :--- | :--- |
| **MCP Interface** | `mcp_server.py`, `agent_tools.py`, `architectural_agent_tools.py`, `capability_tools.py`, `geometry_tools.py`, `qa_tools.py`, `recovery_tools.py`, `sculta_tools.py` | FastMCP tool registration, `Annotated[..., Field(...)]` schemas, `ToolAnnotations`, result formatting |
| **Operations Engine** | `operations/contracts.py`, `operations/registry.py`, `blender_ops_executor.py` | Typed operation specs, argument validation, structured `OperationResult` envelopes, native main-thread Blender handlers |
| **Bridge & Runtime** | `blender_bridge.py`, `blender_client.py`, `blender_addon.py` | `ThreadingHTTPServer`, constant-time auth, body/queue bounds, main-thread `bpy.app.timers` dispatch, safe disabled legacy add-on panel |
| **Native Geometry** | `blender_ops_executor.py` (`geometry.*`, `object.*`, `material.*`) | Primitives, transforms, modifiers, parametric components, Boolean/CSG, procedural arrays, semantic tags & face classification |
| **Scene Intelligence** | `blender_ops_executor.py` (`scene.inspect`, `scene.query`), `blender_bridge.py` | Filtered scene queries (name, type, collection, role, spatial bounds), hierarchy, transforms, AABBs, materials, modifiers |
| **Geometry QA & Collision** | `blender_ops_executor.py` (`geometry.validate`, `scene.check_collisions`), `architectural_qa.py` | `bmesh` mesh integrity checks, broad-phase AABB & narrow-phase `BVHTree` collision/clearance analysis, structured QA reports |
| **Snapshots & Recovery** | `blender_ops_executor.py` (`snapshot.*`), `recovery.py` | Scoped scene checkpoints, operation history, state diff, rollback restoration |
| **Workflow & Planning** | `workflow_state.py`, `workflow_store.py`, `architectural_schema.py`, `architectural_planner.py`, `alternative_evaluator.py`, `capability_registry.py`, `domain_contracts.py` | Lifecycle states (`planned`..`cancelled`), resumable JSON checkpoints, task decomposition, multi-criteria alternative scoring |
| **Rendering & Assets** | `blender_ops_executor.py` (`render.*`, `camera.*`, `lighting.*`, `asset.*`) | Deterministic render configuration, preview/final rendering, output verification, STL/OBJ/GLB/FBX import/export |
| **Portability & CLI** | `portability.py`, `file_transfer.py`, `cli.py` | Cross-platform Blender discovery, SHA-256-verified managed file transfer, `blender-mcp doctor` diagnostics |
