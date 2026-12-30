# System Architecture — Blender AI MCP

## 1. Runtime Architecture

```mermaid
flowchart TB
    Host["Host AI Agent (Claude / Antigravity / Cursor / CLI)"]
    Host -->|"MCP stdio / JSON-RPC"| MCP["MCP Interface Layer (FastMCP)<br/>mcp_server.py + modular tool registrars"]
    MCP --> Ops["Structured Operations Registry<br/>blender_mcp/operations/"]
    MCP --> Wf["Workflow & Planning Layer<br/>workflow_state.py, workflow_store.py, capability_registry.py"]
    MCP --> Client["BlenderClient + FileTransferClient<br/>blender_client.py, file_transfer.py"]

    Client -->|"HTTP JSON + Bearer Token<br/>POST /operate, GET /scene, /validate, /files/*"| Bridge["Hardened Bridge (ThreadingHTTPServer)<br/>blender_bridge.py<br/>Auth · Body Limit · Bounded Queue"]

    Bridge -->|"TASK_QUEUE (bounded)"| Timer["bpy.app.timers (Main Thread Only)<br/>Thread Identity Verified"]
    Timer --> Exec["Native Blender Operations Executor<br/>blender_ops_executor.py"]
    Exec --> Geo["Native Geometry & QA<br/>bpy · bmesh · BVHTree · Geometry Nodes"]
    Exec --> Rec["Snapshots & Recovery<br/>Scoped Checkpoints + History"]
    Exec --> Ren["Rendering & I/O<br/>EEVEE · Cycles · STL/OBJ/GLB/FBX"]
```

---

## 2. Structured Operation Lifecycle

```mermaid
sequenceDiagram
    participant Agent as Host AI Agent
    participant MCP as MCP Tool
    participant Reg as OperationRegistry
    participant HTTP as Bridge Worker Thread
    participant Main as Blender Main Thread

    Agent->>MCP: Tool call (typed parameters)
    MCP->>Reg: validate(op_name, params)
    Reg-->>MCP: Validated OperationRequest (op_id)
    MCP->>HTTP: POST /operate (JSON + Auth Token)
    HTTP->>HTTP: Check Auth, Content-Type, Body Size, Queue Capacity
    HTTP->>Main: Enqueue callable + threading.Event
    Main->>Main: Verify current_thread == MAIN_THREAD_ID
    Main->>Main: Execute native bpy/bmesh handler
    Main-->>HTTP: Structured JSON OperationResult + Event.set()
    HTTP-->>MCP: HTTP 200 JSON (op_id, success, data, warnings, duration_ms)
    MCP-->>Agent: Verified structured result
```

---

## 3. Portable File-Transfer Architecture

```mermaid
flowchart LR
    MCPHost["MCP Server Host"] -->|"1. Validate ext, size, SHA-256"| Stage["FileTransferClient"]
    Stage -->|"Same machine: direct validated path<br/>Remote/isolated: POST /files/upload (base64 + sha256)"| BridgeFS["Bridge Managed Temp Root<br/>(tempfile / BLENDER_BRIDGE_TRANSFER_DIR)"]
    BridgeFS -->|"2. Verify SHA-256 & assign file_id"| Op["asset.import / asset.export / render.execute"]
    Op -->|"3. Return file_id + metadata + sha256"| Stage
    Stage -->|"4. Optional GET /files/download/{file_id} & DELETE cleanup"| MCPHost
```
