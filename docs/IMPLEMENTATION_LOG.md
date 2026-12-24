# Implementation Log

## 2026-12-24 — Sculta integration first slice

### Added

- Decision record and layered responsibility map.
- Roadmap, acceptance gates, and interoperability test plan.
- Optional Sculta CLI discovery/version probe.
- Bounded Sculta-Pipe-to-GLB subprocess adapter.
- MCP status tool and additive GLB-to-Blender handoff tool.
- Unit tests for missing CLI, version probe, safe argv/stdin, no-filesystem
  mode, strict failure, input bounds, and timeout behavior.
- MCP inventory assertions updated from 21 to 23 tools.

### Safety boundaries

- No shell invocation.
- No vendored or linked Sculta code.
- 64 KiB script cap and 1–120 second runtime cap.
- no-fs and strict enabled by default.
- Temporary GLB handoff; existing Blender objects are not deleted or replaced.
- Blender import still requires the explicitly enabled trusted-local Python
  execution endpoint.

### Verification state

- Repository writes are on feat/blender-ai-agent-platform only.
- GitHub Actions/CI result: pending at time of this log.
- Actual Sculta CLI invocation: not run in this environment.
- Actual Blender runtime import: not run in this environment.
- Unit tests are added but must be confirmed by CI before this slice is verified.


## 2026-12-24 — Revit/DIALux pattern reuse and backend routing

### Added

- Live `python_exec_enabled` field in Blender bridge status.
- Canonical multi-backend capability registry.
- Read-only MCP tools for backend status and deterministic task-domain routing.
- Serializable compact workflow checkpoints and stable action JSON hashing.
- Typed lighting requirement levels and analysis provenance evidence.
- Cross-project integration decision and routing test plan.

### Reused design patterns

- RevitAI Studio: capability metadata, plan-versus-execute boundary, action hash,
  target host context, and explicit transaction/rollback lessons.
- DIALux AI Studio: capability states, ask-user/manual handoff routing, compact
  task checkpoints, requirement levels, and result provenance.

### Not connected / not claimed

- RevitAI Studio and DIALux AI Studio remain separate MCP providers; this server
  does not invoke their tools yet.
- No DIALux native calculation automation is claimed.
- No durable approval-token store or receiver-side replay protection is implemented.
- The route planner accepts an explicit task domain; it is not an LLM intent classifier.
- No architectural task reasoner is implemented yet.
