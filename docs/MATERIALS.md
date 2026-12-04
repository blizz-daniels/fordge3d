# PBR materials and primitive UVs

Forge3D materials use a PBR subset that maps directly to Blender and glTF export:

- Base colour
- Metallic
- Roughness
- Emissive colour and strength
- Clearcoat and clearcoat roughness

The material library contains Polished Bronze, Obsidian, Glowing Ember and Woven Cloth presets. Any selected component material can be saved as a persistent local material recipe and applied later to another editable component.

Supported generated primitives include deterministic UV coordinates. The surface report endpoint reports UV availability, estimated triangles and active PBR values. It intentionally labels UV overlap analysis as unavailable until mesh-level UV inspection is implemented.

Texture import, image processing and baking are not yet present. Material recipes currently remain parameter-based rather than referencing texture files.
