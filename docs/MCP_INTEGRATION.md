# MCP integration

Forge3D exposes a dependency-free stdio Model Context Protocol bridge. Keep the local API running, set the MCP client's working directory to `C:\laragon\www\fordge3d\backend`, then configure it to launch:

```powershell
C:\laragon\www\fordge3d\.venv\Scripts\python.exe -m forge3d.mcp.server
```

The bridge uses `http://127.0.0.1:8000` by default; set `FORGE3D_API_URL` only when the local API listens elsewhere.

Available tools:

- `forge3d_list_capabilities`
- `forge3d_execute_command`
- `forge3d_run_construction_plan`

The bridge forwards only structured, validated Forge3D commands. It does not expose Python execution, arbitrary file access or arbitrary subprocess execution.
