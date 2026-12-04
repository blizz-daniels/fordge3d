# Implementation plan

1. **Functional foundation — in progress.** Project API, primitives, editable scene graph, viewport, persistence and validated GLB export are implemented. Tauri packaging, autosave and richer validation remain.
2. **Geometry toolkit — in progress.** Ordered Mirror, Array, Bevel and Solidify stacks plus undo/redo are implemented. Next: profile extrusion, attachments, constraints and direct mesh selection/editing.
3. **AI infrastructure — in progress.** Versioned command discovery, validated execution, transactional construction plans, REST access and a local MCP bridge are implemented. Next: provider adapters, persisted execution history and rendered inspection.
4. **Reusable assets — in progress.** Sword and tower templates, material variants, object assembly and a persistent component recipe library are implemented. Next: search, tags, versions, groups and additional parametric templates.
5. **Characters — in progress.** Versioned Character DNA, a stylized humanoid template, independent anatomy/face/hair/clothing components and targeted nose edits are implemented. Next: fuller facial construction, body-proportion editing, hair variants, clothing recipes and organic refinement.
6. **Surface systems — in progress.** PBR material presets, persistent materials, primitive UV readiness and Blender/glTF PBR export are implemented. Next: safe texture import, texture processing, UV overlap diagnostics and baking.

Each milestone is accepted through executable tests rather than UI presence alone.
