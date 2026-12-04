export type PrimitiveKind = 'cube' | 'uv_sphere' | 'cylinder' | 'cone' | 'torus';
export type ModifierKind = 'mirror' | 'array' | 'bevel' | 'solidify';

export interface Transform {
  position: [number, number, number];
  rotation_degrees: [number, number, number];
  scale: [number, number, number];
}

export interface Material {
  base_color: [number, number, number, number];
  metallic: number;
  roughness: number;
  emissive_color: [number, number, number, number];
  emissive_strength: number;
  clearcoat: number;
  clearcoat_roughness: number;
}

export interface PrimitiveRecipe {
  kind: PrimitiveKind;
  dimensions: [number, number, number];
  segments: number;
  rings: number;
  major_radius: number;
  minor_radius: number;
}

export interface Modifier {
  id: string;
  kind: ModifierKind;
  enabled: boolean;
  axis: 'x' | 'y' | 'z';
  count: number;
  offset: [number, number, number];
  width: number;
  segments: number;
  thickness: number;
}

export interface Component {
  id: string;
  name: string;
  semantic_type: string;
  parent_id: string | null;
  children_ids: string[];
  primitive: PrimitiveRecipe;
  transform: Transform;
  material: Material;
  modifiers: Modifier[];
  visible: boolean;
  locked: boolean;
  revision: number;
}

export interface Project {
  id: string;
  name: string;
  format_version: number;
  revision: number;
  components: Record<string, Component>;
  characters: Record<string, CharacterRecord>;
}

export interface CharacterDNA {
  version: number;
  height: number;
  body_build: 'slim' | 'average' | 'strong';
  head_ratio: number;
  shoulder_width: number;
  skin_color: [number, number, number, number];
  hair_color: [number, number, number, number];
  outfit_color: [number, number, number, number];
  nose_projection: number;
}

export interface CharacterRecord {
  id: string;
  name: string;
  dna: CharacterDNA;
  feature_components: Record<string, string>;
  revision: number;
  rig: CharacterRig | null;
}

export interface CharacterRig {
  version: 1;
  clip: 'idle' | 'step';
}

export interface AgentPlan {
  id: string;
  summary: string;
  assumptions: string[];
  commands: Array<{ id: string; name: string; arguments: Record<string, unknown> }>;
}

export interface AssetSummary {
  id: string;
  name: string;
  description: string;
  variants: Array<'standard' | 'bronze' | 'obsidian'>;
  type: 'template' | 'component';
}

export interface MaterialSummary {
  id: string;
  name: string;
  description: string;
  type: 'preset' | 'saved';
}
