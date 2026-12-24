"""Unit tests for the optional Sculta CLI adapter."""
import json
import subprocess
from pathlib import Path

from blender_mcp.sculta_client import ScultaClient


def test_status_reports_missing_cli(monkeypatch):
    monkeypatch.delenv("SCULTA_BIN", raising=False)
    monkeypatch.setattr("blender_mcp.sculta_client.shutil.which", lambda _name: None)
    result = ScultaClient().get_status()
    assert result["available"] is False
    assert "SCULTA_BIN" in result["error"]


def test_status_reads_cli_version(monkeypatch):
    def fake_run(command, **kwargs):
        assert command == ["sculta", "--version"]
        assert kwargs["shell"] is False
        return subprocess.CompletedProcess(command, 0, stdout="sculta 0.5.0\n", stderr="")
    monkeypatch.setattr("blender_mcp.sculta_client.subprocess.run", fake_run)
    result = ScultaClient(binary="sculta").get_status()
    assert result["available"] is True
    assert result["version"] == "sculta 0.5.0"


def test_evaluate_to_glb_uses_stdin_no_fs_strict_and_scene_export(tmp_path, monkeypatch):
    output_path = tmp_path / "handoff.glb"
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        output_arg = command[command.index("--out") + 1]
        Path(output_arg).write_bytes(b"glTF-test")
        return subprocess.CompletedProcess(
            command, 0, stdout=json.dumps({"ok": True, "parts": 2}), stderr=""
        )

    monkeypatch.setattr("blender_mcp.sculta_client.subprocess.run", fake_run)
    result = ScultaClient(binary="sculta").evaluate_to_glb(
        script="base = box(4, 3, 0.2)\nwall = box(4, 0.2, 2) | move(0, 0, 1)",
        output_path=str(output_path),
        unit="m",
        strict=True,
        critique=True,
        timeout_seconds=20,
    )

    command = captured["command"]
    assert command[0:2] == ["sculta", "eval"]
    assert "--json" in command
    assert "--no-fs" in command
    assert "--strict" in command
    assert "--scene" in command
    assert "--critique" in command
    assert command[-1] == "-"
    assert captured["kwargs"]["input"].startswith("base = box")
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["timeout"] == 20
    assert result["success"] is True
    assert result["size_bytes"] == len(b"glTF-test")


def test_evaluate_rejects_invalid_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr("blender_mcp.sculta_client.subprocess.run", lambda *_a, **_k: None)
    client = ScultaClient(binary="sculta")
    assert client.evaluate_to_glb("", str(tmp_path / "a.glb"))["stage"] == "input_validation"
    assert client.evaluate_to_glb("box(1,1,1)", str(tmp_path / "a.obj"))["stage"] == "input_validation"
    assert client.evaluate_to_glb("box(1,1,1)", str(tmp_path / "a.glb"), unit="yards")["stage"] == "input_validation"
    assert client.evaluate_to_glb("x" * (64 * 1024 + 1), str(tmp_path / "a.glb"))["stage"] == "input_validation"


def test_evaluate_reports_strict_failure_without_importing(tmp_path, monkeypatch):
    output_path = tmp_path / "failed.glb"

    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(
            command, 3, stdout=json.dumps({"ok": False, "violations": ["NON_MANIFOLD"]}),
            stderr="strict invariant failure",
        )

    monkeypatch.setattr("blender_mcp.sculta_client.subprocess.run", fake_run)
    result = ScultaClient(binary="sculta").evaluate_to_glb("box(1,1,1)", str(output_path))
    assert result["success"] is False
    assert result["exit_code"] == 3
    assert result["observation"]["ok"] is False
    assert not output_path.exists()


def test_evaluate_reports_timeout(tmp_path, monkeypatch):
    def fake_run(command, **kwargs):
        raise subprocess.TimeoutExpired(command, timeout=kwargs["timeout"])
    monkeypatch.setattr("blender_mcp.sculta_client.subprocess.run", fake_run)
    result = ScultaClient(binary="sculta").evaluate_to_glb("box(1,1,1)", str(tmp_path / "x.glb"))
    assert result["success"] is False
    assert "timeout" in result["error"].lower()
