# Known limitations

- The Tauri shell has not been packaged yet; use the local Vite editor.
- Only five deterministic primitives are currently exposed: cube, UV sphere, cylinder, cone and torus. The implemented modifiers are Mirror, Array, Bevel and Solidify.
- Export validation is structural (GLB header, length and JSON chunk); Khronos Validator integration is scheduled once its local tool is bundled.
- The UI uses polling after mutations rather than a WebSocket scene event stream.
- Component hierarchy exists in the project model; the current UI creates root-level components only.
- Direct mesh editing, Boolean operations, texture workflows, rigging and animation are not implemented. The Phase 2 modifier stack is implemented, but its viewport preview is intentionally lightweight; Blender is the authoritative geometry evaluator for export.
- The agent/MCP foundation is implemented, but the local planner intentionally supports only sword and tower prompts. No remote provider or API key has been configured, so open-ended natural-language modelling, visual self-correction and multimodal inspection remain unavailable.
- The asset library currently has deterministic sword/tower templates and local component recipes only. It has no asset search, tags, version history, group recipes or remote library synchronization yet.
- The character builder is a stylized parametric component template. It does not yet produce an anatomically refined unified body, advanced facial topology, strand/card hair, fitted garments, rigs, skin weights or animations.
- PBR materials are parameter-based. Texture files, normal/occlusion maps, safe image import, UV overlap analysis and texture baking remain unimplemented.
