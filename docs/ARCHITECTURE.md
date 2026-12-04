# Architecture

Forge3D has a strict authority boundary: the FastAPI service owns project state; the React viewport is a synchronized projection and never the source of geometry state.

```text
React + Three.js editor -> HTTP API -> ProjectStore -> .forge3d archive / workspace
                                        |
                                        +-> BlenderWorker -> isolated GLB export
```

The canonical Forge3D space is right-handed, Y-up, and measured in metres. The viewport uses that native convention. The Blender worker applies an explicit `(x, y, z) -> (x, z, -y)` basis conversion and conjugates rotations through that basis before exporting.

The current project state stores stable component UUIDs, semantic types, hierarchy, primitive recipes, transforms, material base colours, ordered modifier stacks, locks and revisions. The Blender worker receives only a serialized snapshot; it has no permanent Blender object identifiers in Forge3D state. Blender's evaluated export path applies enabled modifiers to an isolated snapshot, never to the source project.

The asset library is a separate local recipe store. Template instantiation replays a deterministic structured plan. Saved component assets recreate component recipes with new IDs, so variants never share mutable scene identity or geometry state.

Character DNA is persisted inside a character record in the authoritative project state. The record maps semantic anatomy keys to components. Character construction is transactional: failures restore the pre-build scene. Feature-specific updates resolve the semantic key and change only that component recipe before revising the matching DNA value.

The material library is a separate persistent recipe store, like the asset library. Components retain an authoritative PBR material value; applying a preset copies those values into the component so later preset edits cannot silently mutate existing scene assets. The Blender worker maps the values into its Principled BSDF before isolated export.
