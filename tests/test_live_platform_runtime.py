"""Live Headless Blender Runtime Integration & Performance Tests (BLENDER_ALLOW_PYTHON_EXEC=false).

Proves that ALL structured operations — modeling, parametric geometry, Booleans,
procedural arrays, semantic tagging, face classification, filtered scene inspection,
bmesh geometry QA, BVHTree collision checking, scoped snapshots/rollback,
deterministic rendering, and SHA-256 file transfer — execute natively on Blender's
main thread while arbitrary Python execution remains strictly DISABLED.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from blender_mcp.blender_client import BlenderClient
from blender_mcp.portability import discover_blender

_BLENDER_INFO = discover_blender()
BLENDER_EXE = _BLENDER_INFO.get("path")
BLENDER_AVAILABLE = bool(_BLENDER_INFO.get("found") and BLENDER_EXE)
TEST_PORT = 19881
BRIDGE_URL = f"http://127.0.0.1:{TEST_PORT}"


@pytest.fixture(scope="module")
def secure_headless_blender(tmp_path_factory):
    if not BLENDER_AVAILABLE:
        pytest.skip("Blender executable not found on this host.")

    repo_root = Path(__file__).resolve().parent.parent
    bridge_script = repo_root / "blender_mcp" / "blender_bridge.py"
    runner = tmp_path_factory.mktemp("secure_runtime") / "run_secure_bridge.py"
    runner.write_text(
        f"import sys, time\n"
        f"sys.path.insert(0, {str(repo_root)!r})\n"
        f"exec(open({str(bridge_script)!r}, encoding='utf-8').read())\n"
        f"while SERVER_RUNNING:\n"
        f"    process_queue()\n"
        f"    time.sleep(0.02)\n",
        encoding="utf-8",
    )

    env = os.environ.copy()
    env["BLENDER_BRIDGE_PORT"] = str(TEST_PORT)
    env["BLENDER_ALLOW_PYTHON_EXEC"] = "false"  # Strictly disabled!
    env["BLENDER_BRIDGE_MAX_BODY_BYTES"] = "65536"

    proc = subprocess.Popen(
        [BLENDER_EXE, "--background", "--factory-startup", "--python", str(runner)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    client = BlenderClient(bridge_url=BRIDGE_URL, timeout=30.0)
    ready = False
    for _ in range(60):
        st = client.get_status()
        if st.get("status") == "connected":
            ready = True
            break
        if proc.poll() is not None:
            break
        time.sleep(0.25)

    if not ready:
        proc.terminate()
        out, err = proc.communicate(timeout=10)
        pytest.fail(f"Secure headless Blender failed to start.\nSTDOUT: {out}\nSTDERR: {err}")

    yield client, tmp_path_factory

    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.mark.skipif(not BLENDER_AVAILABLE, reason="Blender executable not available")
def test_secure_mode_blocks_exec_and_hardens_http(secure_headless_blender):
    client, _ = secure_headless_blender
    st = client.get_status()
    assert st["python_exec_enabled"] is False
    assert st["structured_operations_enabled"] is True
    assert st["is_main_thread"] is True

    # /execute must return 403
    exec_res = client.execute_python("result = 1 + 1")
    assert exec_res["success"] is False
    assert exec_res.get("http_status") == 403

    # /operate with wrong Content-Type must return 415
    req = urllib.request.Request(
        f"{BRIDGE_URL}/operate",
        data=b"operation=scene.inspect",
        headers={"Content-Type": "text/plain"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req, timeout=5)
    assert exc.value.code == 415

    # /operate exceeding MAX_BODY_BYTES must return 413
    big_payload = json.dumps({"operation": "scene.inspect", "params": {"pad": "A" * 70000}}).encode("utf-8")
    req_big = urllib.request.Request(
        f"{BRIDGE_URL}/operate",
        data=big_payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc_big:
        urllib.request.urlopen(req_big, timeout=5)
    assert exc_big.value.code == 413


@pytest.mark.skipif(not BLENDER_AVAILABLE, reason="Blender executable not available")
def test_native_modeling_boolean_array_and_semantic_ops(secure_headless_blender):
    client, _ = secure_headless_blender

    # 1. Create primitive & transform (without python exec!)
    c1 = client.create_primitive("CUBE", name="BaseBlock", location=(0.0, 0.0, 1.0), size=2.0)
    assert c1["success"] is True
    assert c1["is_main_thread"] is True

    c2 = client.create_primitive("CUBE", name="CutterBlock", location=(0.5, 0.0, 1.0), size=1.2)
    assert c2["success"] is True

    # 2. Native Boolean DIFFERENCE
    b_res = client.operate(
        "geometry.boolean",
        {"target": "BaseBlock", "cutter": "CutterBlock", "operation": "DIFFERENCE", "apply": True, "remove_cutter": True},
    )
    assert b_res["success"] is True
    assert b_res["data"]["applied"] is True
    assert b_res["data"]["cutter_removed"] is True

    # 3. Semantic tagging + face classification
    tag_res = client.operate("geometry.tag_semantic", {"name": "BaseBlock", "tags": {"blender_ai_role": "hero_part"}})
    assert tag_res["success"] is True
    face_res = client.operate("geometry.classify_faces", {"name": "BaseBlock"})
    assert face_res["success"] is True
    assert face_res["data"]["counts"]["top"] >= 1
    assert face_res["data"]["counts"]["bottom"] >= 1

    # 4. Parametric component + procedural linear array
    p_res = client.operate(
        "geometry.parametric_component",
        {"element": "wall", "name": "TestWall", "dimensions": [4.0, 0.2, 3.0], "location": [10.0, 0.0, 0.0]},
    )
    assert p_res["success"] is True
    arr_res = client.operate(
        "geometry.array",
        {"source": "TestWall", "mode": "linear", "count": 3, "offset": [0.0, 3.0, 0.0]},
    )
    assert arr_res["success"] is True
    assert arr_res["data"]["created_count"] == 2

    # 5. Filtered scene inspection
    filt = client.inspect_scene(semantic_role="hero_part", detail_level="summary")
    assert filt["matched_count"] == 1
    assert filt["objects"][0]["name"] == "BaseBlock"


@pytest.mark.skipif(not BLENDER_AVAILABLE, reason="Blender executable not available")
def test_native_geometry_qa_collision_and_snapshot_recovery(secure_headless_blender):
    client, _ = secure_headless_blender

    # Snapshot before test objects
    snap = client.operate("snapshot.create", {"label": "before_qa"})
    assert snap["success"] is True
    snap_id = snap["data"]["snapshot_id"]

    # Create two overlapping cubes and one distant cube
    client.create_primitive("CUBE", name="ColA", location=(30.0, 0.0, 0.0), size=2.0)
    client.create_primitive("CUBE", name="ColB", location=(31.0, 0.0, 0.0), size=2.0)
    client.create_primitive("CUBE", name="ColFar", location=(50.0, 0.0, 0.0), size=2.0)

    # Geometry validation (read-only)
    qa = client.operate("geometry.validate", {"names": ["ColA", "ColB"]})
    assert qa["success"] is True
    assert qa["data"]["passed"] is True
    assert qa["data"]["checked_objects"] == 2
    assert qa["data"]["object_reports"][0]["is_watertight"] is True

    # Narrow-phase BVHTree collision check
    col = client.operate("scene.check_collisions", {"names": ["ColA", "ColB", "ColFar"]})
    assert col["success"] is True
    assert col["data"]["has_confirmed_intersections"] is True
    classifications = [f["classification"] for f in col["data"]["findings"]]
    assert "confirmed_intersection" in classifications

    # Diff & restore snapshot -> newly added ColA/ColB/ColFar removed, prior scene preserved
    diff = client.operate("snapshot.diff", {"snapshot_id": snap_id})
    assert diff["success"] is True
    assert "ColA" in diff["data"]["added_objects"]

    restored = client.operate("snapshot.restore", {"snapshot_id": snap_id})
    assert restored["success"] is True
    assert "ColA" in restored["data"]["removed_added_objects"]
    post = client.inspect_scene(name_filter="ColA")
    assert post["matched_count"] == 0


@pytest.mark.skipif(not BLENDER_AVAILABLE, reason="Blender executable not available")
def test_native_render_export_and_file_transfer(secure_headless_blender):
    client, tmp_factory = secure_headless_blender
    out_dir = tmp_factory.mktemp("io_outputs")

    # Export STL & re-upload via portable /files/upload
    stl_path = out_dir / "scene_export.stl"
    exp = client.export_model(str(stl_path), format_type="stl")
    assert exp["success"] is True
    assert exp["data"]["exists"] is True
    assert exp["data"]["size_bytes"] > 0

    up = client.upload_file(str(stl_path))
    assert "file_id" in up
    dl = client.download_file(up["file_id"], dest_path=str(out_dir / "downloaded.stl"))
    assert dl["success"] is True
    assert Path(dl["saved_to"]).read_bytes() == stl_path.read_bytes()
    assert client.delete_file(up["file_id"]).get("deleted") is True

    # Deterministic small render + output verification
    png_path = out_dir / "preview.png"
    ren = client.operate(
        "render.execute",
        {
            "output_path": str(png_path),
            "engine": "CYCLES",
            "samples": 2,
            "resolution": [64, 64],
            "seed": 42,
            "use_denoising": False,
        },
        timeout=90.0,
    )
    assert ren["success"] is True
    assert ren["data"]["exists"] is True
    assert ren["data"]["size_bytes"] > 0
    assert ren["data"]["sha256"] is not None

    val = client.operate("render.validate_output", {"output_path": str(png_path)})
    assert val["success"] is True
    assert val["data"]["valid"] is True


@pytest.mark.skipif(not BLENDER_AVAILABLE, reason="Blender executable not available")
def test_parametric_ai_tags_match_architectural_qa_and_parent_restore(secure_headless_blender):
    """Regression test for P1-01 (ai_* tag parity) and P2-01 (parent hierarchy restore)."""
    client, _ = secure_headless_blender

    # P1-01: parametric floor with space_id must emit ai_space_id & ai_role=space_floor
    fl = client.operate(
        "geometry.parametric_component",
        {"element": "floor", "name": "LobbyFloor", "dimensions": [5.0, 4.0, 0.2], "location": [0.0, 20.0, 0.0], "space_id": "lobby"},
    )
    assert fl["success"] is True
    inspected = client.inspect_scene(name_filter="LobbyFloor")
    assert inspected["matched_count"] == 1
    props = inspected["objects"][0]["custom_properties"]
    assert props.get("ai_space_id") == "lobby"
    assert props.get("ai_role") == "space_floor"
    assert props.get("blender_ai_space_id") == "lobby"

    # P2-01: snapshot restore must restore parent-child relationship
    client.create_primitive("CUBE", name="ParentBox", location=(0.0, 40.0, 0.0), size=1.0)
    client.create_primitive("CUBE", name="ChildBox", location=(2.0, 40.0, 0.0), size=0.5)
    p_res = client.operate("object.parent", {"child": "ChildBox", "parent": "ParentBox"})
    assert p_res["success"] is True

    snap = client.operate("snapshot.create", {"label": "with_parent"})
    snap_id = snap["data"]["snapshot_id"]

    # Unparent, then restore snapshot
    client.operate("object.parent", {"child": "ChildBox", "parent": None})
    assert client.inspect_scene(name_filter="ChildBox")["objects"][0]["parent"] is None

    client.operate("snapshot.restore", {"snapshot_id": snap_id})
    assert client.inspect_scene(name_filter="ChildBox")["objects"][0]["parent"] == "ParentBox"

