# Test report

Run after dependencies are installed:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd run test:frontend
npm.cmd run build
```

The backend tests cover coordinate conversion, graph invariants, revision conflicts, lock enforcement and native-project archive round trips. The frontend build validates type-checking and bundle production.

## Latest run

- `pytest -q`: **14 passed**.
- `npm.cmd run lint`: **passed**.
- `npm.cmd run test:frontend`: **1 passed**.
- `npm.cmd run build`: **passed**.
- Phase 2 end-to-end API check: created Array and Bevel modifiers, verified undo/redo, exported the evaluated scene through Blender 5.0.1, and structurally validated the resulting 41,636-byte GLB with zero errors.
- Phase 3 end-to-end API check: discovered five safe commands, planned and executed a four-command sword construction run, then exported a structurally valid 82,448-byte GLB with zero errors. The local MCP bridge completed `initialize` and `tools/list` protocol calls.
- Phase 4 end-to-end API check: instantiated a bronze sword template, saved its blade as a reusable component recipe, instantiated that recipe independently, and exported a structurally valid 84,308-byte GLB with zero errors.
- Phase 5 end-to-end API check: created a 21-component stylized humanoid, changed only nose projection from 0.08 to 0.16 while preserving the head revision, and exported a structurally valid 470,700-byte GLB with zero errors.
- Phase 6 end-to-end API check: applied the Glowing Ember PBR preset, confirmed primitive UV readiness and a 960-triangle estimate, saved the material recipe, and exported a structurally valid 70,940-byte GLB with zero errors.

The production Vite build emits a chunk-size advisory for the Three.js bundle; it is an optimization item rather than a test failure.
