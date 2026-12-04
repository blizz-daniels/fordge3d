import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import type { Component, Project } from './types';

interface ViewportProps {
  project: Project | null;
  selectedId: string | null;
  onSelect: (componentId: string | null) => void;
}

function geometryFor(component: Component): THREE.BufferGeometry {
  const { kind, dimensions, segments, rings, major_radius, minor_radius } = component.primitive;
  if (kind === 'cube') return new THREE.BoxGeometry(...dimensions);
  if (kind === 'uv_sphere') {
    const geometry = new THREE.SphereGeometry(0.5, segments, rings);
    geometry.scale(...dimensions);
    return geometry;
  }
  if (kind === 'cylinder') {
    const geometry = new THREE.CylinderGeometry(0.5, 0.5, 1, segments);
    geometry.scale(dimensions[0], dimensions[1], dimensions[2]);
    return geometry;
  }
  if (kind === 'cone') {
    const geometry = new THREE.ConeGeometry(0.5, 1, segments);
    geometry.scale(dimensions[0], dimensions[1], dimensions[2]);
    return geometry;
  }
  const geometry = new THREE.TorusGeometry(major_radius, minor_radius, rings, segments);
  geometry.scale(
    dimensions[0] / (2 * (major_radius + minor_radius)),
    dimensions[1] / (2 * minor_radius),
    dimensions[2] / (2 * (major_radius + minor_radius)),
  );
  return geometry;
}

function makeMesh(component: Component, selected: boolean): THREE.Mesh {
  const material = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color(component.material.base_color[0], component.material.base_color[1], component.material.base_color[2]),
    metalness: component.material.metallic,
    roughness: component.material.roughness,
    emissive: selected ? new THREE.Color('#ff9d4d') : new THREE.Color(component.material.emissive_color[0], component.material.emissive_color[1], component.material.emissive_color[2]),
    emissiveIntensity: selected ? 0.32 : component.material.emissive_strength,
    clearcoat: component.material.clearcoat,
    clearcoatRoughness: component.material.clearcoat_roughness,
  });
  const mesh = new THREE.Mesh(geometryFor(component), material);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.userData.componentId = component.id;
  return mesh;
}

function makeNode(component: Component, selected: boolean): THREE.Group {
  const node = new THREE.Group();
  node.position.fromArray(component.transform.position);
  const [x, y, z] = component.transform.rotation_degrees;
  node.rotation.set(THREE.MathUtils.degToRad(x), THREE.MathUtils.degToRad(y), THREE.MathUtils.degToRad(z));
  node.scale.fromArray(component.transform.scale);
  const meshes: THREE.Mesh[] = [makeMesh(component, selected)];
  for (const modifier of component.modifiers.filter((entry) => entry.enabled)) {
    if (modifier.kind === 'array') {
      const originals = [...meshes];
      for (let index = 1; index < modifier.count; index += 1) {
        originals.forEach((mesh) => {
          const copy = mesh.clone();
          copy.position.add(new THREE.Vector3(...modifier.offset).multiplyScalar(index));
          meshes.push(copy);
        });
      }
    }
    if (modifier.kind === 'mirror') {
      const originals = [...meshes];
      originals.forEach((mesh) => {
        const copy = mesh.clone();
        copy.scale[modifier.axis] *= -1;
        meshes.push(copy);
      });
    }
  }
  meshes.forEach((mesh) => node.add(mesh));
  return node;
}

function disposeObject(object: THREE.Object3D): void {
  object.traverse((child) => {
    if (!(child instanceof THREE.Mesh)) return;
    child.geometry.dispose();
    const materials = Array.isArray(child.material) ? child.material : [child.material];
    materials.forEach((material) => material.dispose());
  });
}

export function Viewport({ project, selectedId, onSelect }: ViewportProps) {
  const mountRef = useRef<HTMLDivElement>(null);
  const componentGroupRef = useRef<THREE.Group | null>(null);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return undefined;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#151a25');
    scene.fog = new THREE.Fog('#151a25', 15, 42);
    const group = new THREE.Group();
    scene.add(group);
    componentGroupRef.current = group;
    const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 250);
    camera.position.set(5.5, 4.5, 7.5);
    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    mount.appendChild(renderer.domElement);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 0.7, 0);
    controls.enableDamping = true;
    controls.dampingFactor = 0.06;
    scene.add(new THREE.GridHelper(30, 30, '#485166', '#293141'));
    scene.add(new THREE.AxesHelper(1.4));
    scene.add(new THREE.HemisphereLight('#dce7ff', '#212838', 2.1));
    const key = new THREE.DirectionalLight('#fff1d6', 3.2);
    key.position.set(5, 9, 3);
    key.castShadow = true;
    scene.add(key);
    const fill = new THREE.DirectionalLight('#6d94ff', 1.4);
    fill.position.set(-5, 3, -4);
    scene.add(fill);
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.ShadowMaterial({ color: '#000000', opacity: 0.22 }));
    floor.rotateX(-Math.PI / 2);
    floor.receiveShadow = true;
    scene.add(floor);
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const pick = (event: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hit = raycaster.intersectObjects(group.children, true).find((entry) => entry.object.userData.componentId);
      onSelectRef.current(hit?.object.userData.componentId ?? null);
    };
    renderer.domElement.addEventListener('pointerdown', pick);
    const resize = () => {
      const { width, height } = mount.getBoundingClientRect();
      renderer.setSize(width, height, false);
      camera.aspect = width / Math.max(height, 1);
      camera.updateProjectionMatrix();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(mount);
    resize();
    let frame = 0;
    const render = () => {
      frame = requestAnimationFrame(render);
      controls.update();
      renderer.render(scene, camera);
    };
    render();
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      renderer.domElement.removeEventListener('pointerdown', pick);
      disposeObject(group);
      controls.dispose();
      renderer.dispose();
      componentGroupRef.current = null;
      mount.removeChild(renderer.domElement);
    };
  }, []);

  useEffect(() => {
    const group = componentGroupRef.current;
    if (!group) return;
    group.children.forEach(disposeObject);
    group.clear();
    if (!project) return;
    const nodes = new Map<string, THREE.Object3D>();
    Object.values(project.components).forEach((component) => {
      const node = makeNode(component, component.id === selectedId);
      node.visible = component.visible;
      nodes.set(component.id, node);
    });
    Object.values(project.components).forEach((component) => {
      const node = nodes.get(component.id)!;
      const parent = component.parent_id ? nodes.get(component.parent_id) : undefined;
      (parent ?? group).add(node);
    });
  }, [project, selectedId]);

  return <div ref={mountRef} className="viewport" aria-label="3D viewport" />;
}
