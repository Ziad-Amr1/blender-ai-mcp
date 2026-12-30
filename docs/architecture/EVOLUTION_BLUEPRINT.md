# Evolution Blueprint — Blender AI MCP Platform

## 1. Vision

Evolve `blender-ai-mcp` from an HTTP-to-`exec()` prototype into a **secure, modular, cross-platform, agent-first Blender automation and modeling platform** where:

1. **All standard modeling, inspection, QA, recovery, rendering, and asset operations work natively with `BLENDER_ALLOW_PYTHON_EXEC=false`.**
2. **General-purpose 3D workflows are first-class** (primitives, transforms, modifiers, Booleans, procedural arrays, parametric components, materials, lighting, cameras, rendering, import/export), while domain-specific architectural intelligence remains a clean optional layer.
3. **Every mutation is typed, validated, main-thread-safe, verifiable, and recoverable.**
4. **Portability and file locality are explicit**, with cross-platform Blender discovery, SHA-256-verified file transfer, and `blender-mcp doctor` diagnostics.

---

## 2. Dependency-Aware Implementation Roadmap

| Phase | Subsystem | Key Deliverables |
| :---: | :--- | :--- |
| **00** | Baseline & Research | `BASELINE_AUDIT.md`, `REFERENCE_PROJECTS_STUDY.md` |
| **01** | Architecture Blueprint | `EVOLUTION_BLUEPRINT.md`, `SYSTEM_ARCHITECTURE.md`, `COMPONENT_RESPONSIBILITIES.md`, `ARCHITECTURAL_DECISIONS.md` |
| **02** | Security & Bridge Hardening | `ThreadingHTTPServer`, body-size/content-type validation, bounded `TASK_QUEUE`, CORS tightening, remove `eval()` in `blender_client.py` |
| **03** | Structured Operations Engine | `blender_mcp/operations/` (contracts, registry, result envelope), `POST /operate`, native main-thread executor working with `BLENDER_ALLOW_PYTHON_EXEC=false` |
| **04** | Native Geometry Engine | Declarative & parametric builders, Boolean/CSG with edge-case checks, semantic tags & face classification, linear/radial/grid arrays |
| **05** | Scene Intelligence | Filtered scene queries (name, type, collection, role, spatial bounds), hierarchy, transforms, world AABBs, materials, modifiers |
| **06** | Geometry QA & Collision | `bmesh` mesh integrity checks (non-manifold, open boundaries, zero-area/degenerate faces, normals, components) + broad-phase AABB & narrow-phase `BVHTree` collision/clearance checks |
| **07** | Snapshots & Recovery | Scoped scene checkpoints, operation history, diff, and restore/rollback |
| **08** | Agent Workflow Orchestration | Explicit lifecycle states (`planned`, `ready`, `running`, `completed`, `failed`, `blocked`, `cancelled`), evidence-verified steps, resumable checkpoints |
| **09** | Rendering & Asset Pipeline | Deterministic render presets, lighting/material presets, render job metadata, output file verification |
| **10** | Portability & Diagnostics | Cross-platform Blender discovery, file-transfer contract (`/files/*` with SHA-256 & sandboxing), `blender-mcp doctor` CLI |
| **11** | Test Engineering & Benchmarks | Unit, integration, property/boundary tests, real headless Blender 5.3 runtime suite, measured latency benchmarks |
| **12–13** | Packaging, Docs & PR Readiness | Synced `glama.json`, `README.md`, `CHANGELOG.md`, `SECURITY.md`, CI with `ruff`, clean build, PR #1 review-ready |
