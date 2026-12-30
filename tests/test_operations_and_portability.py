"""Unit, boundary, and contract tests for structured operations, file transfer, portability, and CLI."""

from __future__ import annotations

import base64
import hashlib
from unittest.mock import patch

import pytest

from blender_mcp.blender_client import BlenderClient
from blender_mcp.cli import main as cli_main
from blender_mcp.cli import run_doctor
from blender_mcp.file_transfer import FileTransferError, ManagedFileStore
from blender_mcp.operations.contracts import OperationValidationError
from blender_mcp.operations.registry import get_default_registry
from blender_mcp.portability import candidate_blender_paths, check_directory_writable
from blender_mcp.workflow_state import VALID_WORKFLOW_STATUSES


def test_operation_registry_lists_core_operations():
    reg = get_default_registry()
    ops = reg.list_operations()
    names = {o["name"] for o in ops}
    assert len(ops) >= 28
    for expected in (
        "object.create_primitive",
        "object.transform",
        "object.delete",
        "geometry.boolean",
        "geometry.array",
        "geometry.parametric_component",
        "geometry.validate",
        "scene.check_collisions",
        "snapshot.create",
        "snapshot.restore",
        "render.execute",
        "asset.export",
    ):
        assert expected in names


@pytest.mark.parametrize(
    "op_name,params,expected_code",
    [
        ("nonexistent.op", {}, "UNKNOWN_OPERATION"),
        ("object.create_primitive", {"primitive_type": "DRAGON"}, "INVALID_ENUM"),
        ("object.create_primitive", {"size": -1.0}, "INVALID_RANGE"),
        ("object.create_primitive", {"size": float("nan")}, "INVALID_NUMBER"),
        ("object.create_primitive", {"location": [1.0, float("inf"), 0.0]}, "INVALID_VECTOR"),
        ("object.transform", {"name": "Cube", "location": [1.0, 2.0]}, "INVALID_VECTOR"),
        ("object.delete", {"names": []}, "INVALID_LIST"),
        ("geometry.boolean", {"target": "A", "cutter": "B", "operation": "XOR"}, "INVALID_ENUM"),
        ("geometry.boolean", {"target": "A", "cutter": "B", "apply": False, "remove_cutter": True}, "INVALID_PAIR"),
        ("geometry.array", {"source": "A", "mode": "spiral"}, "INVALID_ENUM"),
        ("geometry.parametric_component", {"element": "wall", "name": "W1", "dimensions": [1.0, 0.0, 3.0]}, "INVALID_RANGE"),
        ("asset.export", {"filepath": "bad\x00path.stl"}, "INVALID_PATH"),
        ("asset.export", {"filepath": "ok.xyz", "format_type": "xyz"}, "INVALID_ENUM"),
        ("material.create", {"name": "M1", "base_color": [1.5, 0.0, 0.0, 1.0]}, "INVALID_RANGE"),
        ("render.configure", {"resolution": [10, 10]}, "INVALID_RANGE"),
    ],
)
def test_operation_validation_rejects_invalid_inputs(op_name, params, expected_code):
    reg = get_default_registry()
    with pytest.raises(OperationValidationError) as exc:
        reg.validate(op_name, params)
    assert exc.value.error_code == expected_code


def test_client_operate_validates_locally_before_http():
    client = BlenderClient(bridge_url="http://127.0.0.1:9999")
    res = client.operate("object.create_primitive", {"size": -5.0})
    assert res["success"] is False
    assert res["error_code"] == "INVALID_RANGE"


@patch("urllib.request.urlopen")
def test_client_inspect_scene_fallback_no_eval(mock_urlopen):
    """Ensure inspect_scene fallback never executes arbitrary code via eval()."""
    mock_urlopen.side_effect = OSError("network down")
    client = BlenderClient()
    with patch.object(
        client,
        "execute_python",
        return_value={"success": True, "result": "__import__('os').getcwd()"},
    ):
        res = client.inspect_scene()
        assert "error" in res

    with patch.object(
        client,
        "execute_python",
        return_value={"success": True, "result": "{'objects': [], 'total_objects': 0}"},
    ):
        res = client.inspect_scene()
        assert res == {"objects": [], "total_objects": 0}


def test_managed_file_store_roundtrip_and_security(tmp_path):
    store = ManagedFileStore(root_dir=tmp_path, max_file_bytes=1024)
    payload = b"solid test\nendsolid test\n"
    digest = hashlib.sha256(payload).hexdigest()
    b64 = base64.b64encode(payload).decode("ascii")

    meta = store.store_base64("sample.stl", b64, expected_sha256=digest)
    assert meta["sha256"] == digest
    assert meta["size_bytes"] == len(payload)

    downloaded = store.read_base64(meta["file_id"])
    assert base64.b64decode(downloaded["content_base64"]) == payload
    assert len(store.list_files()) == 1

    # SHA-256 mismatch rejected
    with pytest.raises(FileTransferError) as exc:
        store.store_base64("bad.stl", b64, expected_sha256="0" * 64)
    assert exc.value.error_code == "SHA256_MISMATCH"

    # Path traversal rejected
    with pytest.raises(FileTransferError) as exc:
        store.store_base64("../escape.stl", b64)
    assert exc.value.error_code == "INVALID_FILENAME"

    # Disallowed extension rejected
    with pytest.raises(FileTransferError) as exc:
        store.store_base64("script.exe", b64)
    assert exc.value.error_code == "DISALLOWED_EXTENSION"

    # Size limit rejected
    with pytest.raises(FileTransferError) as exc:
        store.store_bytes("huge.stl", b"x" * 2048)
    assert exc.value.error_code == "FILE_TOO_LARGE"

    assert store.delete_file(meta["file_id"]) is True
    assert store.list_files() == []


def test_portability_and_doctor_cli(tmp_path, capsys):
    assert isinstance(candidate_blender_paths(), list)
    chk = check_directory_writable(tmp_path / "probe_dir")
    assert chk["writable"] is True

    report = run_doctor(bridge_url="http://127.0.0.1:19999")
    assert report["package"] == "blender-ai-mcp"
    assert report["capabilities"]["structured_operations_work_without_python_exec"] is True
    assert report["capabilities"]["structured_operations_count"] >= 28

    rc = cli_main(["doctor", "--json", "--bridge-url", "http://127.0.0.1:19999"])
    captured = capsys.readouterr().out
    assert '"structured_operations_count"' in captured
    assert rc in (0, 1)


def test_workflow_statuses_complete():
    for state in ("planned", "ready", "running", "completed", "failed", "blocked", "cancelled"):
        assert state in VALID_WORKFLOW_STATUSES


def test_managed_file_store_concurrent_uploads(tmp_path):
    """Concurrent uploads across worker threads must not corrupt ManagedFileStore index."""
    import concurrent.futures

    store = ManagedFileStore(root_dir=tmp_path, max_file_bytes=4096)

    def _upload(idx: int):
        raw = f"solid cube_{idx}\nendsolid cube_{idx}\n".encode("utf-8")
        return store.store_bytes(f"cube_{idx}.stl", raw)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_upload, range(24)))

    ids = {r["file_id"] for r in results}
    assert len(ids) == 24
    assert len(store.list_files()) == 24
    assert store.cleanup_all() == 24
    assert store.list_files() == []

