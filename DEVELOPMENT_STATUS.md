# Forge3D development status

## Current milestone: Phase 6 surface systems (first vertical slice)

| Capability | Status | Evidence |
| --- | --- | --- |
| Authoritative project service | Implemented | FastAPI project store with revision checks |
| Component scene graph | Implemented | Persistent UUID components with parent validation |
| Primitive generation | Implemented | Cube, sphere, cylinder, cone and torus recipes |
| Interactive viewport | Implemented | Three.js renderer synchronized from backend state |
| Component transforms and locking | Implemented | Revision-aware API with lock enforcement |
| `.forge3d` persistence and reopen | Implemented | Atomic ZIP container, archive validation and editor open action |
| GLB export | Implemented | Isolated Blender worker plus structural validation |
| Ordered modifier stack | Implemented | Mirror, Array, Bevel and Solidify persist and export |
| Modifier editing and reordering | Implemented | Revision-aware API and editor controls |
| Undo and redo | Implemented | Bounded project snapshot history |
| Structured agent commands | Implemented | Discoverable, versioned REST command surface |
| Local construction planner | Implemented | Transactional sword and tower plans |
| MCP bridge | Implemented | Stdio MCP tools proxy validated local REST commands |
| Procedural object templates | Implemented | Deterministic sword and tower construction recipes |
| Reusable component library | Implemented | Persisted local component recipes with fresh component identities |
| Asset variants | Implemented | Standard, bronze and obsidian template materials |
| Character DNA | Implemented | Versioned humanoid identity and proportion record |
| Component character builder | Implemented | 21 independent anatomy, facial, hair and clothing components |
| Targeted facial edit | Implemented | Nose projection changes without unrelated rebuilds |
| PBR material library | Implemented | Built-in presets plus persistent user materials |
| PBR export | Implemented | Metallic, roughness, emission and clearcoat sent to Blender/glTF |
| Primitive UV readiness | Implemented | Deterministic primitive UV availability and surface report |
| Tauri desktop packaging | Not started | Editor is browser-hosted, Tauri shell follows |
| Advanced mesh operations | In progress | Core modifier workflow complete; selection tools and direct edits remain |
| AI/MCP workflow | In progress | Local planner, REST and MCP are ready; providers and visual inspection remain |

## Next milestone

Add texture import and safe local processing, then UV overlap analysis and texture baking while continuing remaining character work.

## Latest development report

- **Completed functionality:** API-owned scene projects; deterministic cube, sphere, cylinder, cone and torus components; PBR material base, metallic, roughness, emission and clearcoat; persistent material and asset libraries; selection and transform editing in the Three.js viewport; component locks and revision conflicts; atomic `.forge3d` save and verified reopen; ordered Mirror, Array, Bevel and Solidify stacks; undo/redo; discoverable structured command execution; a transactional local construction planner; a local stdio MCP bridge; deterministic object templates; Character DNA and component-based humanoid construction; isolated headless-Blender GLB export and binary-container validation.
- **Modified files:** root workspace configuration; `apps/editor`; `backend/forge3d`; `backend/tests`; and the required architecture, planning, protocol, format, decision, limitation and test documents.
- **Tests executed:** `pytest -q` (14 passed), `npm.cmd run lint` (passed), `npm.cmd run test:frontend` (1 passed), and `npm.cmd run build` (passed). A Phase 6 acceptance run applied the emissive Glowing Ember preset, verified UV readiness, saved its material recipe, and exported a validated 70,940-byte GLB with zero structural errors.
- **Known problems:** the editor bundle is 707 kB before gzip and Vite reports a chunk-size advisory. `npm audit` reports transitive dependency advisories; they have not been force-upgraded without review. Tauri packaging and Khronos Validator integration remain unimplemented.
- **Remaining work:** texture import/processing/baking, UV overlap analysis, expanded Character DNA, facial features, hair/clothing variation, organic refinement, provider adapters, render inspection, asset search/versioning, desktop packaging, autosave, full mesh persistence, loading through a native file-picker, WebSocket sync, richer validation, direct mesh editing, constraints and all later phases.
