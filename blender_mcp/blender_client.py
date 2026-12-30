"""
Blender Client Library
======================
Python client interface to communicate with a running Blender Live Bridge.
Routes all standard modeling, inspection, QA, recovery, rendering, and asset
operations through the native structured operations endpoint (POST /operate),
working safely with BLENDER_ALLOW_PYTHON_EXEC=false.
"""

from __future__ import annotations

import ast
import base64
import hashlib
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .operations.contracts import OperationValidationError
from .operations.registry import get_default_registry

DEFAULT_BRIDGE_URL = "http://127.0.0.1:9876"


class BlenderClient:
    def __init__(
        self,
        bridge_url: str = DEFAULT_BRIDGE_URL,
        timeout: float = 45.0,
        auth_token: Optional[str] = None,
    ):
        self.bridge_url = bridge_url.rstrip("/")
        self.timeout = timeout
        self.auth_token = auth_token or os.environ.get("BLENDER_BRIDGE_AUTH_TOKEN", "").strip() or None

    def _get_headers(self, additional: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        if additional:
            headers.update(additional)
        return headers

    def _request_json(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        to = float(timeout or self.timeout)
        headers = self._get_headers({"Content-Type": "application/json"} if payload is not None else None)
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(f"{self.bridge_url}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=to) as resp:
                raw = resp.read().decode("utf-8")
                parsed = json.loads(raw)
                if not isinstance(parsed, dict):
                    return {"success": False, "error": "Malformed non-object JSON response from bridge", "error_code": "MALFORMED_RESPONSE"}
                return parsed
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8")
                parsed_err = json.loads(err_body)
                if isinstance(parsed_err, dict):
                    parsed_err.setdefault("success", False)
                    parsed_err.setdefault("http_code", e.code)
                    parsed_err.setdefault("http_status", e.code)
                    return parsed_err
            except Exception:
                pass
            return {"success": False, "http_code": e.code, "http_status": e.code, "error": f"HTTP {e.code}: {err_body or e.reason}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # --- Health & Discovery ---

    def get_status(self) -> Dict[str, Any]:
        """Check connection status and active Blender file details."""
        try:
            req = urllib.request.Request(f"{self.bridge_url}/status", headers=self._get_headers())
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data
        except urllib.error.HTTPError as e:
            return {
                "status": "error",
                "http_code": e.code,
                "http_status": e.code,
                "bridge_url": self.bridge_url,
                "error": f"HTTP {e.code}: {e.reason}",
            }
        except Exception as e:
            return {
                "status": "disconnected",
                "bridge_url": self.bridge_url,
                "error": str(e),
                "hint": "Ensure Blender is running with blender_mcp/blender_bridge.py active.",
            }

    def list_operations(self) -> Dict[str, Any]:
        """Query the bridge for all supported native structured operations."""
        return self._request_json("GET", "/operations", timeout=10.0)

    # --- Structured Operations Engine (Works with BLENDER_ALLOW_PYTHON_EXEC=false) ---

    def operate(
        self,
        operation: str,
        params: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Validate and execute a native structured Blender operation via POST /operate."""
        registry = get_default_registry()
        try:
            req = registry.validate(operation, params)
        except OperationValidationError as exc:
            return {
                "success": False,
                "operation": operation,
                "error": str(exc),
                "error_code": exc.error_code,
            }
        payload = req.to_dict()
        payload["timeout"] = float(timeout or self.timeout)
        return self._request_json("POST", "/operate", payload=payload, timeout=payload["timeout"] + 5.0)

    # --- Optional Opt-In Arbitrary Python Execution ---

    def execute_python(self, code: str, timeout: Optional[float] = None) -> Dict[str, Any]:
        """Execute arbitrary Python code inside Blender's main thread (requires BLENDER_ALLOW_PYTHON_EXEC=true)."""
        to = float(timeout or self.timeout)
        try:
            payload = json.dumps({"code": code, "timeout": to}).encode("utf-8")
            req = urllib.request.Request(
                f"{self.bridge_url}/execute",
                data=payload,
                headers=self._get_headers({"Content-Type": "application/json"}),
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=to + 5.0) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8")
            try:
                err_data = json.loads(err_body)
                return {"success": False, "http_code": e.code, "http_status": e.code, "error": err_data.get("error", err_body)}
            except Exception:
                return {"success": False, "http_code": e.code, "http_status": e.code, "error": f"HTTP {e.code}: {err_body}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # --- Scene Inspection & Validation ---

    def inspect_scene(
        self,
        name_filter: str = "",
        object_type: str = "",
        collection: str = "",
        semantic_role: str = "",
        spatial_bounds: Optional[Dict[str, List[float]]] = None,
        detail_level: str = "full",
    ) -> Dict[str, Any]:
        """Retrieve scene objects, transforms, hierarchy, and metadata (read-only)."""
        has_filters = any([name_filter, object_type, collection, semantic_role, spatial_bounds, detail_level != "full"])
        if has_filters:
            res = self.operate(
                "scene.inspect",
                {
                    "name_filter": name_filter,
                    "object_type": object_type,
                    "collection": collection,
                    "semantic_role": semantic_role,
                    "spatial_bounds": spatial_bounds,
                    "detail_level": detail_level,
                },
            )
            if res.get("success") and isinstance(res.get("data"), dict):
                return res["data"]
            return res

        try:
            req = urllib.request.Request(f"{self.bridge_url}/inspect", headers=self._get_headers())
            with urllib.request.urlopen(req, timeout=15.0) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            # Safe fallback without eval(): attempt structured scene.inspect first
            op_res = self.operate("scene.inspect", {})
            if op_res.get("success") and isinstance(op_res.get("data"), dict):
                return op_res["data"]
            # Legacy fallback only if /execute is enabled, parsed safely with ast.literal_eval
            res = self.execute_python(
                "result = {'objects': [{'name': o.name, 'type': o.type} for o in bpy.data.objects], 'total_objects': len(bpy.data.objects)}"
            )
            if res.get("success") and isinstance(res.get("result"), str):
                try:
                    parsed = ast.literal_eval(res["result"])
                    if isinstance(parsed, dict):
                        return parsed
                except (ValueError, SyntaxError):
                    pass
            return {"error": str(e), "fallback_result": res}

    def validate_scene(self) -> Dict[str, Any]:
        """Run read-only scene geometry and visual readiness validation through GET /validate."""
        try:
            req = urllib.request.Request(f"{self.bridge_url}/validate", headers=self._get_headers())
            with urllib.request.urlopen(req, timeout=20.0) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8")
            try:
                err_data = json.loads(err_body)
                return {"success": False, "http_code": e.code, "http_status": e.code, "error": err_data.get("error", err_body)}
            except Exception:
                return {"success": False, "http_code": e.code, "http_status": e.code, "error": f"HTTP {e.code}: {err_body}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def query_objects(self, name_filter: str = "", object_type: str = "") -> List[Dict[str, Any]]:
        """Filter objects in the active scene by name substring and/or type."""
        scene = self.inspect_scene()
        if "objects" not in scene:
            return []
        objs = scene["objects"]
        if name_filter:
            objs = [o for o in objs if name_filter.lower() in o["name"].lower()]
        if object_type:
            objs = [o for o in objs if o["type"].upper() == object_type.upper()]
        return objs

    # --- High-Level Modeling & Asset Methods (Native Structured Operations) ---

    def select_objects(
        self,
        names: List[str],
        active_name: Optional[str] = None,
        deselect_others: bool = True,
    ) -> Dict[str, Any]:
        return self.operate(
            "object.select",
            {"names": names, "active_name": active_name, "deselect_others": deselect_others},
        )

    def create_primitive(
        self,
        primitive_type: str = "CUBE",
        name: Optional[str] = None,
        location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        size: float = 2.0,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "primitive_type": primitive_type,
            "location": list(location),
            "size": size,
        }
        if name is not None:
            params["name"] = name
        return self.operate("object.create_primitive", params)

    def transform_object(
        self,
        name: str,
        location: Optional[Tuple[float, float, float]] = None,
        rotation_euler: Optional[Tuple[float, float, float]] = None,
        scale: Optional[Tuple[float, float, float]] = None,
        relative: bool = False,
    ) -> Dict[str, Any]:
        return self.operate(
            "object.transform",
            {
                "name": name,
                "location": list(location) if location is not None else None,
                "rotation_euler": list(rotation_euler) if rotation_euler is not None else None,
                "scale": list(scale) if scale is not None else None,
                "relative": relative,
            },
        )

    def apply_modifier(
        self,
        name: str,
        modifier_type: str,
        modifier_name: Optional[str] = None,
        properties: Optional[Dict[str, Any]] = None,
        apply: bool = False,
    ) -> Dict[str, Any]:
        return self.operate(
            "geometry.apply_modifier",
            {
                "name": name,
                "modifier_type": modifier_type,
                "modifier_name": modifier_name,
                "properties": properties or {},
                "apply": apply,
            },
        )

    def setup_camera_light(
        self,
        camera_loc: Optional[Tuple[float, float, float]] = None,
        camera_target: Optional[Tuple[float, float, float]] = None,
        light_type: str = "SUN",
        light_energy: float = 5.0,
        light_loc: Optional[Tuple[float, float, float]] = None,
    ) -> Dict[str, Any]:
        return self.operate(
            "camera.setup",
            {
                "camera_loc": list(camera_loc) if camera_loc is not None else None,
                "camera_target": list(camera_target) if camera_target is not None else None,
                "light_type": light_type,
                "light_energy": light_energy,
                "light_loc": list(light_loc) if light_loc is not None else None,
            },
        )

    def create_material(
        self,
        name: str,
        base_color: Tuple[float, float, float, float] = (0.8, 0.8, 0.8, 1.0),
        metallic: float = 0.0,
        roughness: float = 0.5,
        assign_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self.operate(
            "material.create",
            {
                "name": name,
                "base_color": list(base_color),
                "metallic": metallic,
                "roughness": roughness,
                "assign_to": assign_to,
            },
        )

    def delete_objects(self, names: List[str]) -> Dict[str, Any]:
        return self.operate("object.delete", {"names": names})

    def render_viewport(
        self,
        output_path: str,
        resolution: Tuple[int, int] = (1920, 1080),
        render_engine: str = "BLENDER_EEVEE_NEXT",
        samples: int = 32,
    ) -> Dict[str, Any]:
        return self.operate(
            "render.execute",
            {
                "output_path": output_path,
                "resolution": list(resolution),
                "engine": render_engine,
                "samples": samples,
            },
            timeout=120.0,
        )

    def import_model(self, filepath: str) -> Dict[str, Any]:
        return self.operate("asset.import", {"filepath": filepath})

    def export_model(
        self,
        filepath: str,
        format_type: str = "stl",
        selected_only: bool = False,
    ) -> Dict[str, Any]:
        return self.operate(
            "asset.export",
            {"filepath": filepath, "format_type": format_type, "selected_only": selected_only},
        )

    # --- Portable File Transfer (Phase 10) ---

    def upload_file(self, local_path: str) -> Dict[str, Any]:
        """Upload a local file to the bridge's managed temporary storage with SHA-256 verification."""
        p = Path(local_path)
        if not p.is_file():
            return {"success": False, "error": f"Local file not found: {local_path}", "error_code": "FILE_NOT_FOUND"}
        raw = p.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        b64 = base64.b64encode(raw).decode("ascii")
        return self._request_json(
            "POST",
            "/files/upload",
            payload={"filename": p.name, "content_base64": b64, "sha256": digest},
        )

    def download_file(self, file_id: str, dest_path: Optional[str] = None) -> Dict[str, Any]:
        """Download a managed file from the bridge and verify its SHA-256 digest."""
        res = self._request_json("GET", f"/files/download/{file_id}")
        if "content_base64" not in res:
            return res
        raw = base64.b64decode(res["content_base64"])
        digest = hashlib.sha256(raw).hexdigest()
        if res.get("sha256") and digest != res["sha256"]:
            return {"success": False, "error": "SHA-256 verification failed on download", "error_code": "SHA256_MISMATCH"}
        if dest_path:
            out = Path(dest_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(raw)
            res["saved_to"] = str(out)
        res["success"] = True
        return res

    def list_files(self) -> Dict[str, Any]:
        return self._request_json("GET", "/files/list")

    def delete_file(self, file_id: str) -> Dict[str, Any]:
        return self._request_json("DELETE", f"/files/delete/{file_id}")
