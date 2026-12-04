# Architectural decisions

- **Authoritative backend:** geometry recipes and scene state live in the Python service, avoiding divergent frontend state.
- **Recipe-first primitives:** Phase 1 primitives persist deterministic parameters; Blender recreates real mesh geometry only for an isolated export snapshot.
- **Blender isolation:** each export runs in a new headless Blender process, which contains crashes and prevents stale object state.
- **Tauri staged:** the first validated vertical slice runs as a local web editor so its backend and export lifecycle are testable before packaging.
- **Modifier persistence:** modifiers are stored as provider-neutral Forge3D recipes. Blender translates them at export; Blender modifier identifiers never leak into project state.
