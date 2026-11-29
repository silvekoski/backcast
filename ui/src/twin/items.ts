// Procedural low-poly items, one recipe per item class (docs/PLAYBOOK_SPEC.md product classes). Sizes in meters.
import * as THREE from "three/webgpu";
import type { ItemState } from "./model";

type Tone = "body" | "dark" | "glass" | "accent";
// [shape, width or diameter, height, depth or tube, x, bottom y, z, tone, axis]. "x" turns a cylinder to face the front.
type Part = [shape: "box" | "cyl" | "torus", w: number, h: number, d: number, x: number, y: number, z: number, tone: Tone, axis?: "x"];

const box = (w: number, h: number, d: number, x: number, y: number, z: number, t: Tone): Part => ["box", w, h, d, x, y, z, t];
const cyl = (dia: number, h: number, x: number, y: number, z: number, t: Tone, axis?: "x"): Part => ["cyl", dia, h, 0, x, y, z, t, axis];
const legs = (w: number, h: number, d: number): Part[] =>
  [-1, 1].flatMap((sx) => [-1, 1].map((sz) => box(0.05, h, 0.05, sx * (w / 2 - 0.05), 0, sz * (d / 2 - 0.05), "dark")));
const table = (w: number, d: number, h = 0.74): Part[] => [...legs(w, h, d), box(w, 0.05, d, 0, h, 0, "body")];
const onTable = (h: number, parts: Part[]): Part[] => parts.map((p) => [p[0], p[1], p[2], p[3], p[4], p[5] + h, p[6], p[7], p[8]]);
const bench = (w: number): Part[] => [box(w, 0.8, 0.75, 0, 0, 0, "body"), box(w, 0.05, 0.8, 0, 0.8, 0, "accent"), box(w, 0.04, 0.3, 0, 1.45, -0.25, "body")];
const instrument = (w: number, h: number): Part[] => [
  ...table(1.6, 0.8),
  ...onTable(0.79, [box(w, h, 0.55, -0.15, 0, 0, "body"), box(w * 0.5, h * 0.35, 0.02, -0.15, h * 0.45, 0.28, "accent"), box(0.4, 0.3, 0.05, 0.5, 0.1, 0.1, "dark")]),
];
const microscope: Part[] = [
  ...table(1.4, 0.8),
  ...onTable(0.79, [
    box(0.36, 0.06, 0.3, 0, 0, 0, "dark"),
    box(0.08, 0.42, 0.1, 0, 0.06, -0.1, "dark"),
    box(0.2, 0.12, 0.28, 0, 0.42, 0, "body"),
    cyl(0.05, 0.14, -0.04, 0.52, 0.1, "dark"),
    cyl(0.05, 0.14, 0.04, 0.52, 0.1, "dark"),
    box(0.14, 0.1, 0.14, 0, 0.18, 0.02, "accent"),
    box(0.45, 0.3, 0.04, 0.45, 0.1, -0.15, "dark"),
  ]),
];

const SHAPES: Record<string, Part[]> = {
  fume_hood: [box(1.8, 0.85, 0.85, 0, 0, 0, "body"), box(1.8, 0.05, 0.9, 0, 0.85, 0, "accent"), box(1.8, 1.25, 0.85, 0, 0.9, -0.02, "body"), box(1.6, 0.75, 0.04, 0, 1.0, 0.43, "glass"), cyl(0.3, 0.5, 0, 2.15, -0.1, "dark")],
  biosafety_cabinet: [...legs(1.4, 0.7, 0.7), box(1.5, 1.3, 0.8, 0, 0.7, 0, "body"), box(1.3, 0.55, 0.04, 0, 1.05, 0.41, "glass"), box(1.5, 0.12, 0.8, 0, 2.0, 0, "accent")],
  glove_box: [...legs(1.5, 0.75, 0.7), box(1.7, 0.08, 0.85, 0, 0.75, 0, "dark"), box(1.7, 0.75, 0.85, 0, 0.83, 0, "glass"), cyl(0.22, 0.06, -0.4, 1.1, 0.44, "dark", "x"), cyl(0.22, 0.06, 0.4, 1.1, 0.44, "dark", "x"), box(1.7, 0.1, 0.85, 0, 1.58, 0, "accent")],
  incubator: [box(0.75, 0.6, 0.75, 0, 0, 0, "dark"), box(0.75, 0.75, 0.75, 0, 0.6, 0, "body"), box(0.75, 0.75, 0.75, 0, 1.37, 0, "body"), box(0.05, 0.5, 0.03, 0.25, 0.72, 0.39, "accent"), box(0.05, 0.5, 0.03, 0.25, 1.49, 0.39, "accent")],
  ult_freezer: [box(0.9, 1.95, 0.9, 0, 0, 0, "body"), box(0.9, 0.25, 0.92, 0, 1.7, 0, "dark"), box(0.06, 0.6, 0.04, 0.35, 0.9, 0.47, "accent")],
  centrifuge: [box(0.7, 0.85, 0.7, 0, 0, 0, "body"), cyl(0.55, 0.12, 0, 0.85, 0, "dark"), box(0.5, 0.08, 0.03, 0, 0.6, 0.36, "accent")],
  autoclave: [box(0.95, 1.3, 0.95, 0, 0, 0, "body"), cyl(0.6, 0.06, 0, 0.7, 0.48, "accent", "x"), box(0.95, 0.15, 0.95, 0, 1.3, 0, "dark")],
  light_microscope: microscope,
  confocal_microscope: [...microscope, box(0.5, 0.5, 0.5, -0.4, 0.79, 0, "accent")],
  electron_microscope: [box(1.2, 0.9, 1.0, 0, 0, 0, "dark"), cyl(0.55, 1.5, 0, 0.9, 0, "body"), cyl(0.35, 0.3, 0, 2.4, 0, "accent"), ...table(1.4, 0.7).map((p): Part => [p[0], p[1], p[2], p[3], p[4] + 1.5, p[5], p[6] + 0.3, p[7], p[8]]), box(0.6, 0.4, 0.05, 1.5, 0.79, 0.2, "dark")],
  spectrometer: instrument(0.9, 0.45),
  mass_spectrometer: [box(1.2, 1.1, 0.8, 0, 0, 0, "body"), box(0.6, 0.3, 0.02, 0, 0.6, 0.41, "accent"), ...instrument(0.6, 0.4).map((p): Part => [p[0], p[1], p[2], p[3], p[4] + 1.5, p[5], p[6], p[7], p[8]])],
  lab_analyzer: [box(1.4, 1.3, 0.8, 0, 0, 0, "body"), box(1.2, 0.4, 0.02, 0, 0.8, 0.41, "glass"), box(0.3, 0.3, 0.02, 0.45, 0.4, 0.41, "accent")],
  chromatography: [...table(1.6, 0.8), ...onTable(0.79, [0, 1, 2, 3].map((k) => box(0.4, 0.22, 0.5, -0.35, k * 0.23, 0, k === 3 ? "accent" : "body"))), ...onTable(0.79, [box(0.45, 0.3, 0.05, 0.4, 0.1, -0.1, "dark")])],
  sequencer: instrument(0.7, 0.6),
  flow_cytometer: instrument(0.8, 0.55),
  xray_diffractometer: [box(1.4, 1.9, 1.1, 0, 0, 0, "body"), box(0.9, 0.8, 0.03, 0, 0.8, 0.56, "glass"), box(1.4, 0.08, 1.12, 0, 0.7, 0, "accent")],
  micro_ct: [box(1.6, 1.6, 1.0, 0, 0, 0, "body"), box(0.6, 0.5, 0.03, -0.3, 0.8, 0.51, "glass"), box(0.2, 0.6, 0.03, 0.5, 0.7, 0.51, "accent")],
  nmr: [cyl(1.4, 2.2, 0, 0, 0, "body"), cyl(0.5, 0.6, 0, 2.2, 0, "dark"), cyl(1.45, 0.1, 0, 1.0, 0, "accent")],
  rf_chamber: [box(4.0, 3.0, 3.0, 0, 0, 0, "body"), box(1.2, 2.2, 0.06, 0.9, 0, 1.52, "dark"), box(4.0, 0.15, 3.02, 0, 2.85, 0, "accent")],
  cleanroom: [box(3.0, 2.6, 3.0, 0, 0, 0, "glass"), box(3.0, 0.2, 3.0, 0, 2.6, 0, "accent"), ...legs(3.0, 2.6, 3.0)],
  lab_bench: bench(3.0),
  lab_furniture: [...bench(2.4), box(0.6, 1.9, 0.5, 1.6, 0, 0, "body"), box(0.02, 1.9, 0.5, 1.3, 0, 0, "accent")],
  office_furniture: [...table(1.6, 0.8), box(0.5, 0.45, 0.5, 0, 0, 0.7, "dark"), box(0.5, 0.5, 0.06, 0, 0.45, 0.95, "accent"), ...table(1.6, 0.8).map((p): Part => [p[0], p[1], p[2], p[3], p[4] + 1.8, p[5], p[6], p[7], p[8]])],
  it_equipment: [box(0.6, 2.0, 1.0, -0.35, 0, 0, "dark"), box(0.6, 2.0, 1.0, 0.35, 0, 0, "dark"), box(0.04, 1.6, 0.02, -0.35, 0.2, 0.51, "accent"), box(0.04, 1.6, 0.02, 0.35, 0.2, 0.51, "accent")],
  av_system: [box(0.1, 1.1, 0.1, 0, 0, 0, "dark"), box(2.4, 1.4, 0.08, 0, 1.0, 0, "dark"), box(2.2, 1.2, 0.02, 0, 1.1, 0.05, "accent")],
  operating_table: [cyl(0.4, 0.75, 0, 0, 0, "dark"), box(0.6, 0.12, 2.0, 0, 0.75, 0, "body"), cyl(0.8, 0.12, 0, 2.3, 0, "accent")],
  imaging_ct: [box(2.0, 2.0, 0.8, 0, 0, 0, "body"), ["torus", 1.1, 0, 0.12, 0, 1.0, 0.41, "accent"], box(0.6, 0.8, 2.2, 0, 0, 1.4, "body")],
  imaging_mri: [box(2.2, 2.2, 1.6, 0, 0, 0, "body"), ["torus", 0.9, 0, 0.1, 0, 1.1, 0.81, "accent"], box(0.6, 0.8, 2.2, 0, 0, 1.9, "body")],
  hospital_beds: [box(1.0, 0.5, 2.1, 0, 0.1, 0, "body"), box(1.0, 0.6, 0.06, 0, 0.3, -1.05, "dark"), box(0.9, 0.12, 1.9, 0, 0.6, 0.05, "accent")],
  patient_monitor: [box(0.1, 1.3, 0.1, 0, 0, 0, "dark"), box(0.5, 0.4, 0.1, 0, 1.3, 0, "dark"), box(0.42, 0.32, 0.02, 0, 1.34, 0.06, "accent")],
  other: [box(1.2, 1.2, 1.2, 0, 0, 0, "body"), box(1.22, 0.12, 1.22, 0, 0.8, 0, "accent")],
};

export interface Materials {
  solid: Record<Tone, THREE.Material>;
  lit: THREE.MeshStandardMaterial;
  won: THREE.Material;
  ghost: THREE.Material;
  faint: THREE.Material;
  edge: THREE.LineBasicMaterial;
}

export function makeMaterials(c: { ink: string; paper: string; primary: string; good: string }): Materials {
  const std = (color: string, extra: THREE.MeshStandardMaterialParameters = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.75, metalness: 0, ...extra });
  return {
    solid: {
      body: std("#f4f3fb"),
      dark: std("#4a4666"),
      glass: std("#cfe0fb", { transparent: true, opacity: 0.6 }),
      accent: std("#9db3d8"),
    },
    lit: std(c.primary, { emissive: c.primary, emissiveIntensity: 0.8 }),
    won: std(c.good, { emissive: c.good, emissiveIntensity: 0.25 }),
    ghost: new THREE.MeshBasicMaterial({ color: "#8f88cc", transparent: true, opacity: 0.22, depthWrite: false }),
    faint: new THREE.MeshBasicMaterial({ color: c.paper, transparent: true, opacity: 0.55, depthWrite: false }),
    edge: new THREE.LineBasicMaterial({ color: c.primary }),
  };
}

export interface ItemMesh {
  group: THREE.Group;
  meshes: THREE.Mesh[];
  edges: THREE.LineSegments[];
  height: number;
  radius: number;
  state: ItemState;
}

export function buildItem(itemClass: string, mats: Materials): ItemMesh {
  const parts = SHAPES[itemClass] ?? SHAPES.other!;
  const group = new THREE.Group();
  const meshes: THREE.Mesh[] = [];
  const edges: THREE.LineSegments[] = [];
  let height = 0;
  let radius = 0;
  for (const [shape, w, h, d, x, y, z, tone, axis] of parts) {
    const geo =
      shape === "box"
        ? new THREE.BoxGeometry(w, h, d)
        : shape === "cyl"
          ? new THREE.CylinderGeometry(w / 2, w / 2, h, 12)
          : new THREE.TorusGeometry(w / 2, d / 2, 8, 20);
    const mesh = new THREE.Mesh(geo, mats.solid[tone]);
    mesh.userData.tone = tone;
    const turned = shape === "cyl" && axis === "x";
    if (turned) mesh.rotation.x = Math.PI / 2;
    // A turned cylinder and a torus are centered on y. The others stand on y.
    mesh.position.set(x, shape === "torus" || turned ? y : y + h / 2, z);
    const line = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 30), mats.edge);
    line.rotation.copy(mesh.rotation);
    line.position.copy(mesh.position);
    line.visible = false;
    group.add(mesh, line);
    meshes.push(mesh);
    edges.push(line);
    height = Math.max(height, (shape === "torus" ? y + w / 2 : y + h) as number);
    radius = Math.max(radius, Math.hypot(Math.abs(x) + w / 2, Math.abs(z) + (shape === "box" ? d : w) / 2));
  }
  return { group, meshes, edges, height, radius, state: "hidden" };
}

/** Swap materials for a state: ghost, outlined, solid and lit, solid with the winner color. */
export function applyState(it: ItemMesh, state: ItemState, mats: Materials) {
  it.state = state;
  it.group.visible = state !== "hidden";
  for (const m of it.meshes) {
    const tone = m.userData.tone as Tone;
    m.material =
      state === "predicted"
        ? mats.ghost
        : state === "signal"
          ? mats.faint
          : tone === "accent"
            ? state === "tender"
              ? mats.lit
              : mats.won
            : mats.solid[tone];
  }
  for (const e of it.edges) e.visible = state === "signal";
}
