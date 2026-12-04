import type { AgentPlan, AssetSummary, CharacterDNA, CharacterRecord, CharacterRig, Component, MaterialSummary, Modifier, ModifierKind, PrimitiveKind, Project } from './types';

export class ApiError extends Error {
  constructor(message: string, public readonly code = 'REQUEST_FAILED') {
    super(message);
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options?.headers },
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new ApiError(result?.error?.message ?? `Request failed (${response.status})`, result?.error?.code);
  }
  return result as T;
}

export const api = {
  createProject(name: string) {
    return request<{ project: Project }>('/api/projects', { method: 'POST', body: JSON.stringify({ name }) });
  },
  openProject(archivePath: string) {
    return request<{ project: Project }>('/api/projects/open', { method: 'POST', body: JSON.stringify({ archive_path: archivePath }) });
  },
  createPrimitive(projectId: string, kind: PrimitiveKind, name: string) {
    return request<{ component: Component; project: Project }>(`/api/projects/${projectId}/components`, {
      method: 'POST',
      body: JSON.stringify({ name, primitive: defaultRecipe(kind) }),
    });
  },
  updateComponent(projectId: string, component: Component, changes: Partial<Component>) {
    return request<{ component: Component; project: Project }>(`/api/projects/${projectId}/components/${component.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ expected_revision: component.revision, ...changes }),
    });
  },
  deleteComponent(projectId: string, component: Component) {
    return request<{ deleted: string[]; project: Project }>(`/api/projects/${projectId}/components/${component.id}`, {
      method: 'DELETE',
      body: JSON.stringify({ expected_revision: component.revision }),
    });
  },
  addModifier(projectId: string, component: Component, kind: ModifierKind) {
    return request<{ component: Component; project: Project }>(`/api/projects/${projectId}/components/${component.id}/modifiers`, {
      method: 'POST',
      body: JSON.stringify({ expected_revision: component.revision, kind }),
    });
  },
  updateModifier(projectId: string, component: Component, modifier: Modifier, changes: Partial<Modifier>) {
    return request<{ component: Component; project: Project }>(`/api/projects/${projectId}/components/${component.id}/modifiers/${modifier.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ expected_revision: component.revision, ...changes }),
    });
  },
  deleteModifier(projectId: string, component: Component, modifier: Modifier) {
    return request<{ component: Component; project: Project }>(`/api/projects/${projectId}/components/${component.id}/modifiers/${modifier.id}`, {
      method: 'DELETE',
      body: JSON.stringify({ expected_revision: component.revision }),
    });
  },
  reorderModifier(projectId: string, component: Component, modifier: Modifier, targetIndex: number) {
    return request<{ component: Component; project: Project }>(`/api/projects/${projectId}/components/${component.id}/modifiers/${modifier.id}/reorder`, {
      method: 'POST',
      body: JSON.stringify({ expected_revision: component.revision, target_index: targetIndex }),
    });
  },
  undo(projectId: string) {
    return request<{ project: Project }>(`/api/projects/${projectId}/undo`, { method: 'POST' });
  },
  redo(projectId: string) {
    return request<{ project: Project }>(`/api/projects/${projectId}/redo`, { method: 'POST' });
  },
  runAgentPrompt(projectId: string, prompt: string) {
    return request<{ plan: AgentPlan; completed: Array<{ name: string }>; project: Project }>(`/api/projects/${projectId}/agent/run`, {
      method: 'POST',
      body: JSON.stringify({ prompt }),
    });
  },
  listAssets() {
    return request<{ assets: AssetSummary[] }>('/api/assets');
  },
  instantiateAsset(projectId: string, assetId: string, variant: AssetSummary['variants'][number]) {
    return request<{ created_component_ids: string[]; project: Project }>(`/api/projects/${projectId}/assets/${assetId}/instantiate`, {
      method: 'POST',
      body: JSON.stringify({ variant }),
    });
  },
  saveComponentAsset(projectId: string, componentId: string, name: string) {
    return request<{ asset: AssetSummary }>(`/api/projects/${projectId}/components/${componentId}/assets`, {
      method: 'POST',
      body: JSON.stringify({ name }),
    });
  },
  createCharacter(projectId: string, name: string, dna?: Partial<CharacterDNA>) {
    return request<{ character: CharacterRecord; project: Project }>(`/api/projects/${projectId}/characters`, {
      method: 'POST',
      body: JSON.stringify({ name, ...(dna ? { dna } : {}) }),
    });
  },
  updateCharacterNose(projectId: string, characterId: string, projection: number) {
    return request<{ character: CharacterRecord; component: Component; project: Project }>(`/api/projects/${projectId}/characters/${characterId}/features/nose`, {
      method: 'PATCH',
      body: JSON.stringify({ projection }),
    });
  },
  updateCharacterRig(projectId: string, character: CharacterRecord, rig: CharacterRig | null) {
    return request<{ project: Project }>(`/api/projects/${projectId}/characters/${character.id}/rig`, {
      method: 'PUT',
      body: JSON.stringify({ expected_revision: character.revision, rig }),
    });
  },
  async characterRigPreview(projectId: string, characterId: string, signal: AbortSignal) {
    const response = await fetch(`/api/projects/${projectId}/characters/${characterId}/rig-preview`, { signal });
    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      throw new ApiError(result?.error?.message ?? `Preview failed (${response.status})`, result?.error?.code);
    }
    return response.arrayBuffer();
  },
  listMaterials() {
    return request<{ materials: MaterialSummary[] }>('/api/materials');
  },
  applyMaterial(projectId: string, componentId: string, materialId: string) {
    return request<{ component: Component; project: Project }>(`/api/projects/${projectId}/components/${componentId}/materials/${materialId}/apply`, { method: 'POST' });
  },
  saveComponentMaterial(projectId: string, componentId: string, name: string) {
    return request<{ material: MaterialSummary }>(`/api/projects/${projectId}/components/${componentId}/materials`, { method: 'POST', body: JSON.stringify({ name }) });
  },
  saveProject(projectId: string) {
    return request<{ status: string; file_path: string; project: Project }>(`/api/projects/${projectId}/save`, { method: 'POST' });
  },
  exportGlb(projectId: string) {
    return request<{ download_url: string; validation: { errors: number; warnings: number; bytes: number } }>(
      `/api/projects/${projectId}/export/glb`,
      { method: 'POST' },
    );
  },
};

export function defaultRecipe(kind: PrimitiveKind) {
  const recipes: Record<PrimitiveKind, object> = {
    cube: { kind, dimensions: [1, 1, 1] },
    uv_sphere: { kind, dimensions: [1, 1, 1], segments: 32, rings: 16 },
    cylinder: { kind, dimensions: [0.8, 1.4, 0.8], segments: 32 },
    cone: { kind, dimensions: [1, 1.5, 1], segments: 32 },
    torus: { kind, dimensions: [2, 0.35, 2], major_radius: 0.75, minor_radius: 0.25, segments: 32, rings: 16 },
  };
  return recipes[kind];
}
