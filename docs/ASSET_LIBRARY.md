# Asset library and procedural recipes

Forge3D provides two deterministic built-in templates:

- **Fantasy Sword** — blade, guard, grip and pommel.
- **Modular Tower** — separate base and roof.

Templates are recipes, not downloaded models. Instantiation creates new, independently editable project components and supports `standard`, `bronze`, and `obsidian` material variants.

Select any component in the editor and choose **Save asset** to persist its primitive, transform, material and non-destructive modifier stack to the local library. Re-instantiating that entry creates a fresh component with a new stable Forge3D UUID; editing either copy never mutates the other.

The persistent library is stored under the local Forge3D data directory as `asset-library.json`. It stores only recipe data and no API credentials.
