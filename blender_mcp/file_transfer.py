"""Portable file-transfer storage contract with SHA-256 verification and sandboxing.

Supports both local same-machine workflows and remote/isolated MCP-to-Bridge
deployments without exposing unrestricted filesystem access.
"""

from __future__ import annotations

import base64
import hashlib
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from .portability import get_transfer_storage_dir

# Default 7 MiB raw cap so Base64-encoded payloads stay within the 10 MiB HTTP body limit
DEFAULT_MAX_TRANSFER_BYTES = int(os.environ.get("BLENDER_MAX_TRANSFER_BYTES", str(7 * 1024 * 1024)))
ALLOWED_TRANSFER_EXTENSIONS = {
    ".stl",
    ".obj",
    ".mtl",
    ".fbx",
    ".gltf",
    ".glb",
    ".ply",
    ".png",
    ".jpg",
    ".jpeg",
    ".exr",
    ".blend",
    ".json",
}


class FileTransferError(ValueError):
    """Raised when a file transfer request violates security or integrity constraints."""

    def __init__(self, message: str, error_code: str = "TRANSFER_ERROR") -> None:
        super().__init__(message)
        self.error_code = error_code


class ManagedFileStore:
    """Sandboxed temporary file store with unique IDs, SHA-256 checks, and cleanup."""

    def __init__(
        self,
        root_dir: Optional[Path] = None,
        max_file_bytes: int = DEFAULT_MAX_TRANSFER_BYTES,
    ) -> None:
        self.root_dir = (root_dir or get_transfer_storage_dir()).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.max_file_bytes = max_file_bytes
        self._index: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def _safe_filename(self, filename: str) -> str:
        if not isinstance(filename, str) or not filename.strip():
            raise FileTransferError("filename must be a non-empty string.", "INVALID_FILENAME")
        if "\x00" in filename or "/" in filename or "\\" in filename or ".." in filename:
            raise FileTransferError("filename must be a single safe basename without path separators.", "INVALID_FILENAME")
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_TRANSFER_EXTENSIONS:
            raise FileTransferError(
                f"Extension '{ext}' is not allowed. Allowed: {sorted(ALLOWED_TRANSFER_EXTENSIONS)}",
                "DISALLOWED_EXTENSION",
            )
        return Path(filename).name

    def store_bytes(
        self,
        filename: str,
        raw_bytes: bytes,
        expected_sha256: Optional[str] = None,
    ) -> Dict[str, Any]:
        safe_name = self._safe_filename(filename)
        if len(raw_bytes) > self.max_file_bytes:
            raise FileTransferError(
                f"File exceeds maximum allowed transfer size ({self.max_file_bytes} bytes).",
                "FILE_TOO_LARGE",
            )
        digest = hashlib.sha256(raw_bytes).hexdigest()
        if expected_sha256 and digest.lower() != expected_sha256.strip().lower():
            raise FileTransferError(
                f"SHA-256 mismatch: expected {expected_sha256}, computed {digest}.",
                "SHA256_MISMATCH",
            )
        file_id = f"f_{uuid.uuid4().hex[:12]}"
        target = (self.root_dir / f"{file_id}_{safe_name}").resolve()
        if self.root_dir not in target.parents or target.is_symlink():
            raise FileTransferError("Resolved path escaped managed transfer root or is a symlink.", "PATH_ESCAPE")
        target.write_bytes(raw_bytes)
        meta = {
            "file_id": file_id,
            "filename": safe_name,
            "path": str(target),
            "size_bytes": len(raw_bytes),
            "sha256": digest,
            "created_at": time.time(),
        }
        with self._lock:
            self._index[file_id] = meta
        return dict(meta)

    def store_base64(
        self,
        filename: str,
        content_b64: str,
        expected_sha256: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            raw = base64.b64decode(content_b64, validate=True)
        except Exception as exc:
            raise FileTransferError(f"Invalid base64 payload: {exc}", "INVALID_BASE64") from exc
        return self.store_bytes(filename, raw, expected_sha256=expected_sha256)

    def get_metadata(self, file_id: str) -> Dict[str, Any]:
        with self._lock:
            meta = self._index.get(file_id)
        if meta is None:
            raise FileTransferError(f"Managed file '{file_id}' not found.", "NOT_FOUND")
        p = Path(meta["path"])
        if p.is_symlink() or self.root_dir not in p.resolve().parents or not p.is_file():
            raise FileTransferError(f"Managed file '{file_id}' is missing or outside sandbox.", "NOT_FOUND")
        return dict(meta)

    def read_base64(self, file_id: str) -> Dict[str, Any]:
        meta = self.get_metadata(file_id)
        raw = Path(meta["path"]).read_bytes()
        meta["content_base64"] = base64.b64encode(raw).decode("ascii")
        meta["sha256"] = hashlib.sha256(raw).hexdigest()
        return meta

    def list_files(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        with self._lock:
            items = list(self._index.items())
        for fid, meta in items:
            p = Path(meta["path"])
            if not p.is_symlink() and p.is_file():
                out.append({k: v for k, v in meta.items() if k != "path"})
            else:
                with self._lock:
                    self._index.pop(fid, None)
        return out

    def delete_file(self, file_id: str) -> bool:
        with self._lock:
            meta = self._index.pop(file_id, None)
        if meta is None:
            return False
        p = Path(meta["path"])
        if not p.is_symlink() and self.root_dir in p.resolve().parents:
            p.unlink(missing_ok=True)
        return True

    def cleanup_all(self) -> int:
        count = 0
        for fid in list(self._index.keys()):
            if self.delete_file(fid):
                count += 1
        return count
