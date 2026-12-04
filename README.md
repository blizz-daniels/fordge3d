# Forge3D

Forge3D is a local-first, programmable 3D asset construction environment. This repository delivers the Phase 1 vertical slice and the first Phase 2 geometry-toolkit increment: an authoritative Python project service, a Three.js editor, editable primitive components, non-destructive modifier stacks, archive persistence and real Blender-powered GLB export.

## Prerequisites

- Python 3.13 (the included Laragon installation is supported)
- Blender 5.0 or later
- Node.js 22 or later

## Run locally

```powershell
C:\laragon\bin\python\python-3.13\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn forge3d.api.main:app --app-dir backend --reload --port 8000
npm.cmd install
npm.cmd run dev
```

Open the address printed by Vite. The editor starts a new project, lets you create, select, transform, lock and delete independent components, then save a `.forge3d` project or export the assembled scene to a GLB file.

Use **Open archive** to reopen a saved project by its local `.forge3d` path.

Set `FORGE3D_BLENDER_PATH` when Blender is not installed at its default Windows location.

## Current scope

Components support ordered Mirror, Array, Bevel and Solidify operations. Modifier stacks are independently editable, can be reordered or disabled, are undoable, persist in native projects and are evaluated by Blender during export. Advanced topology editing, booleans, rigging, materials/textures beyond base PBR colours, and provider-backed AI interpretation remain out of scope. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) and [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

The Phase 3 foundation now exposes safe structured modelling commands through REST and the local MCP bridge. The editor's **AI construction** console executes built-in, transactional sword and tower construction plans; provider-backed open-ended planning is the next increment. Phase 4 adds a persistent local asset library for sword/tower recipes and user-saved component recipes; see [Asset library](docs/ASSET_LIBRARY.md).

Phase 5 adds a parametric stylized humanoid template driven by [Character DNA](docs/CHARACTER_DNA.md). Use **Humanoid** in the primitive toolbar, then adjust the created character's nose control in the left panel; the nose changes independently from the head and every other feature.

Phase 6 adds reusable PBR material presets and per-component surface controls. Apply a material from the **Surface** inspector, save a customized material, and export its metallic, roughness, emissive and clearcoat properties; see [PBR materials](docs/MATERIALS.md).
