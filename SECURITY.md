# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| `1.2.x` / `1.1.x` | Yes |
| `< 1.1` | No |

## Security Model

- **Structured operations by default:** Standard modeling, scene inspection, geometry QA, collision checking, snapshots/recovery, rendering, and asset I/O execute natively via `POST /operate` with **`BLENDER_ALLOW_PYTHON_EXEC=false`**.
- **Arbitrary Python execution disabled by default:** `POST /execute` returns HTTP `403` before parsing or queueing unless `BLENDER_ALLOW_PYTHON_EXEC=true` is explicitly set. Enabling it grants the caller the permissions of the Blender process—it is not a sandbox.
- **Loopback-only binding by default (`127.0.0.1`):** Non-loopback exposure requires both `BLENDER_BRIDGE_ALLOW_NON_LOOPBACK=true` and `BLENDER_BRIDGE_AUTH_TOKEN` (>= 16 characters, recommended `secrets.token_urlsafe(32)`), plus an encrypted transport layer (TLS reverse proxy, VPN, or SSH tunnel).
- **Hardened HTTP & Threading:** `ThreadingHTTPServer`, `hmac.compare_digest` token verification, `Content-Type: application/json` enforcement (HTTP `415`), body-size limit (`BLENDER_BRIDGE_MAX_BODY_BYTES`, HTTP `413`), bounded task queue (`BLENDER_BRIDGE_MAX_QUEUE_SIZE`, HTTP `503`), loopback-restricted CORS, and strict main-thread `bpy` dispatch via `bpy.app.timers`.
- **Managed File Transfer:** `/files/*` enforces basename-only filenames, extension allowlists, size limits, and SHA-256 verification inside a sandboxed temporary root.

## Reporting a Vulnerability

Do **not** open a public GitHub issue for security vulnerabilities. Use GitHub Security Advisories on this repository or contact the maintainer privately.
