# Blender AI MCP — Engineering Docs

This folder records architectural decisions, staged implementation work, and
verification requirements for the optional Sculta geometry-engine integration.

## Start here

- [Sculta Integration Decision](SCULTA_INTEGRATION_DECISION.md) — what Sculta is,
  what remains Blender's responsibility, system boundaries, and licensing.
- [Cross-Project Integration](CROSS_PROJECT_INTEGRATION.md) — patterns reviewed from
  RevitAI Studio and DIALux AI Studio, plus the actual external-provider boundary.
- [Roadmap](ROADMAP.md) — phased execution plan and exit gates.
- [Integration Test Plan](INTEGRATION_TEST_PLAN.md) — repeatable proof-of-concept
  and quality criteria.
- [Implementation Log](IMPLEMENTATION_LOG.md) — implemented work versus work
  that still requires runtime verification.

The objective is not to replace Blender. It is to make the agent choose the
right engine while keeping architectural reasoning, planning, and evaluation
inside this project.
