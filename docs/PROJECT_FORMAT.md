# `.forge3d` project format

The Phase 1 format is a ZIP-compatible archive written atomically. It contains:

```text
manifest.json  # format version and project identity
scene.json     # components, hierarchy, recipes, transforms and revisions
```

The project service validates member paths before extraction and does not store credentials. Future versions will add geometry, texture, recipe, rig and revision directories without changing stable component identifiers.
