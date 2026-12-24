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
