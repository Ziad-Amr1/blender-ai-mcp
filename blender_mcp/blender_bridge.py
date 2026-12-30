"""
Blender Live Agent Bridge Server
================================
Run this script inside Blender's Text Editor (or install the companion add-on)
to allow external AI agents and MCP servers to inspect and edit your active Blender scene.

Features:
- Strict thread-safe command execution: ZERO bpy/bmesh access on HTTP threads.
  All bpy, bmesh, context, and data operations dispatch to Blender's main thread.
- Proof of main-thread execution: captures Blender's initialization thread identity
  and verifies every queued operation executes on the main thread (is_main_thread = True).
- Security controls:
  * BLENDER_ALLOW_PYTHON_EXEC: defaults to FALSE. Explicit opt-in required to enable execution.
  * Blocks execution requests before parsing, queueing, or evaluation with HTTP 403.
  * Constant-time token comparison (hmac.compare_digest) to prevent timing attacks.
  * Refuses unsafe non-loopback network exposure without explicit BLENDER_BRIDGE_ALLOW_NON_LOOPBACK
    opt-in and an authentication token of at least 16 characters.
  * Remote access warning: setting an auth token over plain HTTP does not protect against network
    sniffing, tampering, or token replay; remote connections require an encrypted transport
    such as a TLS reverse proxy (Nginx, Caddy), SSH tunnel, or VPN.
- Captures stdout, stderr, exception tracebacks, and return values.
- Clean queue draining and event signaling on shutdown to prevent worker thread hangs.
- JSON REST API for status, scene inspection, arbitrary Python execution, and viewport rendering.
"""

import sys
import io
import os
import json
import queue
import threading
import traceback
import math
import hmac
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from typing import Optional

if "__file__" in globals():
    _THIS_DIR = os.path.dirname(os.path.abspath(__file__))
    _REPO_ROOT = os.path.dirname(_THIS_DIR)
    if _REPO_ROOT not in sys.path:
        sys.path.insert(0, _REPO_ROOT)

try:
    from blender_mcp.blender_ops_executor import execute_structured_operation
    from blender_mcp.file_transfer import FileTransferError, ManagedFileStore
    from blender_mcp.operations.registry import get_default_registry
    _STRUCTURED_OPS_AVAILABLE = True
except ImportError:
    execute_structured_operation = None
    FileTransferError = ValueError
    ManagedFileStore = None
    get_default_registry = None
    _STRUCTURED_OPS_AVAILABLE = False

try:
    import bpy
    import bmesh
except ImportError:
    bpy = None
    bmesh = None

# Capture initialization thread identity (the Blender main thread when running inside Blender)
MAIN_THREAD_ID = threading.get_ident()
MAIN_THREAD_NAME = threading.current_thread().name

DEFAULT_PORT = 9876
DEFAULT_HOST = "127.0.0.1"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

PORT = int(os.environ.get("BLENDER_BRIDGE_PORT", DEFAULT_PORT))
HOST = os.environ.get("BLENDER_BRIDGE_HOST", DEFAULT_HOST)
# Security default: arbitrary Python execution is DISABLED by default (requires explicit opt-in)
ALLOW_PYTHON_EXEC = os.environ.get("BLENDER_ALLOW_PYTHON_EXEC", "false").strip().lower() in ("true", "1", "yes")
ALLOW_NON_LOOPBACK = os.environ.get("BLENDER_BRIDGE_ALLOW_NON_LOOPBACK", "false").strip().lower() in ("true", "1", "yes")
AUTH_TOKEN = os.environ.get("BLENDER_BRIDGE_AUTH_TOKEN", "").strip() or None
MAX_BODY_BYTES = int(os.environ.get("BLENDER_BRIDGE_MAX_BODY_BYTES", str(10 * 1024 * 1024)))
MAX_QUEUE_SIZE = int(os.environ.get("BLENDER_BRIDGE_MAX_QUEUE_SIZE", "64"))
CORS_ORIGIN = os.environ.get("BLENDER_BRIDGE_CORS_ORIGIN", "").strip()


def check_host_binding_security(host: str, token: Optional[str], allow_non_loopback: bool) -> None:
    """
    Verify that binding to an external/non-loopback network interface requires explicit
    administrative opt-in and a secure authentication token.
    Plain HTTP over untrusted networks is insecure; production exposure must use a TLS reverse
    proxy (Nginx/Caddy) or SSH/VPN tunnel.
    """
    is_loopback = host in LOOPBACK_HOSTS
    if not is_loopback:
        if not allow_non_loopback:
            raise RuntimeError(
                f"Refusing to bind Blender Bridge to non-loopback interface '{host}'. "
                "Plain HTTP on non-loopback interfaces exposes arbitrary scene control and is prohibited "
                "without explicit opt-in. Set BLENDER_BRIDGE_ALLOW_NON_LOOPBACK=true and "
                "BLENDER_BRIDGE_AUTH_TOKEN=<secret>, and deploy behind a TLS reverse proxy (e.g. Nginx, Caddy) "
                "or secure SSH/VPN tunnel."
            )
        if not token or len(token) < 16:
            raise RuntimeError(
                f"Refusing to bind Blender Bridge to non-loopback interface '{host}' "
                "with an insecure or missing token. BLENDER_BRIDGE_AUTH_TOKEN must be at least "
                "16 characters when non-loopback binding is enabled."
            )


check_host_binding_security(HOST, AUTH_TOKEN, ALLOW_NON_LOOPBACK)

# Manage singleton server instance to avoid address-in-use errors upon reload
if "BRIDGE_SERVER" in globals() and globals()["BRIDGE_SERVER"]:
    try:
        globals()["BRIDGE_SERVER"].shutdown()
        globals()["BRIDGE_SERVER"].server_close()
        print("[Blender Bridge] Closed existing server instance.")
    except Exception as e:
        print(f"[Blender Bridge] Warning closing previous instance: {e}")

TASK_QUEUE = queue.Queue(maxsize=MAX_QUEUE_SIZE)
SERVER_RUNNING = True
FILE_STORE = ManagedFileStore() if ManagedFileStore is not None else None


def process_queue():
    """
    Runs strictly on Blender's main thread via bpy.app.timers or main loop.
    Executes queued tasks and verifies main-thread identity proof against initialization thread.
    """
    current_thread = threading.current_thread()
    current_id = current_thread.ident
    current_name = current_thread.name
    is_main = (current_id == MAIN_THREAD_ID)

    while not TASK_QUEUE.empty():
        try:
            task = TASK_QUEUE.get_nowait()
        except queue.Empty:
            break

        func = task.get("func")
        code = task.get("code")
        result_container = task.get("result_container", {})
        done_event = task.get("event")

        result_container["main_thread_id"] = MAIN_THREAD_ID
        result_container["main_thread_name"] = MAIN_THREAD_NAME
        result_container["executed_on_thread"] = current_name
        result_container["executed_on_thread_id"] = current_id
        result_container["is_main_thread"] = is_main

        if not is_main:
            result_container["success"] = False
            result_container["error"] = (
                f"CRITICAL CONCURRENCY VIOLATION: Task executed on thread '{current_name}' (ID {current_id}) "
                f"instead of captured Blender main thread '{MAIN_THREAD_NAME}' (ID {MAIN_THREAD_ID})."
            )
            if done_event:
                done_event.set()
            continue

        if callable(func):
            try:
                res = func()
                result_container["result"] = res
                result_container["success"] = True
            except Exception:
                result_container["error"] = traceback.format_exc()
                result_container["success"] = False
            finally:
                if done_event:
                    done_event.set()
            continue

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        old_stdout = sys.stdout
        old_stderr = sys.stderr

        exec_globals = {
            "bpy": bpy,
            "bmesh": bmesh,
            "context": getattr(bpy, "context", None),
            "data": getattr(bpy, "data", None),
            "ops": getattr(bpy, "ops", None),
            "result": None,
        }

        success = False
        error_msg = None
        result_val = None

        try:
            sys.stdout = stdout_buf
            sys.stderr = stderr_buf
            exec(code, exec_globals)
            result_val = exec_globals.get("result")
            success = True
        except Exception:
            error_msg = traceback.format_exc()
            success = False
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        result_container["success"] = success
        result_container["stdout"] = stdout_buf.getvalue()
        result_container["stderr"] = stderr_buf.getvalue()
        result_container["error"] = error_msg
        result_container["result"] = str(result_val) if result_val is not None else None
        if done_event:
            done_event.set()

    return 0.05 if SERVER_RUNNING else None


class BridgeHandler(BaseHTTPRequestHandler):
    """
    HTTP handler running on worker threads.
    CRITICAL: ZERO bpy/bmesh operations are executed here.
    All scene operations are dispatched to TASK_QUEUE for MainThread execution.
    """

    def _send_cors_headers(self):
        origin = (self.headers.get("Origin") or "").strip()
        if CORS_ORIGIN:
            self.send_header("Access-Control-Allow-Origin", CORS_ORIGIN)
        elif origin.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
            self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Bridge-Token")

    def _send_json(self, status_code: int, payload: dict):
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode("utf-8"))

    def _read_json_body(self):
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype and ctype != "application/json":
            self._send_json(415, {"error": f"Unsupported Content-Type '{ctype}'. Expected 'application/json'."})
            return None
        try:
            content_length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length header."})
            return None
        if content_length < 0:
            self._send_json(400, {"error": "Negative Content-Length header."})
            return None
        if content_length > MAX_BODY_BYTES:
            self._send_json(413, {"error": f"Request body exceeds maximum allowed size ({MAX_BODY_BYTES} bytes)."})
            return None
        raw = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else "{}"
        try:
            data = json.loads(raw)
        except Exception as e:
            self._send_json(400, {"error": f"Invalid JSON payload: {e}"})
            return None
        if not isinstance(data, dict):
            self._send_json(400, {"error": "JSON body must be an object."})
            return None
        return data

    def _enqueue_or_503(self, task: dict) -> bool:
        try:
            TASK_QUEUE.put_nowait(task)
            return True
        except queue.Full:
            self._send_json(503, {"error": f"Blender bridge task queue is full (max {MAX_QUEUE_SIZE})."})
            return False

    def _is_authorized(self) -> bool:
        if not AUTH_TOKEN:
            return True
        auth_hdr = self.headers.get("Authorization", "")
        if auth_hdr.startswith("Bearer "):
            token = auth_hdr[7:].strip()
            if hmac.compare_digest(token, AUTH_TOKEN):
                return True
        x_token = self.headers.get("X-Bridge-Token", "").strip()
        if x_token and hmac.compare_digest(x_token, AUTH_TOKEN):
            return True
        return False

    def _send_unauthorized(self):
        self.send_response(401)
        self.send_header("Content-Type", "application/json")
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(json.dumps({"error": "Unauthorized: Invalid or missing bridge token"}).encode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(200)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        if not self._is_authorized():
            self._send_unauthorized()
            return

        if self.path in ("/", "/ping", "/status", "/health"):
            event = threading.Event()
            result_container = {}

            def get_status_data():
                view_layer = getattr(bpy.context, "view_layer", None)
                active_obj = None
                if view_layer and hasattr(view_layer, "objects") and getattr(view_layer.objects, "active", None):
                    active_obj = view_layer.objects.active.name
                elif getattr(bpy.context, "active_object", None):
                    active_obj = bpy.context.active_object.name

                selected_objs = []
                if hasattr(bpy.context, "selected_objects"):
                    selected_objs = [o.name for o in bpy.context.selected_objects]
                mode = getattr(bpy.context, "mode", "OBJECT")

                return {
                    "status": "connected",
                    "python_exec_enabled": ALLOW_PYTHON_EXEC,
                    "structured_operations_enabled": _STRUCTURED_OPS_AVAILABLE,
                    "structured_operations_count": len(get_default_registry().list_operations()) if _STRUCTURED_OPS_AVAILABLE else 0,
                    "blender_version": bpy.app.version_string,
                    "filepath": bpy.data.filepath or "Untitled.blend",
                    "mode": mode,
                    "active_object": active_obj,
                    "selected_objects": selected_objs,
                    "total_objects": len(bpy.data.objects),
                    "total_materials": len(bpy.data.materials),
                    "total_meshes": len(bpy.data.meshes),
                }

            if not self._enqueue_or_503({
                "func": get_status_data,
                "result_container": result_container,
                "event": event,
            }):
                return
            finished = event.wait(timeout=10.0)
            if not finished or not result_container.get("success"):
                self.send_response(504 if not finished else 500)
                self.send_header("Content-Type", "application/json")
                self._send_cors_headers()
                self.end_headers()
                err = result_container.get("error") or "Status request timed out on Blender main thread"
                self.wfile.write(json.dumps({"error": err, "status": "disconnected"}).encode("utf-8"))
                return

            payload = result_container.get("result", {})
            payload["executed_on_thread"] = result_container.get("executed_on_thread")
            payload["executed_on_thread_id"] = result_container.get("executed_on_thread_id")
            payload["main_thread_id"] = result_container.get("main_thread_id")
            payload["is_main_thread"] = result_container.get("is_main_thread")

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode("utf-8"))

        elif self.path in ("/inspect", "/scene"):
            event = threading.Event()
            result_container = {}

            def get_inspect_data():
                objs = []
                from mathutils import Vector
                for o in bpy.data.objects:
                    world_corners = [o.matrix_world @ Vector(corner) for corner in o.bound_box] if o.bound_box else []
                    world_bounds = None
                    if world_corners:
                        world_bounds = {
                            "min": [round(min(point[i] for point in world_corners), 4) for i in range(3)],
                            "max": [round(max(point[i] for point in world_corners), 4) for i in range(3)],
                        }
                    custom_properties = {}
                    for key in o.keys():
                        if not str(key).startswith("ai_"):
                            continue
                        value = o.get(key)
                        if isinstance(value, (str, int, float, bool)):
                            custom_properties[str(key)] = value
                        elif isinstance(value, (list, tuple)):
                            custom_properties[str(key)] = list(value)
                    objs.append({
                        "name": o.name,
                        "type": o.type,
                        "location": [round(v, 4) for v in o.location],
                        "dimensions": [round(v, 4) for v in o.dimensions],
                        "world_bounds": world_bounds,
                        "scale": [round(v, 4) for v in o.scale],
                        "rotation_euler": [round(v, 4) for v in o.rotation_euler],
                        "visible": o.visible_get(),
                        "parent": o.parent.name if o.parent else None,
                        "collections": [collection.name for collection in o.users_collection],
                        "custom_properties": custom_properties,
                        "modifiers": [m.name + ' (' + m.type + ')' for m in o.modifiers],
                        "vertex_count": len(o.data.vertices) if o.type == 'MESH' and o.data else 0,
                        "polygon_count": len(o.data.polygons) if o.type == 'MESH' and o.data else 0,
                        "materials": [m.name for m in o.data.materials if m] if o.type == 'MESH' and o.data else []
                    })
                active_name = None
                if getattr(bpy.context, "active_object", None):
                    active_name = bpy.context.active_object.name
                elif getattr(bpy.context, "view_layer", None) and getattr(bpy.context.view_layer.objects, "active", None):
                    active_name = bpy.context.view_layer.objects.active.name

                selected_names = [o.name for o in getattr(bpy.context, "selected_objects", [])]

                return {
                    "active_object": active_name,
                    "selected_objects": selected_names,
                    "objects": objs,
                    "total_objects": len(objs),
                    "blender_version": bpy.app.version_string,
                    "filepath": bpy.data.filepath or "Untitled.blend",
                    "mode": getattr(bpy.context, "mode", "UNKNOWN")
                }

            if not self._enqueue_or_503({
                "func": get_inspect_data,
                "result_container": result_container,
                "event": event,
            }):
                return
            finished = event.wait(timeout=15.0)
            if not finished or not result_container.get("success"):
                self.send_response(504 if not finished else 500)
                self.send_header("Content-Type", "application/json")
                self._send_cors_headers()
                self.end_headers()
                err = result_container.get("error") or "Scene inspection timed out on Blender main thread"
                self.wfile.write(json.dumps({"error": err}).encode("utf-8"))
                return

            payload = result_container.get("result", {})
            payload["executed_on_thread"] = result_container.get("executed_on_thread")
            payload["executed_on_thread_id"] = result_container.get("executed_on_thread_id")
            payload["main_thread_id"] = result_container.get("main_thread_id")
            payload["is_main_thread"] = result_container.get("is_main_thread")

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode("utf-8"))

        elif self.path == "/validate":
            event = threading.Event()
            result_container = {}

            def validate_scene_data():
                issues = []
                mesh_report = []
                for obj in bpy.context.scene.objects:
                    if obj.type != "MESH" or obj.data is None:
                        continue
                    bm = bmesh.new()
                    try:
                        bm.from_mesh(obj.data)
                        non_manifold = sum(1 for edge in bm.edges if not edge.is_manifold)
                        zero_area = sum(1 for face in bm.faces if face.calc_area() <= 1e-10)
                    finally:
                        bm.free()
                    missing_material = not obj.data.materials or all(mat is None for mat in obj.data.materials)
                    unapplied_scale = any(abs(value - 1.0) > 1e-4 for value in obj.scale)
                    mesh_report.append({
                        "object": obj.name,
                        "vertices": len(obj.data.vertices),
                        "faces": len(obj.data.polygons),
                        "non_manifold_edges": non_manifold,
                        "zero_area_faces": zero_area,
                        "missing_material": missing_material,
                        "unapplied_scale": unapplied_scale,
                    })
                    if non_manifold:
                        issues.append({"object": obj.name, "severity": "warning", "issue": f"{non_manifold} non-manifold edges"})
                    if zero_area:
                        issues.append({"object": obj.name, "severity": "error", "issue": f"{zero_area} zero-area faces"})
                    if missing_material:
                        issues.append({"object": obj.name, "severity": "info", "issue": "No material assigned"})
                    if unapplied_scale:
                        issues.append({"object": obj.name, "severity": "info", "issue": "Object scale is not applied"})
                if bpy.context.scene.camera is None:
                    issues.append({"severity": "warning", "issue": "No active camera"})
                if not any(obj.type == "LIGHT" and obj.visible_get() for obj in bpy.context.scene.objects):
                    issues.append({"severity": "warning", "issue": "No visible lights"})
                return {
                    "success": True,
                    "mesh_count": len(mesh_report),
                    "issue_count": len(issues),
                    "issues": issues,
                    "meshes": mesh_report,
                    "read_only": True,
                }

            if not self._enqueue_or_503({"func": validate_scene_data, "result_container": result_container, "event": event}):
                return
            finished = event.wait(timeout=20.0)
            if not finished or not result_container.get("success"):
                self.send_response(504 if not finished else 500)
                self.send_header("Content-Type", "application/json")
                self._send_cors_headers()
                self.end_headers()
                error = result_container.get("error") or "Scene validation timed out"
                self.wfile.write(json.dumps({"error": error}).encode("utf-8"))
                return
            payload = result_container.get("result", {})
            payload["executed_on_thread"] = result_container.get("executed_on_thread")
            payload["is_main_thread"] = result_container.get("is_main_thread")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode("utf-8"))

        elif self.path == "/operations":
            if not _STRUCTURED_OPS_AVAILABLE or get_default_registry is None:
                self._send_json(503, {"error": "Structured operations subsystem unavailable in standalone mode."})
                return
            self._send_json(200, {
                "operations": get_default_registry().list_operations(),
                "structured_operations_enabled": True,
                "python_exec_enabled": ALLOW_PYTHON_EXEC,
            })
            return

        elif self.path == "/files/list":
            if FILE_STORE is None:
                self._send_json(503, {"error": "File transfer subsystem unavailable in standalone mode."})
                return
            self._send_json(200, {"files": FILE_STORE.list_files()})
            return

        elif self.path.startswith("/files/download/"):
            if FILE_STORE is None:
                self._send_json(503, {"error": "File transfer subsystem unavailable in standalone mode."})
                return
            file_id = self.path[len("/files/download/"):].strip()
            try:
                self._send_json(200, FILE_STORE.read_base64(file_id))
            except FileTransferError as exc:
                code = 404 if exc.error_code == "NOT_FOUND" else 400
                self._send_json(code, {"error": str(exc), "error_code": exc.error_code})
            return

        else:
            self.send_response(404)
            self._send_cors_headers()
            self.end_headers()

    def do_DELETE(self):
        if not self._is_authorized():
            self._send_unauthorized()
            return
        if self.path.startswith("/files/delete/"):
            if FILE_STORE is None:
                self._send_json(503, {"error": "File transfer subsystem unavailable in standalone mode."})
                return
            file_id = self.path[len("/files/delete/"):].strip()
            deleted = FILE_STORE.delete_file(file_id)
            if not deleted:
                self._send_json(404, {"error": f"Managed file '{file_id}' not found."})
                return
            self._send_json(200, {"deleted": True, "file_id": file_id})
            return
        self._send_json(404, {"error": "Endpoint not found."})

    def do_POST(self):
        if not self._is_authorized():
            self._send_unauthorized()
            return

        if self.path == "/operate":
            if not _STRUCTURED_OPS_AVAILABLE or execute_structured_operation is None:
                self._send_json(503, {"error": "Structured operations subsystem unavailable in standalone mode."})
                return
            data = self._read_json_body()
            if data is None:
                return
            operation = data.get("operation")
            params = data.get("params") or {}
            op_id = data.get("op_id")
            if not isinstance(operation, str) or not operation.strip():
                self._send_json(400, {"error": "'operation' must be a non-empty string.", "error_code": "INVALID_OPERATION"})
                return
            try:
                timeout = float(data.get("timeout", 60.0))
                if not math.isfinite(timeout) or timeout <= 0 or timeout > 600:
                    raise ValueError("timeout out of range")
            except (TypeError, ValueError):
                self._send_json(400, {"error": "'timeout' must be a finite number in (0, 600]."})
                return

            event = threading.Event()
            result_container = {}

            def run_op():
                return execute_structured_operation(bpy, bmesh, operation.strip(), params, op_id=op_id)

            if not self._enqueue_or_503({"func": run_op, "result_container": result_container, "event": event}):
                return

            if not event.wait(timeout=timeout):
                self._send_json(504, {"error": f"Operation '{operation}' timed out after {timeout}s"})
                return

            if result_container.get("success") and isinstance(result_container.get("result"), dict):
                op_payload = dict(result_container["result"])
                op_payload["is_main_thread"] = result_container.get("is_main_thread")
                op_payload["executed_on_thread"] = result_container.get("executed_on_thread")
                op_payload["executed_on_thread_id"] = result_container.get("executed_on_thread_id")
                op_payload["main_thread_id"] = result_container.get("main_thread_id")
                self._send_json(200, op_payload)
            else:
                self._send_json(500, {
                    "success": False,
                    "operation": operation,
                    "error": result_container.get("error", "Structured operation dispatch failed"),
                })
            return

        if self.path == "/files/upload":
            if FILE_STORE is None:
                self._send_json(503, {"error": "File transfer subsystem unavailable in standalone mode."})
                return
            data = self._read_json_body()
            if data is None:
                return
            try:
                meta = FILE_STORE.store_base64(
                    filename=data.get("filename", ""),
                    content_b64=data.get("content_base64", ""),
                    expected_sha256=data.get("sha256"),
                )
                self._send_json(200, meta)
            except FileTransferError as exc:
                status = 413 if exc.error_code == "FILE_TOO_LARGE" else 400
                self._send_json(status, {"error": str(exc), "error_code": exc.error_code})
            return

        if self.path == "/execute":
            # Security: verify execution is enabled BEFORE reading payload or queueing
            if not ALLOW_PYTHON_EXEC:
                self._send_json(403, {
                    "error": (
                        "Arbitrary Python execution is disabled by default (BLENDER_ALLOW_PYTHON_EXEC=false). "
                        "Use structured operations (POST /operate) or set BLENDER_ALLOW_PYTHON_EXEC=true."
                    )
                })
                return

            data = self._read_json_body()
            if data is None:
                return
            code = data.get("code", "")
            if not isinstance(code, str):
                self._send_json(400, {"error": "'code' must be a string."})
                return

            try:
                timeout = float(data.get("timeout", 60.0))
                if not math.isfinite(timeout) or timeout <= 0 or timeout > 600:
                    raise ValueError("timeout out of range")
            except (TypeError, ValueError):
                self._send_json(400, {"error": "'timeout' must be a finite number in (0, 600]."})
                return

            event = threading.Event()
            result_container = {}
            if not self._enqueue_or_503({
                "code": code,
                "result_container": result_container,
                "event": event,
            }):
                return

            finished = event.wait(timeout=timeout)
            if not finished:
                self._send_json(504, {"error": f"Execution timed out on Blender main thread after {timeout}s"})
                return

            self._send_json(200, result_container)
            return

        self._send_json(404, {"error": "Endpoint not found."})

    def log_message(self, format, *args):
        # Silence routine HTTP request logs to keep terminal clean and avoid leaking headers/tokens
        pass


class _ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def start_server():
    server = _ReusableThreadingHTTPServer((HOST, PORT), BridgeHandler)
    globals()["BRIDGE_SERVER"] = server
    print(f"[Blender Bridge] Listening on http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except Exception:
        pass


def stop_server():
    global SERVER_RUNNING
    SERVER_RUNNING = False

    # Drain any remaining tasks in TASK_QUEUE and signal their events to avoid blocking HTTP workers
    while not TASK_QUEUE.empty():
        try:
            task = TASK_QUEUE.get_nowait()
            result_container = task.get("result_container", {})
            result_container["success"] = False
            result_container["error"] = "Blender Bridge server is shutting down"
            done_event = task.get("event")
            if done_event:
                done_event.set()
        except queue.Empty:
            break

    if "BRIDGE_SERVER" in globals() and globals()["BRIDGE_SERVER"]:
        try:
            globals()["BRIDGE_SERVER"].shutdown()
            globals()["BRIDGE_SERVER"].server_close()
            print("[Blender Bridge] Server stopped.")
        except Exception as e:
            print(f"[Blender Bridge] Error stopping server: {e}")


if bpy is not None:
    # Start server in daemon thread
    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()

    # Register timer in Blender main thread
    if hasattr(bpy, "app") and hasattr(bpy.app, "timers"):
        if not bpy.app.timers.is_registered(process_queue):
            bpy.app.timers.register(process_queue, persistent=True)

    print("=" * 65)
    print(f" [Blender AI Bridge] READY! Connected to Blender {bpy.app.version_string}")
    print(f" [Blender AI Bridge] Listening on http://{HOST}:{PORT}")
    print(f" [Blender AI Bridge] MainThread ID: {MAIN_THREAD_ID} | Exec Allowed: {ALLOW_PYTHON_EXEC}")
    print("=" * 65)
