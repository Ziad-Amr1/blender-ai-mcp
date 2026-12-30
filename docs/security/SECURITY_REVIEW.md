# Security Review — `blender-ai-mcp`

**Date:** 2026-12-30  
**Scope:** Full security review of bridge HTTP handling, authentication, deserialization, execution controls, file transfer, and legacy add-on paths.

## 1. Findings Remediated

| Finding | Severity | Resolution |
| :--- | :---: | :--- |
| Legacy `blender_addon.py` exposed unauthenticated `HTTPServer` + `exec()` | Critical | Replaced with safe setup guidance panel; zero embedded HTTP server or `exec()`. |
| Root `blender_bridge.py` / `blender_client.py` held stale unhardened v1.0.0 code | Critical | Replaced with thin shims delegating to hardened `blender_mcp.*`. |
| `blender_client.py` used `eval(res["result"])` on fallback response | High | Removed `eval()`; replaced with structured `POST /operate` and `ast.literal_eval()` with strict dict check. |
| Modeling tools required `BLENDER_ALLOW_PYTHON_EXEC=true` | High | Implemented 30 native structured operations on `POST /operate` working with `BLENDER_ALLOW_PYTHON_EXEC=false`. |
| Unbounded HTTP body reads, unbounded queue, permissive CORS `*`, single-threaded `HTTPServer` | Medium | Upgraded to `ThreadingHTTPServer`, `MAX_BODY_BYTES` (413), `Content-Type` validation (415), bounded `TASK_QUEUE` (503), and loopback-only default CORS. |
| Unrestricted filesystem paths for remote file handoff | Medium | Added thread-safe `ManagedFileStore` (`/files/*`) with `threading.Lock`, basename validation, symlink rejection, extension allowlist, 7 MiB aligned size limit, and SHA-256 verification. |
| GET endpoints used blocking `TASK_QUEUE.put()` and standalone bridge lacked null guards | High | Switched all GET endpoints to non-blocking `_enqueue_or_503`, guarded standalone `FILE_STORE`/`_STRUCTURED_OPS_AVAILABLE` with HTTP 503, and validated finite `timeout` in `(0, 600]` on `/execute` & `/operate`. |

## 2. Remaining Risks & Explicit Limitations

1. **Opt-in `BLENDER_ALLOW_PYTHON_EXEC=true` is not a sandbox:** When enabled by the user, `POST /execute` runs with full OS permissions of the Blender process.
2. **Plain HTTP over non-loopback networks:** Token authentication alone does not encrypt traffic; remote deployments must use TLS (Nginx/Caddy), VPN, or SSH tunneling.
3. **Local `asset.import` / `asset.export` paths:** On same-machine setups, Blender reads/writes the requested path with the Blender process's OS permissions; remote setups should use `/files/upload` and `/files/download`.
4. **Legal License Notice:** `LICENSE` contains a 3-line custom permissive notice while `pyproject.toml`/`glama.json` declare `MIT`. Preserved intentionally pending maintainer confirmation.
