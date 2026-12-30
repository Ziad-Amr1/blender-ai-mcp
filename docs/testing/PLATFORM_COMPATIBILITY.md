# Platform Compatibility Matrix — `blender-ai-mcp`

## Verified Environments

| Platform | Python | Blender Runtime | Pure-Python Suite | Live Blender Runtime Suite | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Windows 11 (x86_64)** | 3.12.10 | **Blender 5.3.0** (`02f0899d78e3`) | Executed & Passed | **Executed & Passed** (`BLENDER_ALLOW_PYTHON_EXEC=false` & `true`) | **VERIFIED** |
| **Ubuntu Linux (CI)** | 3.10, 3.11, 3.12 | Not installed on runner | Executed & Passed | Skipped (`BLENDER_AVAILABLE=False`) | **PYTHON VERIFIED / BLENDER NOT RUN** |
| **Windows Server (CI)** | 3.10, 3.11, 3.12 | Not installed on runner | Executed & Passed | Skipped (`BLENDER_AVAILABLE=False`) | **PYTHON VERIFIED / BLENDER NOT RUN** |
| **macOS** | 3.10–3.12 | Not tested in this environment | Not run locally | Not run | **UNVERIFIED** |

## Portability Controls Implemented

- Cross-platform Blender discovery (`blender_mcp/portability.py`): checks `BLENDER_BIN`, `PATH` (`shutil.which("blender")`), Windows `Program Files\Blender Foundation`, macOS `/Applications/Blender.app`, and Linux `/usr/bin`, `/usr/local/bin`, `/snap/bin`, `~/.local/bin`.
- Zero hard-coded user paths or drive letters in runtime code or tests.
- Portable storage roots via `pathlib.Path`, `tempfile.gettempdir()`, `BLENDER_WORKFLOW_DIR`, and `BLENDER_BRIDGE_TRANSFER_DIR`.
- `blender-mcp doctor` (`blender-mcp doctor --json`) inspects OS, Python, Blender discovery, bridge connectivity, auth/exec settings, and directory writability.
- Portable file-transfer endpoints (`/files/upload`, `/files/download/<id>`, `/files/list`, `/files/delete/<id>`) with SHA-256 verification for remote or isolated deployments.
