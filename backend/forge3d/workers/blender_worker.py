from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from forge3d.errors import ForgeError
from forge3d.models import Project


class BlenderWorker:
    """Runs a single export in an isolated headless Blender process."""

    def __init__(self, timeout_seconds: int = 120) -> None:
        self.timeout_seconds = timeout_seconds
        self.script = Path(__file__).with_name("blender_export.py")

    def executable(self) -> str | None:
        configured = os.environ.get("FORGE3D_BLENDER_PATH")
        candidates = [
            configured,
            r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe",
            shutil.which("blender"),
            shutil.which("blender.exe"),
        ]
        return next((candidate for candidate in candidates if candidate and Path(candidate).is_file()), None)

    def health(self) -> dict[str, str | bool]:
        executable = self.executable()
        return {"available": executable is not None, "executable": executable or ""}

    def export_glb(self, project: Project, destination: Path) -> dict[str, int]:
        executable = self.executable()
        if not executable:
            raise ForgeError(
                "WORKER_UNAVAILABLE",
                "Blender was not found. Set FORGE3D_BLENDER_PATH to blender.exe.",
                recoverable=False,
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="forge3d-export-", dir=destination.parent) as temporary_dir:
            snapshot_path = Path(temporary_dir) / "project.json"
            staged_glb = Path(temporary_dir) / "snapshot.glb"
            snapshot_path.write_text(project.model_dump_json(), encoding="utf-8")
            command = [
                executable,
                "--background",
                "--factory-startup",
                "--python",
                str(self.script),
                "--",
                "--input",
                str(snapshot_path),
                "--output",
                str(staged_glb),
            ]
            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired as error:
                raise ForgeError("WORKER_TIMEOUT", "Blender export timed out", recoverable=True) from error
            if result.returncode != 0 or not staged_glb.is_file():
                tail = (result.stderr or result.stdout)[-2000:]
                raise ForgeError(
                    "EXPORT_FAILED",
                    "Blender could not export the GLB snapshot",
                    recoverable=True,
                    details={"worker_output": tail, "return_code": result.returncode},
                )
            validation = validate_glb(staged_glb)
            os.replace(staged_glb, destination)
        return validation


def validate_glb(path: Path) -> dict[str, int]:
    """Validate essential GLB 2.0 container invariants without trusting Blender success alone."""
    data = path.read_bytes()
    if len(data) < 20:
        raise ForgeError("VALIDATION_FAILED", "GLB file is too small", recoverable=False)
    if data[0:4] != b"glTF":
        raise ForgeError("VALIDATION_FAILED", "GLB header magic is invalid", recoverable=False)
    version = int.from_bytes(data[4:8], "little")
    declared_length = int.from_bytes(data[8:12], "little")
    if version != 2 or declared_length != len(data):
        raise ForgeError("VALIDATION_FAILED", "GLB version or declared length is invalid", recoverable=False)
    offset = 12
    json_found = False
    chunks = 0
    while offset < len(data):
        if offset + 8 > len(data):
            raise ForgeError("VALIDATION_FAILED", "GLB chunk header is truncated", recoverable=False)
        chunk_length = int.from_bytes(data[offset:offset + 4], "little")
        chunk_type = data[offset + 4:offset + 8]
        offset += 8
        if chunk_length % 4 or offset + chunk_length > len(data):
            raise ForgeError("VALIDATION_FAILED", "GLB chunk bounds are invalid", recoverable=False)
        if chunk_type == b"JSON":
            try:
                document = json.loads(data[offset:offset + chunk_length].decode("utf-8").rstrip(" \t\r\n\x00"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ForgeError("VALIDATION_FAILED", "GLB JSON chunk is invalid", recoverable=False) from error
            if document.get("asset", {}).get("version") != "2.0":
                raise ForgeError("VALIDATION_FAILED", "GLB does not declare glTF 2.0", recoverable=False)
            json_found = True
        offset += chunk_length
        chunks += 1
    if offset != len(data) or not json_found:
        raise ForgeError("VALIDATION_FAILED", "GLB container has no valid JSON chunk", recoverable=False)
    return {"errors": 0, "warnings": 0, "bytes": len(data), "chunks": chunks}
