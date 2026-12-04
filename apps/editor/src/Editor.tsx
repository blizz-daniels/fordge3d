import { useEffect, useMemo, useRef, useState } from 'react';
import { api, ApiError } from './api';
import { hexToRgba, rgbaToHex } from './colour';
import { Viewport } from './Viewport';
import type { AssetSummary, CharacterRecord, Component, MaterialSummary, Modifier, ModifierKind, PrimitiveKind, Project, Transform } from './types';

const tools: Array<{ kind: PrimitiveKind; label: string; glyph: string }> = [
  { kind: 'cube', label: 'Cube', glyph: '□' },
  { kind: 'uv_sphere', label: 'Sphere', glyph: '○' },
  { kind: 'cylinder', label: 'Cylinder', glyph: '▯' },
  { kind: 'cone', label: 'Cone', glyph: '△' },
  { kind: 'torus', label: 'Torus', glyph: '⊙' },
];

type Notice = { tone: 'success' | 'error' | 'info'; text: string } | null;

function componentLabel(kind: PrimitiveKind): string {
  return kind.replace('uv_', 'UV ').replace(/(^|_)([a-z])/g, (_, prefix: string, letter: string) => `${prefix}${letter.toUpperCase()}`);
}

function vectorsEqual(a: number[], b: number[]): boolean {
  return a.every((value, index) => value === b[index]);
}

export function Editor() {
  const [project, setProject] = useState<Project | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice>({ tone: 'info', text: 'Connecting to the local Forge3D service…' });
  const [busy, setBusy] = useState<string | null>(null);
  const [agentPrompt, setAgentPrompt] = useState('Create a fantasy sword');
  const [assets, setAssets] = useState<AssetSummary[]>([]);
  const [materials, setMaterials] = useState<MaterialSummary[]>([]);
  const [assetVariant, setAssetVariant] = useState<AssetSummary['variants'][number]>('standard');
  const created = useRef(false);

  useEffect(() => {
    if (created.current) return;
    created.current = true;
    api.createProject('Untitled Forge3D project')
      .then(({ project: createdProject }) => {
        setProject(createdProject);
        setNotice({ tone: 'success', text: 'New project ready. Add a primitive to begin.' });
      })
      .catch((error: unknown) => setNotice({ tone: 'error', text: messageFor(error) }));
    api.listAssets().then(({ assets: libraryAssets }) => setAssets(libraryAssets)).catch((error: unknown) => setNotice({ tone: 'error', text: messageFor(error) }));
    api.listMaterials().then(({ materials: libraryMaterials }) => setMaterials(libraryMaterials)).catch((error: unknown) => setNotice({ tone: 'error', text: messageFor(error) }));
  }, []);

  const selected = project && selectedId ? project.components[selectedId] ?? null : null;
  const componentCount = project ? Object.keys(project.components).length : 0;

  const addPrimitive = async (kind: PrimitiveKind) => {
    if (!project) return;
    setBusy(`add-${kind}`);
    try {
      const name = `${componentLabel(kind)} ${componentCount + 1}`;
      const result = await api.createPrimitive(project.id, kind, name);
      setProject(result.project);
      setSelectedId(result.component.id);
      setNotice({ tone: 'success', text: `${result.component.name} created as an independent component.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const updateSelected = async (changes: Partial<Component>, successText?: string) => {
    if (!project || !selected) return;
    setBusy('update');
    try {
      const result = await api.updateComponent(project.id, selected, changes);
      setProject(result.project);
      setSelectedId(result.component.id);
      if (successText) setNotice({ tone: 'success', text: successText });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const addModifier = async (kind: ModifierKind) => {
    if (!project || !selected) return;
    setBusy('modifier');
    try {
      const result = await api.addModifier(project.id, selected, kind);
      setProject(result.project);
      setNotice({ tone: 'success', text: `${modifierLabel(kind)} modifier added to ${selected.name}.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const updateModifier = async (modifier: Modifier, changes: Partial<Modifier>) => {
    if (!project || !selected) return;
    setBusy('modifier');
    try {
      const result = await api.updateModifier(project.id, selected, modifier, changes);
      setProject(result.project);
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const deleteModifier = async (modifier: Modifier) => {
    if (!project || !selected) return;
    setBusy('modifier');
    try {
      const result = await api.deleteModifier(project.id, selected, modifier);
      setProject(result.project);
      setNotice({ tone: 'success', text: `${modifierLabel(modifier.kind)} modifier removed.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const reorderModifier = async (modifier: Modifier, targetIndex: number) => {
    if (!project || !selected) return;
    setBusy('modifier');
    try {
      const result = await api.reorderModifier(project.id, selected, modifier, targetIndex);
      setProject(result.project);
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const travelHistory = async (direction: 'undo' | 'redo') => {
    if (!project) return;
    setBusy(direction);
    try {
      const result = direction === 'undo' ? await api.undo(project.id) : await api.redo(project.id);
      setProject(result.project);
      setNotice({ tone: 'success', text: direction === 'undo' ? 'Last project change undone.' : 'Project change restored.' });
    } catch (error) {
      setNotice({ tone: 'info', text: messageFor(error).replace(/^NOTHING_TO_(UNDO|REDO): /, '') });
    } finally {
      setBusy(null);
    }
  };

  const runAgent = async () => {
    if (!project || agentPrompt.trim().length < 3) return;
    setBusy('agent');
    setNotice({ tone: 'info', text: 'Generating a construction plan and executing it transactionally…' });
    try {
      const result = await api.runAgentPrompt(project.id, agentPrompt.trim());
      setProject(result.project);
      setNotice({ tone: 'success', text: `${result.plan.summary} Executed ${result.completed.length} modelling commands.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const instantiateAsset = async (asset: AssetSummary) => {
    if (!project) return;
    setBusy('asset');
    try {
      const variant = asset.variants.includes(assetVariant) ? assetVariant : 'standard';
      const result = await api.instantiateAsset(project.id, asset.id, variant);
      setProject(result.project);
      setSelectedId(result.created_component_ids[0] ?? null);
      setNotice({ tone: 'success', text: `${asset.name} instantiated as ${result.created_component_ids.length} editable component${result.created_component_ids.length === 1 ? '' : 's'}.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const saveSelectedAsAsset = async () => {
    if (!project || !selected) return;
    const name = window.prompt('Name this reusable component asset:', `${selected.name} asset`);
    if (!name?.trim()) return;
    setBusy('asset');
    try {
      const result = await api.saveComponentAsset(project.id, selected.id, name.trim());
      setAssets((current) => [...current, result.asset]);
      setNotice({ tone: 'success', text: `${result.asset.name} saved to the local asset library.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const createCharacter = async () => {
    if (!project) return;
    setBusy('character');
    try {
      const result = await api.createCharacter(project.id, `Humanoid ${Object.keys(project.characters).length + 1}`);
      setProject(result.project);
      setSelectedId(result.character.feature_components.head ?? null);
      setNotice({ tone: 'success', text: `${result.character.name} created with ${Object.keys(result.character.feature_components).length} editable anatomy, facial, hair and clothing components.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const updateCharacterNose = async (character: CharacterRecord, projection: number) => {
    if (!project || !Number.isFinite(projection)) return;
    setBusy('character');
    try {
      const result = await api.updateCharacterNose(project.id, character.id, projection);
      setProject(result.project);
      setSelectedId(result.component.id);
      setNotice({ tone: 'success', text: `Updated ${character.name}'s nose without rebuilding unrelated components.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const applyMaterial = async (materialId: string) => {
    if (!project || !selected || !materialId) return;
    setBusy('material');
    try {
      const result = await api.applyMaterial(project.id, selected.id, materialId);
      setProject(result.project);
      setNotice({ tone: 'success', text: 'PBR material applied to the selected component.' });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const saveSelectedMaterial = async () => {
    if (!project || !selected) return;
    const name = window.prompt('Name this reusable PBR material:', `${selected.name} material`);
    if (!name?.trim()) return;
    setBusy('material');
    try {
      const result = await api.saveComponentMaterial(project.id, selected.id, name.trim());
      setMaterials((current) => [...current, result.material]);
      setNotice({ tone: 'success', text: `${result.material.name} saved to the material library.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const save = async () => {
    if (!project) return;
    setBusy('save');
    try {
      const result = await api.saveProject(project.id);
      setProject(result.project);
      setNotice({ tone: 'success', text: `Saved native project: ${result.file_path}` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const open = async () => {
    const archivePath = window.prompt('Enter the local path to a .forge3d project archive.');
    if (!archivePath) return;
    setBusy('open');
    try {
      const result = await api.openProject(archivePath);
      setProject(result.project);
      setSelectedId(null);
      setNotice({ tone: 'success', text: `Opened ${result.project.name} with ${Object.keys(result.project.components).length} components.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const exportGlb = async () => {
    if (!project) return;
    setBusy('export');
    setNotice({ tone: 'info', text: 'Building the GLB with an isolated Blender worker…' });
    try {
      const result = await api.exportGlb(project.id);
      setNotice({
        tone: 'success',
        text: `GLB validated (${result.validation.bytes.toLocaleString()} bytes; ${result.validation.errors} errors).`,
      });
      window.open(result.download_url, '_blank', 'noopener,noreferrer');
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  const remove = async () => {
    if (!project || !selected || !window.confirm(`Delete ${selected.name}?`)) return;
    setBusy('delete');
    try {
      const result = await api.deleteComponent(project.id, selected);
      setProject(result.project);
      setSelectedId(null);
      setNotice({ tone: 'success', text: `Deleted ${result.deleted.length} component${result.deleted.length === 1 ? '' : 's'}.` });
    } catch (error) {
      setNotice({ tone: 'error', text: messageFor(error) });
    } finally {
      setBusy(null);
    }
  };

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand" aria-label="Forge3D">
          <span className="brand-mark">F</span>
          <span>FORGE<span>3D</span></span>
        </div>
        <div className="project-title">
          <span className="status-dot" />
          <span>{project?.name ?? 'Starting local project…'}</span>
          {project && <small>revision {project.revision}</small>}
        </div>
        <div className="topbar-actions">
          <button onClick={() => travelHistory('undo')} disabled={!project || busy !== null}>Undo</button>
          <button onClick={() => travelHistory('redo')} disabled={!project || busy !== null}>Redo</button>
          <button onClick={open} disabled={busy !== null}>Open archive</button>
          <button onClick={save} disabled={!project || busy !== null}>Save project</button>
          <button className="accent" onClick={exportGlb} disabled={!project || busy !== null}>
            {busy === 'export' ? 'Exporting…' : 'Export GLB'}
          </button>
        </div>
      </header>

      <section className="workspace">
        <aside className="sidebar scene-panel">
          <PanelTitle title="Scene" detail={`${componentCount} components`} />
          <div className="scene-tree">
            {project ? <SceneTree project={project} selectedId={selectedId} onSelect={setSelectedId} /> : <p className="empty">Creating project…</p>}
          </div>
          <CharacterPanel characters={Object.values(project?.characters ?? {})} disabled={!project || busy !== null} onNoseChange={updateCharacterNose} />
          <AssetLibraryPanel assets={assets} variant={assetVariant} disabled={!project || busy !== null} onVariant={setAssetVariant} onInstantiate={instantiateAsset} />
          <div className="scene-footer">
            <span>Y-up · metres · local-first</span>
          </div>
        </aside>

        <section className="center-stage">
          <div className="tool-strip" aria-label="Primitive tools">
            {tools.map((tool) => (
              <button key={tool.kind} className="tool-button" disabled={!project || busy !== null} onClick={() => addPrimitive(tool.kind)} title={`Create ${tool.label}`}>
                <span aria-hidden="true">{tool.glyph}</span>{tool.label}
              </button>
            ))}
            <button className="tool-button character-tool" disabled={!project || busy !== null} onClick={createCharacter} title="Create stylized humanoid from Character DNA"><span aria-hidden="true">♙</span>Humanoid</button>
          </div>
          <Viewport project={project} selectedId={selectedId} onSelect={setSelectedId} />
          <div className="viewport-badge">Orbit: drag · Select: click geometry · Canonical Y-up</div>
          <form className="agent-console" onSubmit={(event) => { event.preventDefault(); runAgent(); }}>
            <span className="agent-label">AI construction</span>
            <input value={agentPrompt} disabled={!project || busy !== null} onChange={(event) => setAgentPrompt(event.currentTarget.value)} placeholder="Create a fantasy sword or modular tower" aria-label="AI construction prompt" />
            <button type="submit" disabled={!project || busy !== null}>{busy === 'agent' ? 'Building…' : 'Build'}</button>
          </form>
          {notice && <div className={`notice ${notice.tone}`}>{notice.text}</div>}
        </section>

        <aside className="sidebar inspector-panel">
          <PanelTitle title="Inspector" detail={selected ? selected.semantic_type : 'No selection'} />
          {selected ? (
            <Inspector
              key={`${selected.id}:${selected.revision}`}
              component={selected}
              busy={busy !== null}
              onUpdate={updateSelected}
              onDelete={remove}
              onAddModifier={addModifier}
              onUpdateModifier={updateModifier}
              onDeleteModifier={deleteModifier}
              onReorderModifier={reorderModifier}
              onSaveAsset={saveSelectedAsAsset}
              materials={materials}
              onApplyMaterial={applyMaterial}
              onSaveMaterial={saveSelectedMaterial}
            />
          ) : (
            <div className="empty inspector-empty">Select a component in the viewport or scene tree to edit its authoritative transform and material.</div>
          )}
        </aside>
      </section>
    </main>
  );
}

function PanelTitle({ title, detail }: { title: string; detail: string }) {
  return <div className="panel-title"><strong>{title}</strong><small>{detail}</small></div>;
}

function SceneTree({ project, selectedId, onSelect }: { project: Project; selectedId: string | null; onSelect: (id: string) => void }) {
  const roots = useMemo(() => Object.values(project.components).filter((component) => !component.parent_id), [project]);
  if (!roots.length) return <p className="empty">Nothing here yet. Create a primitive from the toolbar.</p>;
  const renderNode = (component: Component, depth = 0): React.ReactNode => (
    <div key={component.id}>
      <button
        className={`tree-node ${selectedId === component.id ? 'selected' : ''}`}
        style={{ paddingLeft: `${14 + depth * 14}px` }}
        onClick={() => onSelect(component.id)}
      >
        <span className="node-shape">{component.primitive.kind === 'uv_sphere' ? '○' : component.primitive.kind === 'cube' ? '□' : '◇'}</span>
        <span className="tree-name">{component.name}</span>
        {component.locked && <span title="Locked">⌁</span>}
      </button>
      {component.children_ids.map((childId) => renderNode(project.components[childId], depth + 1))}
    </div>
  );
  return <>{roots.map((component) => renderNode(component))}</>;
}

function AssetLibraryPanel({ assets, variant, disabled, onVariant, onInstantiate }: { assets: AssetSummary[]; variant: AssetSummary['variants'][number]; disabled: boolean; onVariant: (variant: AssetSummary['variants'][number]) => void; onInstantiate: (asset: AssetSummary) => Promise<void> }) {
  return <section className="asset-library"><div className="asset-library-title"><strong>Asset library</strong><select aria-label="Template variant" value={variant} disabled={disabled} onChange={(event) => onVariant(event.currentTarget.value as AssetSummary['variants'][number])}><option value="standard">Standard</option><option value="bronze">Bronze</option><option value="obsidian">Obsidian</option></select></div><div className="asset-list">{assets.map((asset) => <button key={asset.id} disabled={disabled} onClick={() => onInstantiate(asset)} title={asset.description}><span>{asset.type === 'template' ? '◈' : '◇'}</span><span>{asset.name}</span></button>)}</div></section>;
}

function CharacterPanel({ characters, disabled, onNoseChange }: { characters: CharacterRecord[]; disabled: boolean; onNoseChange: (character: CharacterRecord, projection: number) => Promise<void> }) {
  if (!characters.length) return null;
  return <section className="character-panel"><strong>Characters</strong>{characters.map((character) => <label key={character.id}><span>{character.name} · nose</span><input type="range" min="0.02" max="0.25" step="0.01" defaultValue={character.dna.nose_projection} disabled={disabled} onChange={(event) => onNoseChange(character, Number(event.currentTarget.value))} /></label>)}</section>;
}

function Inspector({ component, busy, onUpdate, onDelete, onAddModifier, onUpdateModifier, onDeleteModifier, onReorderModifier, onSaveAsset, materials, onApplyMaterial, onSaveMaterial }: {
  component: Component;
  busy: boolean;
  onUpdate: (change: Partial<Component>, success?: string) => Promise<void>;
  onDelete: () => Promise<void>;
  onAddModifier: (kind: ModifierKind) => Promise<void>;
  onUpdateModifier: (modifier: Modifier, changes: Partial<Modifier>) => Promise<void>;
  onDeleteModifier: (modifier: Modifier) => Promise<void>;
  onReorderModifier: (modifier: Modifier, targetIndex: number) => Promise<void>;
  onSaveAsset: () => Promise<void>;
  materials: MaterialSummary[];
  onApplyMaterial: (materialId: string) => Promise<void>;
  onSaveMaterial: () => Promise<void>;
}) {
  const applyVector = (field: keyof Transform, index: number, raw: string) => {
    const value = Number(raw);
    if (!Number.isFinite(value)) return;
    const vector = [...component.transform[field]] as [number, number, number];
    vector[index] = value;
    if (!vectorsEqual(vector, component.transform[field])) onUpdate({ transform: { ...component.transform, [field]: vector } });
  };
  const setColour = (hex: string) => onUpdate({ material: { ...component.material, base_color: hexToRgba(hex, component.material.base_color[3]) } });
  return <div className="inspector-content">
    <label className="field-label">Name
      <input defaultValue={component.name} disabled={busy || component.locked} onBlur={(event) => event.currentTarget.value.trim() && event.currentTarget.value !== component.name && onUpdate({ name: event.currentTarget.value.trim() })} />
    </label>
    <div className="chip-row"><span className="chip">{componentLabel(component.primitive.kind)}</span><span className="chip">r{component.revision}</span></div>
    <TransformSection title="Position" field="position" values={component.transform.position} disabled={busy || component.locked} onChange={applyVector} />
    <TransformSection title="Rotation °" field="rotation_degrees" values={component.transform.rotation_degrees} disabled={busy || component.locked} onChange={applyVector} />
    <TransformSection title="Scale" field="scale" values={component.transform.scale} disabled={busy || component.locked} onChange={applyVector} />
    <section className="inspector-section">
      <h3>Surface</h3>
      <div className="material-row"><input aria-label="Base colour" type="color" value={rgbaToHex(component.material.base_color)} disabled={busy || component.locked} onChange={(event) => setColour(event.currentTarget.value)} /><span>Base colour</span></div>
      <Range label="Metallic" value={component.material.metallic} disabled={busy || component.locked} onChange={(metallic) => onUpdate({ material: { ...component.material, metallic } })} />
      <Range label="Roughness" value={component.material.roughness} disabled={busy || component.locked} onChange={(roughness) => onUpdate({ material: { ...component.material, roughness } })} />
      <Range label="Emission" value={component.material.emissive_strength / 20} disabled={busy || component.locked} onChange={(value) => onUpdate({ material: { ...component.material, emissive_strength: value * 20 } })} />
      <Range label="Clearcoat" value={component.material.clearcoat} disabled={busy || component.locked} onChange={(clearcoat) => onUpdate({ material: { ...component.material, clearcoat } })} />
      <div className="material-library-actions"><select aria-label="PBR material preset" disabled={busy || component.locked} defaultValue="" onChange={(event) => { if (event.currentTarget.value) onApplyMaterial(event.currentTarget.value); event.currentTarget.value = ''; }}><option value="">Apply PBR material…</option>{materials.map((material) => <option key={material.id} value={material.id}>{material.name}</option>)}</select><button disabled={busy || component.locked} onClick={onSaveMaterial}>Save material</button></div>
    </section>
    <ModifierStack
      modifiers={component.modifiers}
      disabled={busy || component.locked}
      onAdd={onAddModifier}
      onUpdate={onUpdateModifier}
      onDelete={onDeleteModifier}
      onReorder={onReorderModifier}
    />
    <div className="inspector-actions">
      <button onClick={() => onUpdate({ locked: !component.locked }, component.locked ? 'Component unlocked.' : 'Component locked against edits.')} disabled={busy}>{component.locked ? 'Unlock component' : 'Lock component'}</button>
      <button onClick={onSaveAsset} disabled={busy}>Save asset</button>
      <button className="danger" onClick={onDelete} disabled={busy || component.locked}>Delete</button>
    </div>
  </div>;
}

function ModifierStack({ modifiers, disabled, onAdd, onUpdate, onDelete, onReorder }: {
  modifiers: Modifier[];
  disabled: boolean;
  onAdd: (kind: ModifierKind) => Promise<void>;
  onUpdate: (modifier: Modifier, changes: Partial<Modifier>) => Promise<void>;
  onDelete: (modifier: Modifier) => Promise<void>;
  onReorder: (modifier: Modifier, targetIndex: number) => Promise<void>;
}) {
  return <section className="inspector-section modifier-section">
    <h3>Modifier stack</h3>
    <div className="modifier-add-row">
      {(['mirror', 'array', 'bevel', 'solidify'] as ModifierKind[]).map((kind) => <button key={kind} disabled={disabled} onClick={() => onAdd(kind)}>+ {modifierLabel(kind)}</button>)}
    </div>
    {modifiers.length === 0 && <p className="modifier-empty">No non-destructive operations.</p>}
    {modifiers.map((modifier, index) => <div className="modifier-card" key={modifier.id}>
      <div className="modifier-heading"><strong>{index + 1}. {modifierLabel(modifier.kind)}</strong><label><input type="checkbox" checked={modifier.enabled} disabled={disabled} onChange={(event) => onUpdate(modifier, { enabled: event.currentTarget.checked })} />On</label></div>
      {modifier.kind === 'mirror' && <label className="select-row">Axis<select value={modifier.axis} disabled={disabled} onChange={(event) => onUpdate(modifier, { axis: event.currentTarget.value as Modifier['axis'] })}><option value="x">X</option><option value="y">Y</option><option value="z">Z</option></select></label>}
      {modifier.kind === 'array' && <><label className="number-row">Count<input type="number" min="2" max="128" defaultValue={modifier.count} disabled={disabled} onBlur={(event) => { const count = Number(event.currentTarget.value); if (Number.isInteger(count) && count !== modifier.count) onUpdate(modifier, { count }); }} /></label><div className="mini-vector">{modifier.offset.map((value, axis) => <input aria-label={`Array offset ${['X', 'Y', 'Z'][axis]}`} key={axis} type="number" step="0.05" defaultValue={value} disabled={disabled} onBlur={(event) => { const next = [...modifier.offset] as [number, number, number]; next[axis] = Number(event.currentTarget.value); if (Number.isFinite(next[axis])) onUpdate(modifier, { offset: next }); }} />)}</div></>}
      {modifier.kind === 'bevel' && <><label className="number-row">Width<input type="number" min="0.001" step="0.01" defaultValue={modifier.width} disabled={disabled} onBlur={(event) => { const width = Number(event.currentTarget.value); if (width > 0 && width !== modifier.width) onUpdate(modifier, { width }); }} /></label><label className="number-row">Segments<input type="number" min="1" max="16" defaultValue={modifier.segments} disabled={disabled} onBlur={(event) => { const segments = Number(event.currentTarget.value); if (Number.isInteger(segments) && segments !== modifier.segments) onUpdate(modifier, { segments }); }} /></label></>}
      {modifier.kind === 'solidify' && <label className="number-row">Thickness<input type="number" min="0.001" step="0.01" defaultValue={modifier.thickness} disabled={disabled} onBlur={(event) => { const thickness = Number(event.currentTarget.value); if (thickness > 0 && thickness !== modifier.thickness) onUpdate(modifier, { thickness }); }} /></label>}
      <div className="modifier-actions"><button disabled={disabled || index === 0} onClick={() => onReorder(modifier, index - 1)}>↑</button><button disabled={disabled || index === modifiers.length - 1} onClick={() => onReorder(modifier, index + 1)}>↓</button><button disabled={disabled} onClick={() => onDelete(modifier)}>Remove</button></div>
    </div>)}
  </section>;
}

function TransformSection({ title, field, values, disabled, onChange }: { title: string; field: keyof Transform; values: [number, number, number]; disabled: boolean; onChange: (field: keyof Transform, index: number, raw: string) => void }) {
  return <section className="inspector-section"><h3>{title}</h3><div className="vector-inputs">{values.map((value, index) => <label key={index}><span>{['X', 'Y', 'Z'][index]}</span><input type="number" step="0.05" defaultValue={value} disabled={disabled} onBlur={(event) => onChange(field, index, event.currentTarget.value)} /></label>)}</div></section>;
}

function Range({ label, value, disabled, onChange }: { label: string; value: number; disabled: boolean; onChange: (value: number) => void }) {
  return <label className="range-row"><span>{label}</span><input type="range" min="0" max="1" step="0.05" value={value} disabled={disabled} onChange={(event) => onChange(Number(event.currentTarget.value))} /><output>{value.toFixed(2)}</output></label>;
}

function messageFor(error: unknown): string {
  return error instanceof ApiError ? `${error.code}: ${error.message}` : error instanceof Error ? error.message : 'Unexpected error';
}

function modifierLabel(kind: ModifierKind): string {
  return kind[0].toUpperCase() + kind.slice(1);
}
