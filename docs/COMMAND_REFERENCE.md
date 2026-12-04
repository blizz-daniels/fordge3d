# Command reference (Phase 1)

The REST API is the command surface in this vertical slice.

- `POST /api/projects` — creates a project.
- `POST /api/projects/open` — opens a verified native archive by local path.
- `GET /api/projects/{project_id}` — retrieves authoritative state.
- `POST /api/projects/{project_id}/components` — adds an editable primitive component.
- `PATCH /api/projects/{project_id}/components/{component_id}` — changes its name, transform, material or lock state; requires `expected_revision`.
- `DELETE /api/projects/{project_id}/components/{component_id}` — deletes a component and its descendants; requires `expected_revision`.
- `POST /api/projects/{project_id}/components/{component_id}/modifiers` — appends a Mirror, Array, Bevel or Solidify operation.
- `PATCH`, `DELETE`, and `POST …/reorder` beneath a modifier route — edit, remove or reposition one modifier; each requires the component revision.
- `POST /api/projects/{project_id}/undo` and `/redo` — restore the prior or subsequent project snapshot.
- `GET /api/capabilities` — discover externally callable, versioned modelling commands.
- `POST /api/projects/{project_id}/commands` — execute one validated agent command.
- `POST /api/projects/{project_id}/agent/plan` — create a supported local construction plan.
- `POST /api/projects/{project_id}/agent/run` — execute a prompt-derived or supplied structured plan transactionally.
- `GET /api/assets` — list procedural templates and saved local component recipes.
- `POST /api/projects/{project_id}/assets/{asset_id}/instantiate` — instantiate an asset as fresh editable project components.
- `POST /api/projects/{project_id}/components/{component_id}/assets` — save a selected component recipe to the local asset library.
- `POST /api/projects/{project_id}/characters` — create a component-based stylized humanoid from Character DNA.
- `PATCH /api/projects/{project_id}/characters/{character_id}/features/nose` — adjust nose projection without regenerating unrelated character features.
- `GET /api/materials` — list built-in and saved PBR material recipes.
- `POST /api/projects/{project_id}/components/{component_id}/materials/{material_id}/apply` — copy a PBR material onto one component.
- `POST /api/projects/{project_id}/components/{component_id}/materials` — save the component's PBR material to the local library.
- `GET /api/projects/{project_id}/components/{component_id}/surface-report` — retrieve primitive UV readiness, triangle estimate and PBR values.
- `POST /api/projects/{project_id}/save` — writes a native `.forge3d` archive.
- `POST /api/projects/{project_id}/export/glb` — runs Blender against a snapshot and validates the result.

All failures use a structured error envelope with a stable code and optional component ID.
