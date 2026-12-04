"""Dependency-free stdio MCP bridge backed by Forge3D's local REST API."""

from __future__ import annotations

import json
import os
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


API_URL = os.environ.get("FORGE3D_API_URL", "http://127.0.0.1:8000").rstrip("/")


TOOLS = [
    {
        "name": "forge3d_list_capabilities",
        "description": "Discover the currently implemented, safe Forge3D modelling commands.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "forge3d_execute_command",
        "description": "Execute one validated Forge3D modelling command against a project.",
        "inputSchema": {
            "type": "object",
            "required": ["project_id", "command"],
            "properties": {"project_id": {"type": "string"}, "command": {"type": "object"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "forge3d_run_construction_plan",
        "description": "Use the local construction planner to build a supported asset transactionally.",
        "inputSchema": {
            "type": "object",
            "required": ["project_id", "prompt"],
            "properties": {"project_id": {"type": "string"}, "prompt": {"type": "string"}},
            "additionalProperties": False,
        },
    },
]


def api_request(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    request = Request(f"{API_URL}{path}", data=payload, method=method, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Forge3D API returned {error.code}: {details}") from error
    except URLError as error:
        raise RuntimeError(f"Forge3D API is unavailable at {API_URL}: {error.reason}") from error


def tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "forge3d_list_capabilities":
        return api_request("GET", "/api/capabilities")
    if name == "forge3d_execute_command":
        return api_request("POST", f"/api/projects/{arguments['project_id']}/commands", arguments["command"])
    if name == "forge3d_run_construction_plan":
        return api_request("POST", f"/api/projects/{arguments['project_id']}/agent/run", {"prompt": arguments["prompt"]})
    raise RuntimeError(f"Unknown tool: {name}")


def response(message_id: Any, result: dict[str, Any] | None = None, error: dict[str, Any] | None = None) -> None:
    message: dict[str, Any] = {"jsonrpc": "2.0", "id": message_id}
    if error is not None:
        message["error"] = error
    else:
        message["result"] = result or {}
    sys.stdout.write(json.dumps(message, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def handle(request: dict[str, Any]) -> None:
    method = request.get("method")
    message_id = request.get("id")
    if method == "notifications/initialized":
        return
    if method == "initialize":
        response(message_id, {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "forge3d", "version": "0.1.0"}})
        return
    if method == "tools/list":
        response(message_id, {"tools": TOOLS})
        return
    if method == "tools/call":
        try:
            params = request.get("params", {})
            result = tool_call(params["name"], params.get("arguments", {}))
            response(message_id, {"content": [{"type": "text", "text": json.dumps(result)}]})
        except (KeyError, RuntimeError) as error:
            response(message_id, {"content": [{"type": "text", "text": str(error)}], "isError": True})
        return
    if message_id is not None:
        response(message_id, error={"code": -32601, "message": f"Method not found: {method}"})


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            handle(json.loads(line))
        except json.JSONDecodeError:
            response(None, error={"code": -32700, "message": "Invalid JSON"})


if __name__ == "__main__":
    main()
