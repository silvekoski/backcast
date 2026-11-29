// The field shift game in Walk mode: a third-person technician on the campus ground around the plans, a follow camera,
// day and night, a flashlight, ticket rings, a lift ring and a round minimap. Adapted from refs/nightshift and
// refs/yard-simulation (player.ts, follow-camera.ts, minimap.ts, sky.ts, same author, see CREDITS.md).
import * as THREE from "three/webgpu";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { float, fract, max, mix, normalLocal, normalWorld, positionWorld, step, texture, triplanarTexture, uv, vec2, vec3 } from "three/tsl";
import type { TwinRoom } from "@/types/backcast";
import { asset } from "@/lib";
import { C, CELL, COARSE, STATE_COLOR, WALL_H, type FloorObj, type TwinEngine } from "./engine";
import { centroid, RANK, roomAt } from "./model";

// Floor to floor height in the game: the walls run up to the next floor (building.json elevations are 3.6 m apart).
const STOREY = 3.6;
const DOOR_H = 2.6;

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const HEIGHT = 1.8;
const RADIUS = 0.3;
const WALK = 2.8;
const SPRINT = 6.2;
const GRAVITY = 20;
const JUMP = 4.6;
const MARGIN = 45; // meters of campus ground around the plan
const DWELL = 0.8; // seconds to stand still in a ring
const RING_R = 1.7;
const FLOOR_Y = 0.02; // the plan plane sits 2 cm over the floor group origin

type Clip = "idle_neutral_01" | "walk_neutral_01" | "run_neutral_01";

interface Nav {
  grid: Uint8Array;
  clear: Uint8Array | null;
  w: number;
  h: number;
  ox: number;
  oz: number;
  cm: number;
}

export interface GameTicket {
  id: string;
  itemId: string;
  done: boolean;
  active: boolean;
}

interface Ring {
  id: string;
  kind: "ticket" | "lift";
  floor: FloorObj;
  x: number;
  z: number;
  group: THREE.Group;
  fill: THREE.Mesh;
  mats: THREE.MeshBasicMaterial[];
}

export interface GameState {
  loaded: boolean;
  floor: number;
  x: number;
  z: number;
  outside: boolean;
  night: boolean;
  flashlight: boolean;
  ring: string | null;
  walking: boolean;
  prompt: string | null;
  /** Camera yaw in radians, for a script that steers with the touch joystick. */
  yaw: number;
}

/** Seeded random numbers, so the trees stand in the same places on every load. */
const rng = (seed: number) => () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;

export class Game {
  readonly root = new THREE.Group();
  private player = new THREE.Group();
  private model: THREE.Object3D | null = null;
  private mixer: THREE.AnimationMixer | null = null;
  private actions = new Map<Clip, THREE.AnimationAction>();
  private weights = new Map<Clip, number>();
  private blob: THREE.Mesh;
  private flash: THREE.SpotLight;
  private sky: THREE.Mesh;
  private stars: THREE.Points;
  private hemi = new THREE.HemisphereLight("#cfe0ff", "#7a7a68", 1.2);
  private sun = new THREE.DirectionalLight("#fff1dc", 1.5);
  private fog = new THREE.Fog("#c9d6e6", 140, 620);
  private nav = new Map<FloorObj, Nav>();
  private rings: Ring[] = [];
  private lift: { x: number; z: number } | null = null;
  /** The roof on the top floor walls, and whether the whole building shows (the player is outside). */
  private roof: THREE.Mesh | null = null;
  private showAll = false;
  private liftArmed = true;
  private concrete: THREE.Texture | undefined;
  private floorMats = new Map<FloorObj, { basic: THREE.Material; lit: THREE.MeshStandardMaterial; walls: THREE.Mesh | undefined; wallBasic: THREE.Material | undefined; wallLit: THREE.Material }>();
  // Player state
  pos = new THREE.Vector3();
  floor: FloorObj;
  heading = 0;
  private speed = 0;
  private vy = 0;
  private jumpY = 0;
  private grounded = true;
  private dwell = 0;
  ringId: string | null = null;
  // Camera state (follow-camera.ts)
  yaw = Math.PI;
  pitch = 0.28;
  private camDist = 4.6;
  /** The touch joystick: x right, y down, length 0 to 1. */
  stick = { x: 0, y: 0 };
  private focus = new THREE.Vector3();
  private lastLook = -1e9;
  private camInit = false;
  // World state
  night = 0;
  private nightTarget = 0;
  flashlight = false;
  private auto: { legs: { pts: { x: number; z: number }[]; len: number; floor: number }[]; leg: number; t0: number; ms: number; total: number; done: () => void } | null = null;
  private prompt: string | null = null;
  private spawn: { x: number; z: number; heading: number };
  /** Called when the player stood in a ticket ring for a moment, or pressed E in it. */
  onRing: (id: string) => void = () => undefined;
  onPrompt: (text: string | null) => void = () => undefined;
  loaded = false;
  private trees = new THREE.Group();
  private slowFrames = 0;

  constructor(private e: TwinEngine) {
    const ground = e.floors[0]!;
    this.floor = ground;
    for (const fo of e.floors) this.nav.set(fo, this.buildNav(fo, fo === ground));
    this.root.visible = false;
    e.scene.add(this.root);

    this.addGround(ground);
    this.stars = this.addStars();
    const dome = new THREE.SphereGeometry(1, 32, 16);
    dome.setAttribute("color", new THREE.Float32BufferAttribute(new Float32Array(dome.getAttribute("position").count * 3), 3));
    this.sky = new THREE.Mesh(dome, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, depthWrite: false }));
    this.sky.scale.setScalar(1000);
    this.sky.renderOrder = -1;
    this.root.add(this.sky);
    this.sun.position.set(-60, 90, 70);
    this.root.add(this.hemi, this.sun, this.sun.target);

    // Spawn outside the first door, facing it. The door list comes from the ground floor walls (engine.cutDoors).
    const d = ground.doors[0];
    this.spawn = d ? { x: d.x + d.nx * 16, z: d.z + d.nz * 16, heading: Math.atan2(-d.nx, -d.nz) } : { x: 0, z: ground.h / 2 + 12, heading: Math.PI };

    // Character: blob shadow first, the model when it arrives.
    const c = document.createElement("canvas");
    c.width = c.height = 64;
    const g = c.getContext("2d")!;
    const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    grad.addColorStop(0, "rgba(0,0,0,0.45)");
    grad.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, 64, 64);
    this.blob = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 1.3), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false }));
    this.blob.rotation.x = -Math.PI / 2;
    this.blob.renderOrder = 1;
    this.root.add(this.blob, this.player);
    // A capsule stands in until the model loads, so a script never sees an empty spot.
    const stand = new THREE.Mesh(new THREE.CapsuleGeometry(0.28, 1.1, 4, 12), new THREE.MeshStandardMaterial({ color: C.primary, roughness: 0.6 }));
    stand.position.y = 0.83;
    this.player.add(stand);
    loader.load(
      asset("game/technician.glb"),
      (gltf) => {
        const model = gltf.scene;
        model.traverse((o) => {
          if ((o as THREE.Mesh).isMesh) o.frustumCulled = false;
        });
        const size = new THREE.Box3().setFromObject(model).getSize(new THREE.Vector3());
        model.scale.setScalar(HEIGHT / size.y);
        this.player.remove(stand);
        this.player.add(model);
        this.model = model;
        this.mixer = new THREE.AnimationMixer(model);
        for (const clip of gltf.animations) {
          if (!["idle_neutral_01", "walk_neutral_01", "run_neutral_01"].includes(clip.name)) continue;
          const a = this.mixer.clipAction(clip);
          a.play();
          a.setEffectiveWeight(clip.name === "idle_neutral_01" ? 1 : 0);
          this.actions.set(clip.name as Clip, a);
        }
        this.loaded = true;
      },
      undefined,
      () => (this.loaded = true), // the capsule stays: the game still works
    );
    this.flash = new THREE.SpotLight("#fff2d8", 0, 34, 0.5, 0.55, 1.1);
    this.flash.position.set(0.15, 1.45, 0.25);
    this.flash.target.position.set(0, 0.2, 7);
    this.player.add(this.flash, this.flash.target);
    this.applySky();
  }

  // ---------- world ----------

  private addGround(fo: FloorObj) {
    const tex = (file: string, rx: number, ry = rx) => {
      const t = new THREE.TextureLoader().load(asset(`game/${file}`));
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.repeat.set(rx, ry);
      t.colorSpace = THREE.SRGBColorSpace;
      t.anisotropy = 8;
      return t;
    };
    const W = fo.w + 2 * MARGIN + 160;
    const H = fo.h + 2 * MARGIN + 160;
    // Lawn: a small noise canvas, tiled.
    const c = document.createElement("canvas");
    c.width = c.height = 128;
    const g = c.getContext("2d")!;
    const r = rng(7);
    g.fillStyle = "#6f9a52";
    g.fillRect(0, 0, 128, 128);
    for (let i = 0; i < 1400; i++) {
      g.fillStyle = `hsla(${88 + r() * 30}, ${30 + r() * 25}%, ${30 + r() * 22}%, 0.5)`;
      g.fillRect(r() * 128, r() * 128, 1 + r() * 2, 1 + r() * 2);
    }
    const lawnTex = new THREE.CanvasTexture(c);
    lawnTex.wrapS = lawnTex.wrapT = THREE.RepeatWrapping;
    lawnTex.repeat.set(W / 6, H / 6);
    lawnTex.colorSpace = THREE.SRGBColorSpace;
    const plane = (w: number, h: number, mat: THREE.Material, y: number, x = 0, z = 0) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
      m.rotation.x = -Math.PI / 2;
      m.position.set(x, y, z);
      this.root.add(m);
      return m;
    };
    plane(W, H, new THREE.MeshStandardMaterial({ map: lawnTex, roughness: 1 }), -0.12);
    // Asphalt forecourt around the building, concrete walks to each door.
    const aw = fo.w + 24;
    const ah = fo.h + 24;
    plane(aw, ah, new THREE.MeshStandardMaterial({ map: tex("asphalt_02_diff_1k.jpg", aw / 8, ah / 8), roughness: 0.95 }), -0.08);
    for (const d of fo.doors) {
      const len = MARGIN + 8;
      const along = d.nx !== 0;
      plane(along ? len : 6, along ? 6 : len, new THREE.MeshStandardMaterial({ map: tex("concrete_floor_01_diff_1k.jpg", along ? len / 4 : 1.5, along ? 1.5 : len / 4), roughness: 0.9 }), -0.04, d.x + (d.nx * len) / 2, d.z + (d.nz * len) / 2);
      // A canopy over the door, so the entrance reads from afar, and a lintel that makes the wall gap a door opening.
      const canopy = new THREE.Mesh(new THREE.BoxGeometry(along ? 3 : 6.5, 0.25, along ? 6.5 : 3), new THREE.MeshStandardMaterial({ color: C.primary, roughness: 0.5 }));
      canopy.position.set(d.x + d.nx * 1.2, DOOR_H + 0.12, d.z + d.nz * 1.2);
      const lintel = new THREE.Mesh(new THREE.BoxGeometry(along ? 1.2 : 4.6, STOREY - DOOR_H, along ? 4.6 : 1.2), new THREE.MeshStandardMaterial({ color: "#a7a2c4", roughness: 0.9 }));
      lintel.position.set(d.x, (STOREY + DOOR_H) / 2, d.z);
      this.root.add(canopy, lintel);
    }
    // Spruces on the lawn, outside the forecourt and off the walks (CC-BY-4.0 by randum, see CREDITS.md).
    loader.load(asset("game/spruce.glb"), (gltf) => {
      const src = gltf.scene;
      // Needle material from refs/nightshift forest.ts: in the small mipmaps the needle alpha averages below the cut-off
      // and distant spruces go bare, so the alpha is boosted. The colour node replaces the map (else the map alpha
      // multiplies in a second time). The needle map is dark olive, so the colour is lifted (nightshift adds snow instead).
      // No alpha to coverage: the canvas is transparent over the page, and the partial alpha let the page show through as white specks.
      src.traverse((o) => {
        const mesh = o as THREE.Mesh;
        const m = mesh.material as THREE.MeshStandardMaterial | undefined;
        if (!mesh.isMesh || !m?.map || !m.transparent) return;
        const needles = new THREE.MeshLambertNodeMaterial({ alphaTest: 0.5, side: THREE.DoubleSide });
        needles.colorNode = texture(m.map).rgb.mul(2.4);
        needles.opacityNode = texture(m.map).a.mul(2.5).clamp(0, 1);
        mesh.material = needles;
      });
      const size = new THREE.Box3().setFromObject(src).getSize(new THREE.Vector3());
      const nav = this.nav.get(fo)!;
      this.root.add(this.trees);
      const rand = rng(42);
      let placed = 0;
      for (let k = 0; k < 600 && placed < (COARSE ? 30 : 70); k++) {
        const x = (rand() - 0.5) * (fo.w + 2 * MARGIN - 6);
        const z = (rand() - 0.5) * (fo.h + 2 * MARGIN - 6);
        if (Math.abs(x) < aw / 2 + 3 && Math.abs(z) < ah / 2 + 3) continue;
        if (fo.doors.some((d) => (d.nx !== 0 ? Math.abs(z - d.z) < 7 && Math.sign(x - d.x) === Math.sign(d.nx) : Math.abs(x - d.x) < 7 && Math.sign(z - d.z) === Math.sign(d.nz)))) continue;
        if (Math.hypot(x - this.spawn.x, z - this.spawn.z) < 10) continue;
        const t = src.clone();
        const h = 9 + rand() * 7;
        t.scale.setScalar(h / size.y);
        t.position.set(x, -0.12, z);
        t.rotation.y = rand() * Math.PI * 2;
        this.trees.add(t);
        this.stamp(nav, x, z, 0.7);
        placed++;
      }
    });
  }

  private addStars() {
    const r = rng(3);
    const pts: number[] = [];
    for (let i = 0; i < 900; i++) {
      const a = r() * Math.PI * 2;
      const el = 0.08 + r() * 1.4;
      pts.push(Math.cos(a) * Math.cos(el) * 900, Math.sin(el) * 900, Math.sin(a) * Math.cos(el) * 900);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
    const s = new THREE.Points(g, new THREE.PointsMaterial({ color: "#ffffff", size: 1.5, sizeAttenuation: false, fog: false }));
    s.visible = false;
    this.root.add(s);
    return s;
  }

  private applySky() {
    const k = THREE.MathUtils.smoothstep(this.night, 0, 1);
    const lerp = (a: string, b: string) => new THREE.Color(a).lerp(new THREE.Color(b), k);
    this.hemi.color = lerp("#cfe0ff", "#2a3a66");
    this.hemi.groundColor = lerp("#7a7a68", "#0e0e14");
    this.hemi.intensity = THREE.MathUtils.lerp(1.25, 0.32, k);
    this.sun.color = lerp("#fff1dc", "#9bb2ff");
    this.sun.intensity = THREE.MathUtils.lerp(1.6, 0.3, k);
    this.fog.color = lerp("#c9d6e6", "#0b1328");
    this.fog.near = THREE.MathUtils.lerp(140, 40, k);
    this.fog.far = THREE.MathUtils.lerp(620, 300, k);
    this.stars.visible = k > 0.6;
    // Gradient dome: zenith to horizon, by day and by night.
    const top = lerp("#4f8fdc", "#040817");
    const horizon = lerp("#d6e6f5", "#16213f");
    const pos = this.sky.geometry.getAttribute("position");
    const col = this.sky.geometry.getAttribute("color") as THREE.BufferAttribute;
    const c = new THREE.Color();
    for (let i = 0; i < pos.count; i++) {
      c.copy(horizon).lerp(top, Math.pow(Math.max(0, pos.getY(i)), 0.6));
      col.setXYZ(i, c.r, c.g, c.b);
    }
    col.needsUpdate = true;
    if (this.root.visible) this.e.scene.background = this.fog.color;
    // The plan floors are lit materials in the game, so night darkens them and the flashlight shows on them.
    this.flash.intensity = this.flashlight ? THREE.MathUtils.lerp(12, 70, k) : 0;
  }

  /** Place the lift: the free spot on all floors that is nearest to `near` (local coords), reachable on the ground floor from the spawn. */
  placeLift(near: { x: number; z: number }) {
    const ground = this.e.floors[0]!;
    const reach = this.reachable(ground, this.spawn.x, this.spawn.z);
    let best: { x: number; z: number } | null = null;
    let bestD = Infinity;
    const gn = this.nav.get(ground)!;
    for (let r = 2 * RING_R + 0.5; r < 60 && !best; r += 1.5)
      for (let a = 0; a < Math.PI * 2; a += 0.25) {
        const x = near.x + Math.cos(a) * r;
        const z = near.z + Math.sin(a) * r;
        if (this.e.floors.some((fo) => this.blocked(fo, x, z, 1.1))) continue;
        if (this.rings.some((t) => t.kind === "ticket" && Math.hypot(t.x - x, t.z - z) < 2 * RING_R + 0.3)) continue; // the lift ring never overlaps a ticket ring
        const gi = this.cellOf(gn, x, z);
        if (gi < 0 || !reach[gi]) continue;
        const d = Math.hypot(x - near.x, z - near.z);
        if (d < bestD) {
          best = { x, z };
          bestD = d;
        }
      }
    this.lift = best;
    for (const r of this.rings.filter((x) => x.kind === "lift")) r.group.removeFromParent();
    this.rings = this.rings.filter((x) => x.kind !== "lift");
    if (best) for (const fo of this.e.floors) this.rings.push(this.makeRing(`lift-${fo.f.floor}`, "lift", fo, best.x, best.z));
  }

  private makeRing(id: string, kind: Ring["kind"], fo: FloorObj, x: number, z: number): Ring {
    const color = kind === "lift" ? "#8f88cc" : C.primary;
    const mat = (opacity: number) => new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthWrite: false, side: THREE.DoubleSide, fog: false });
    const group = new THREE.Group();
    const mats = [mat(0.9), mat(0.18), mat(0.5)];
    const ring = new THREE.Mesh(new THREE.RingGeometry(RING_R - 0.28, RING_R, 48), mats[0]);
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.06;
    // A soft beam, so the marker shows from far away (GTA style).
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(RING_R - 0.1, RING_R - 0.1, kind === "lift" ? 2.6 : 5, 32, 1, true), mats[1]);
    beam.position.y = kind === "lift" ? 1.3 : 2.5;
    const fill = new THREE.Mesh(new THREE.CircleGeometry(RING_R - 0.3, 40), mats[2]);
    fill.rotation.x = -Math.PI / 2;
    fill.position.y = 0.05;
    fill.scale.setScalar(0.001);
    group.add(ring, beam, fill);
    group.position.set(x, FLOOR_Y, z);
    group.renderOrder = 3;
    fo.group.add(group);
    return { id, kind, floor: fo, x, z, group, fill, mats };
  }

  /** Ticket rings: one in front of each ticket item. */
  setTickets(list: GameTicket[]) {
    for (const r of this.rings.filter((x) => x.kind === "ticket")) {
      if (!list.some((t) => t.id === r.id)) r.group.removeFromParent();
    }
    this.rings = this.rings.filter((r) => r.kind !== "ticket" || list.some((t) => t.id === r.id));
    for (const t of list) {
      let ring = this.rings.find((r) => r.id === t.id);
      if (!ring) {
        const o = this.e.items.find((i) => i.item.item_id === t.itemId);
        if (!o) continue;
        const at = this.ringSpot(o.floor, o.mesh.group.position.x, o.mesh.group.position.z, o.mesh.radius * o.mesh.group.scale.x);
        ring = this.makeRing(t.id, "ticket", o.floor, at.x, at.z);
        this.rings.push(ring);
      }
      const color = t.done ? C.good : C.primary;
      ring.mats.forEach((m) => m.color.set(color));
      ring.mats[0]!.opacity = t.active ? 0.95 : 0.55;
      ring.mats[1]!.opacity = t.active ? 0.2 : t.done ? 0.06 : 0.1;
    }
    const upper = list.find((t) => !t.done && this.ringOf(t.id)?.floor !== this.e.floors[0]) ?? list.find((t) => this.ringOf(t.id)?.floor !== this.e.floors[0]);
    const r = upper && this.ringOf(upper.id);
    if (r && !this.lift) this.placeLift({ x: r.x, z: r.z });
  }

  ringOf(id: string) {
    return this.rings.find((r) => r.id === id) ?? null;
  }

  /** In front of the item (+z is the item front), else the first free side. */
  private ringSpot(fo: FloorObj, x: number, z: number, radius: number) {
    const d = radius + RING_R + 0.4;
    for (const [dx, dz] of [[0, 1], [1, 0], [-1, 0], [0, -1]] as const) {
      const p = { x: x + dx * d, z: z + dz * d };
      if (!this.blocked(fo, p.x, p.z, RING_R * 0.8)) return p;
    }
    return { x, z: z + d };
  }

  // ---------- navigation ----------

  private buildNav(fo: FloorObj, ground: boolean): Nav {
    const cm = CELL * fo.mpp;
    const M = ground ? Math.round(MARGIN / cm) : 0;
    const w = fo.gw + 2 * M;
    const h = fo.gh + 2 * M;
    const grid = new Uint8Array(w * h);
    for (let y = 0; y < fo.gh; y++)
      for (let x = 0; x < fo.gw; x++) {
        const i = y * fo.gw + x;
        // Upper floors end at the building outline. The ground floor goes on into the campus.
        grid[(y + M) * w + x + M] = fo.grid[i] || (!ground && !fo.inside[i]) ? 1 : 0;
      }
    return { grid, clear: null, w, h, ox: -fo.w / 2 - M * cm, oz: -fo.h / 2 - M * cm, cm };
  }

  private stamp(nav: Nav, x: number, z: number, r: number) {
    for (let dz = -r; dz <= r; dz += nav.cm / 2)
      for (let dx = -r; dx <= r; dx += nav.cm / 2) {
        const i = this.cellOf(nav, x + dx, z + dz);
        if (i >= 0) nav.grid[i] = 1;
      }
    nav.clear = null;
  }

  private cellOf(nav: Nav, x: number, z: number) {
    const gx = Math.floor((x - nav.ox) / nav.cm);
    const gz = Math.floor((z - nav.oz) / nav.cm);
    return gx < 0 || gz < 0 || gx >= nav.w || gz >= nav.h ? -1 : gz * nav.w + gx;
  }

  blocked(fo: FloorObj, x: number, z: number, r = RADIUS) {
    const nav = this.nav.get(fo)!;
    for (const [dx, dz] of [[-r, -r], [r, -r], [r, r], [-r, r], [0, 0]] as const) {
      const i = this.cellOf(nav, x + dx, z + dz);
      if (i < 0 || nav.grid[i]) return true;
    }
    return false;
  }

  private clearOf(fo: FloorObj) {
    const nav = this.nav.get(fo)!;
    if (!nav.clear) {
      nav.clear = new Uint8Array(nav.w * nav.h);
      for (let gz = 0; gz < nav.h; gz++)
        for (let gx = 0; gx < nav.w; gx++) nav.clear[gz * nav.w + gx] = this.blocked(fo, nav.ox + (gx + 0.5) * nav.cm, nav.oz + (gz + 0.5) * nav.cm) ? 0 : 1;
    }
    return nav;
  }

  /** Breadth-first search over the clear cells. Returns the previous-cell array, or the reach mask when `to` is absent. */
  private bfs(fo: FloorObj, x: number, z: number, to?: number) {
    const nav = this.clearOf(fo);
    const clear = nav.clear!;
    const prev = new Int32Array(nav.w * nav.h).fill(-2);
    let start = this.cellOf(nav, x, z);
    // Snap a start inside a wall to the nearest clear cell.
    if (start >= 0 && !clear[start]) {
      const sx = start % nav.w;
      const sz = (start - sx) / nav.w;
      let found = -1;
      for (let r = 1; r < 12 && found < 0; r++)
        for (let dz = -r; dz <= r && found < 0; dz++)
          for (let dx = -r; dx <= r; dx++) {
            const j = (sz + dz) * nav.w + sx + dx;
            if (sx + dx >= 0 && sx + dx < nav.w && sz + dz >= 0 && sz + dz < nav.h && clear[j]) {
              found = j;
              break;
            }
          }
      start = found;
    }
    if (start < 0) return { prev, start, nav };
    const queue = new Int32Array(nav.w * nav.h);
    let head = 0;
    let tail = 0;
    queue[tail++] = start;
    prev[start] = -1;
    while (head < tail) {
      const i = queue[head++]!;
      if (i === to) break;
      const gx = i % nav.w;
      const gz = (i - gx) / nav.w;
      for (let dz = -1; dz <= 1; dz++)
        for (let dx = -1; dx <= 1; dx++) {
          if (!dx && !dz) continue;
          const nx = gx + dx;
          const nz = gz + dz;
          if (nx < 0 || nz < 0 || nx >= nav.w || nz >= nav.h) continue;
          const j = nz * nav.w + nx;
          if (prev[j] !== -2 || !clear[j]) continue;
          if (dx && dz && (!clear[gz * nav.w + nx] || !clear[nz * nav.w + gx])) continue; // no corner cutting
          prev[j] = i;
          queue[tail++] = j;
        }
    }
    return { prev, start, nav };
  }

  private reachable(fo: FloorObj, x: number, z: number) {
    const { prev } = this.bfs(fo, x, z);
    const m = new Uint8Array(prev.length);
    for (let i = 0; i < prev.length; i++) m[i] = prev[i] !== -2 ? 1 : 0;
    return m;
  }

  /** A walkable path from (ax, az) to (bx, bz) on one floor, shortened by line of sight. Null when there is none. */
  path(fo: FloorObj, ax: number, az: number, bx: number, bz: number) {
    const nav = this.nav.get(fo)!;
    let goal = this.cellOf(nav, bx, bz);
    this.clearOf(fo);
    if (goal >= 0 && !nav.clear![goal]) {
      // Nearest clear goal cell.
      const reach = this.bfs(fo, bx, bz);
      goal = reach.start;
    }
    if (goal < 0) return null;
    const { prev } = this.bfs(fo, ax, az, goal);
    if (prev[goal] === -2) return null;
    const cells: { x: number; z: number }[] = [];
    for (let i = goal; i >= 0; i = prev[i]!) {
      const gx = i % nav.w;
      cells.push({ x: nav.ox + (gx + 0.5) * nav.cm, z: nav.oz + ((i - gx) / nav.w + 0.5) * nav.cm });
      if (prev[i] === -1) break;
    }
    cells.reverse();
    const pts = [{ x: ax, z: az }];
    let k = 0;
    while (k < cells.length - 1) {
      let far = k + 1;
      for (let j = cells.length - 1; j > far; j--)
        if (this.sight(fo, pts[pts.length - 1]!, cells[j]!)) {
          far = j;
          break;
        }
      pts.push(cells[far]!);
      k = far;
    }
    pts.push({ x: bx, z: bz });
    return pts;
  }

  private sight(fo: FloorObj, a: { x: number; z: number }, b: { x: number; z: number }) {
    const len = Math.hypot(b.x - a.x, b.z - a.z);
    for (let s = 0; s <= len; s += 0.2) if (this.blocked(fo, a.x + ((b.x - a.x) * s) / len, a.z + ((b.z - a.z) * s) / len)) return false;
    return true;
  }

  // ---------- enter and leave ----------

  enter() {
    const e = this.e;
    this.root.visible = true;
    e.scene.fog = this.fog;
    e.lights.forEach((l) => (l.visible = false));
    for (const fo of e.floors) {
      const plane = fo.plane;
      let m = this.floorMats.get(fo);
      if (!m) {
        const walls = fo.group.children.find((o) => o.userData.walls !== undefined) as THREE.Mesh | undefined;
        m = { basic: plane.material as THREE.Material, lit: new THREE.MeshStandardMaterial({ map: fo.tex, roughness: 1, alphaTest: 0.5 }), walls, wallBasic: walls?.material as THREE.Material | undefined, wallLit: this.wallMaterial(fo, fo === e.floors[0]) };
        this.floorMats.set(fo, m);
      }
      plane.material = m.lit;
      if (m.walls) {
        m.walls.material = m.wallLit;
        m.walls.scale.y = STOREY / WALL_H;
      }
      fo.slab.visible = false;
    }
    if (!this.roof) {
      const top = e.floors[e.floors.length - 1]!;
      const mask = new THREE.CanvasTexture(top.mask);
      mask.colorSpace = THREE.SRGBColorSpace;
      this.roof = new THREE.Mesh(new THREE.PlaneGeometry(top.w, top.h), new THREE.MeshStandardMaterial({ color: "#8f8aa8", map: mask, alphaTest: 0.5, roughness: 1 }));
      this.roof.rotation.x = -Math.PI / 2;
      this.roof.position.y = STOREY + 0.01;
      top.group.add(this.roof);
    }
    this.showAll = false;
    this.roof.visible = false;
    e.camera.fov = 60;
    e.camera.near = 0.1;
    e.camera.far = 1500;
    e.camera.updateProjectionMatrix();
    this.applySky();
  }

  /** Walls in the game: concrete, a dark cap on top, and a window band on the faces that look out of the building outline. */
  private wallMaterial(fo: FloorObj, ground: boolean) {
    const concrete = (this.concrete ??= new THREE.TextureLoader().load(asset("game/concrete_floor_01_diff_1k.jpg")));
    concrete.wrapS = concrete.wrapT = THREE.RepeatWrapping;
    concrete.colorSpace = THREE.SRGBColorSpace;
    const mask = new THREE.CanvasTexture(fo.mask);
    mask.flipY = false;
    mask.minFilter = mask.magFilter = THREE.NearestFilter;
    mask.generateMipmaps = false;
    const h = uv().y; // a side face of the unit box: 0 at the foot, 1 at the top
    const top = step(0.5, normalLocal.y);
    // A face is facade when a point 0.6 m out from it is outside the outline or off the plan (the outline can touch the plan edge).
    const out = positionWorld.xz.add(normalWorld.xz.mul(0.6)).div(vec2(fo.w, fo.h)).add(0.5); // the floor groups sit at x = z = 0 in the game
    const onPlan = step(0, out.x).mul(step(out.x, 1)).mul(step(0, out.y)).mul(step(out.y, 1));
    const facade = float(1).sub(texture(mask, out).a.mul(onPlan)).mul(float(1).sub(top));
    // A window band per storey (sill at 0.9 m, head at 2.7 m of 3.6 m) with a mullion every 1.6 m.
    const glass = step(0.25, h).mul(step(h, 0.75)).mul(step(0.08, fract(positionWorld.x.add(positionWorld.z).div(1.6)))).mul(facade);
    const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
    // Concrete grain from the shipped walk texture: a mid tone on the facade, a pale tone inside.
    const grain = triplanarTexture(texture(concrete), null, null, float(0.3), positionWorld, normalWorld).r.mul(0.5).add(0.75);
    const wall = mix(vec3(0.93, 0.92, 0.97), vec3(0.66, 0.64, 0.75), facade).mul(grain);
    // The plinth on the ground floor, a slab edge band on the upper floors.
    const band = step(h, ground ? 0.12 : 0.05).mul(facade);
    m.colorNode = mix(mix(mix(wall, vec3(0.13, 0.17, 0.25), glass), vec3(0.36, 0.35, 0.43), band), vec3(0.24, 0.23, 0.32), max(top, step(0.95, h)));
    return m;
  }

  leave() {
    const e = this.e;
    this.root.visible = false;
    e.scene.fog = null;
    e.scene.background = null;
    e.lights.forEach((l) => (l.visible = true));
    for (const [fo, m] of this.floorMats) {
      fo.plane.material = m.basic;
      if (m.walls && m.wallBasic) m.walls.material = m.wallBasic;
      if (m.walls) m.walls.scale.y = 1;

    }
    if (this.roof) this.roof.visible = false;
    this.showAll = false;
    this.floorsShown();
    this.auto?.done();
    this.auto = null;
    this.setPrompt(null);
  }

  /** The engine rule: the floors up to the selected one. Outside the game shows the whole building with its roof. */
  private floorsShown() {
    const sel = this.e.floor;
    for (const f of this.e.floors) f.group.visible = this.showAll || sel === "all" || f.f.floor <= sel;
    if (this.roof) this.roof.visible = this.showAll;
  }

  reset() {
    this.toFloor(this.e.floors[0]!);
    this.place(this.spawn.x, this.spawn.z, this.spawn.heading);
    // Straight behind the player, so the first W walks to the door.
    this.yaw = this.spawn.heading + Math.PI;
    this.pitch = 0.3;
    this.camInit = false;
    this.auto = null;
    this.dwell = 0;
    this.ringId = null;
  }

  place(x: number, z: number, heading = this.heading) {
    const fo = this.floor;
    for (let r = 0; r < 40 && this.blocked(fo, x, z); r += 0.5) {
      const a = r * 2.4;
      x += Math.cos(a) * 0.5;
      z += Math.sin(a) * 0.5;
    }
    this.pos.set(x, fo.group.position.y + FLOOR_Y, z);
    this.heading = heading;
    this.speed = 0;
    this.camInit = false;
  }

  /** Move to another floor at the same spot (the floors are centered on one another). */
  toFloor(fo: FloorObj) {
    this.floor = fo;
    if (this.e.floor !== fo.f.floor) this.e.setFloor(fo.f.floor, false);
    this.e.hooks.floor?.(fo.f.floor);
    this.place(this.pos.x, this.pos.z);
  }

  teleport(room: TwinRoom) {
    const fo = this.e.floors.find((f) => f.f.floor === room.floor);
    if (!fo) return;
    this.auto = null;
    this.floor = fo;
    if (this.e.floor !== fo.f.floor) this.e.setFloor(fo.f.floor, false);
    this.e.hooks.floor?.(fo.f.floor);
    const [u, v] = centroid(room.polygon);
    this.place((u - 0.5) * fo.w, (v - 0.5) * fo.h, Math.PI);
    this.yaw = 0;
    this.liftArmed = false;
  }

  /** Walk the player along a path to a point (on any floor, through the lift) in `seconds` of real time. */
  walkTo(fo: FloorObj, x: number, z: number, seconds: number) {
    return new Promise<void>((done) => {
      const legs: { pts: { x: number; z: number }[]; len: number; floor: number }[] = [];
      const len = (p: { x: number; z: number }[]) => p.slice(1).reduce((s, q, i) => s + Math.hypot(q.x - p[i]!.x, q.z - p[i]!.z), 0);
      const push = (f: FloorObj, ax: number, az: number, bx: number, bz: number) => {
        const p = this.path(f, ax, az, bx, bz) ?? [{ x: ax, z: az }, { x: bx, z: bz }];
        legs.push({ pts: p, len: len(p), floor: f.f.floor });
      };
      if (fo !== this.floor && this.lift) {
        push(this.floor, this.pos.x, this.pos.z, this.lift.x, this.lift.z);
        push(fo, this.lift.x, this.lift.z, x, z);
      } else {
        if (fo !== this.floor) this.toFloor(fo);
        push(fo, this.pos.x, this.pos.z, x, z);
      }
      const total = legs.reduce((s, l) => s + l.len, 0) || 1;
      this.auto?.done();
      this.auto = { legs, leg: 0, t0: performance.now(), ms: Math.max(0.3, seconds) * 1000, total, done };
    });
  }

  setNight(on: boolean, now = false) {
    this.nightTarget = on ? 1 : 0;
    if (on && !this.flashlight) this.flashlight = true;
    if (now) {
      this.night = this.nightTarget;
      this.applySky();
    }
  }

  toggleFlashlight() {
    this.flashlight = !this.flashlight;
    this.applySky();
  }

  look(dx: number, dy: number) {
    this.yaw -= dx * 0.0024;
    this.pitch = THREE.MathUtils.clamp(this.pitch + dy * 0.002, -0.35, 1.2);
    this.lastLook = performance.now();
  }

  /** Pinch: the camera distance times k. */
  zoom(k: number) {
    this.camDist = THREE.MathUtils.clamp(this.camDist * k, 2.2, 10);
  }

  setLook(yaw: number, pitch: number) {
    this.yaw = yaw;
    this.pitch = THREE.MathUtils.clamp(pitch, -0.35, 1.2);
    this.lastLook = performance.now();
  }

  private setPrompt(text: string | null) {
    if (text === this.prompt) return;
    this.prompt = text;
    this.onPrompt(text);
  }

  /** E: open the evidence of the ring the player stands in. Returns false when there is none. */
  interact() {
    const r = this.ringId && this.ringOf(this.ringId);
    if (r && r.kind === "ticket") {
      this.onRing(r.id);
      return true;
    }
    if (r && r.kind === "lift") {
      this.ride();
      return true;
    }
    return false;
  }

  private ride() {
    const floors = this.e.floors;
    const target = this.rings.find((r) => r.kind === "ticket" && r.mats[0]!.opacity > 0.9 && r.floor !== this.floor);
    const next = target?.floor ?? floors[(floors.indexOf(this.floor) + 1) % floors.length]!;
    this.liftArmed = false;
    this.dwell = 0;
    this.toFloor(next);
  }

  // ---------- frame ----------

  step(dt: number, now: number, keys: Set<string>) {
    const fo = this.floor;
    const out = fo === this.e.floors[0] && !this.isInside(fo, this.pos.x, this.pos.z);
    if (out !== this.showAll) {
      this.showAll = out;
      this.floorsShown();
    }
    // shortcut: a software renderer (under 10 fps for 5 frames) drops the trees, upgrade to instanced trees with a level of detail.
    this.slowFrames = dt > 0.1 ? this.slowFrames + 1 : 0;
    if (this.slowFrames > 5 && this.trees.visible) this.trees.visible = false;
    const k = (...codes: string[]) => (codes.some((c) => keys.has(c)) ? 1 : 0);
    let fwd = k("KeyW", "ArrowUp") - k("KeyS", "ArrowDown");
    let side = k("KeyD") - k("KeyA");
    this.yaw += (k("ArrowLeft") - k("ArrowRight")) * dt * 2; // keyboard-only players turn with the arrow keys
    const push = Math.hypot(this.stick.x, this.stick.y);
    if (push > 0.15) {
      fwd = -this.stick.y;
      side = this.stick.x;
    }
    const sprint = k("ShiftLeft", "ShiftRight") === 1 || push > 0.9; // the stick runs at its rim
    let moving = false;
    if (this.auto && (fwd || side)) {
      this.auto.done(); // the player takes over
      this.auto = null;
    }
    if (this.auto) {
      moving = this.followPath(now);
    } else {
      const len = Math.hypot(fwd, side);
      const target = len > 0 ? (sprint ? SPRINT : WALK * Math.min(1, len)) : 0;
      this.speed = THREE.MathUtils.damp(this.speed, target, 9, dt);
      if (len > 0) {
        const fx = -Math.sin(this.yaw);
        const fz = -Math.cos(this.yaw);
        const mx = (fx * fwd + Math.cos(this.yaw) * side) / len;
        const mz = (fz * fwd - Math.sin(this.yaw) * side) / len;
        let diff = Math.atan2(mx, mz) - this.heading;
        diff = Math.atan2(Math.sin(diff), Math.cos(diff));
        this.heading += diff * Math.min(1, dt * 10);
        const dx = mx * this.speed * dt;
        const dz = mz * this.speed * dt;
        if (!this.hits(fo, this.pos.x + dx, this.pos.z)) this.pos.x += dx;
        if (!this.hits(fo, this.pos.x, this.pos.z + dz)) this.pos.z += dz;
        moving = true;
      }
    }
    // Small jump.
    if (this.grounded && keys.has("Space")) {
      this.vy = JUMP;
      this.grounded = false;
    }
    if (!this.grounded) {
      this.vy -= GRAVITY * dt;
      this.jumpY += this.vy * dt;
      if (this.jumpY <= 0) {
        this.jumpY = 0;
        this.vy = 0;
        this.grounded = true;
      }
    }
    this.pos.y = fo.group.position.y + FLOOR_Y;
    this.player.position.set(this.pos.x, this.pos.y + this.jumpY, this.pos.z);
    this.player.rotation.y = this.heading;
    this.blob.position.set(this.pos.x, this.pos.y + 0.03, this.pos.z);
    this.blob.scale.setScalar(1 - Math.min(0.5, this.jumpY));
    this.animate(dt);
    this.camera(dt, now);
    this.sun.target.position.copy(this.pos);
    this.sun.position.copy(this.pos).add(new THREE.Vector3(-60, 90, 70));
    this.sky.position.copy(this.e.camera.position);
    if (this.stars.visible) this.stars.position.copy(this.e.camera.position);
    if (this.night !== this.nightTarget) {
      this.night = THREE.MathUtils.clamp(this.night + Math.sign(this.nightTarget - this.night) * dt * 0.8, 0, 1);
      this.applySky();
    }
    this.rings_(dt, now, moving);
  }

  private hits(fo: FloorObj, x: number, z: number) {
    if (this.blocked(fo, x, z)) return true;
    // Solid items (a published or awarded tender) block, ghosts do not.
    for (const o of this.e.items) {
      if (o.floor !== fo || RANK[o.mesh.state] < RANK.tender) continue;
      const r = Math.min(3, o.mesh.radius * o.mesh.group.scale.x * 0.6) + RADIUS;
      const p = o.mesh.group.position;
      if (Math.abs(p.x - x) < r && Math.abs(p.z - z) < r && Math.hypot(p.x - x, p.z - z) < r && Math.hypot(p.x - this.pos.x, p.z - this.pos.z) >= r) return true;
    }
    return false;
  }

  private followPath(now: number) {
    const a = this.auto!;
    let s = (Math.min(1, (now - a.t0) / a.ms) * a.total);
    let li = 0;
    while (li < a.legs.length - 1 && s > a.legs[li]!.len) s -= a.legs[li++]!.len;
    const leg = a.legs[li]!;
    if (leg.floor !== this.floor.f.floor) {
      const fo = this.e.floors.find((f) => f.f.floor === leg.floor)!;
      this.liftArmed = false;
      this.toFloor(fo);
    }
    let x = leg.pts[leg.pts.length - 1]!.x;
    let z = leg.pts[leg.pts.length - 1]!.z;
    for (let i = 1; i < leg.pts.length; i++) {
      const p = leg.pts[i - 1]!;
      const q = leg.pts[i]!;
      const d = Math.hypot(q.x - p.x, q.z - p.z);
      if (s <= d) {
        x = p.x + ((q.x - p.x) * s) / (d || 1);
        z = p.z + ((q.z - p.z) * s) / (d || 1);
        break;
      }
      s -= d;
    }
    const dx = x - this.pos.x;
    const dz = z - this.pos.z;
    if (Math.hypot(dx, dz) > 0.01) {
      let diff = Math.atan2(dx, dz) - this.heading;
      diff = Math.atan2(Math.sin(diff), Math.cos(diff));
      this.heading += diff * 0.25;
    }
    this.pos.x = x;
    this.pos.z = z;
    this.speed = a.total / (a.ms / 1000);
    if (now - a.t0 >= a.ms) {
      const done = a.done;
      this.auto = null;
      this.speed = 0;
      done();
      return false;
    }
    return true;
  }

  private animate(dt: number) {
    if (!this.mixer) return;
    const s = this.speed;
    const target = new Map<Clip, number>();
    if (s > 0.15) {
      const run = THREE.MathUtils.smoothstep(s, 3.2, 4.6);
      target.set("walk_neutral_01", 1 - run);
      target.set("run_neutral_01", run);
    } else target.set("idle_neutral_01", 1);
    let total = 0;
    for (const name of this.actions.keys()) {
      const w = THREE.MathUtils.damp(this.weights.get(name) ?? (name === "idle_neutral_01" ? 1 : 0), target.get(name) ?? 0, 8, dt);
      this.weights.set(name, w);
      total += w;
    }
    for (const [name, a] of this.actions) a.setEffectiveWeight(this.weights.get(name)! / Math.max(total, 1e-4));
    this.actions.get("walk_neutral_01")?.setEffectiveTimeScale(Math.max(0.4, s / 1.55));
    this.actions.get("run_neutral_01")?.setEffectiveTimeScale(Math.max(0.6, s / 3.7));
    this.mixer.update(dt);
  }

  /** Follow camera (follow-camera.ts), pulled in before walls. On foot the mouse alone turns it, as in the references. Only a scripted walk swings it behind the player. */
  private camera(dt: number, now: number) {
    const cam = this.e.camera;
    if (this.auto && now - this.lastLook > 1600) {
      let diff = this.heading + Math.PI - this.yaw;
      diff = Math.atan2(Math.sin(diff), Math.cos(diff));
      this.yaw += diff * Math.min(1, dt * 1.8);
    }
    const target = new THREE.Vector3(this.pos.x, this.pos.y + 1.6 + this.jumpY * 0.3, this.pos.z);
    if (!this.camInit) {
      this.focus.copy(target);
      this.camInit = true;
    } else this.focus.lerp(target, 1 - Math.exp(-10 * dt));
    const cp = Math.cos(this.pitch);
    const dir = new THREE.Vector3(Math.sin(this.yaw) * cp, Math.sin(this.pitch), Math.cos(this.yaw) * cp);
    const side = new THREE.Vector3(Math.cos(this.yaw), 0, -Math.sin(this.yaw)).multiplyScalar(0.35);
    const origin = this.focus.clone().add(side);
    // March back from the focus: stop before a wall cell that is under the wall top.
    const fo = this.floor;
    const want = this.camDist;
    let dist = want;
    for (let s = 0.3; s <= want; s += 0.15) {
      const p = origin.clone().addScaledVector(dir, s);
      if (p.y > fo.group.position.y + STOREY + 0.1) continue;
      if (this.isWall(fo, p.x, p.z)) {
        dist = Math.max(0.5, s - 0.3);
        break;
      }
    }
    const pos = origin.addScaledVector(dir, dist);
    pos.y = Math.max(pos.y, fo.group.position.y + 0.3);
    cam.position.copy(pos);
    cam.lookAt(this.focus.clone().add(side));
  }

  /** A wall cell of the plan (not a tree or the campus edge). */
  private isWall(fo: FloorObj, x: number, z: number) {
    const cm = CELL * fo.mpp;
    const gx = Math.floor((x + fo.w / 2) / cm);
    const gz = Math.floor((z + fo.h / 2) / cm);
    return gx >= 0 && gz >= 0 && gx < fo.gw && gz < fo.gh && fo.grid[gz * fo.gw + gx] === 1;
  }

  private rings_(dt: number, now: number, moving: boolean) {
    const pulse = 0.5 + 0.5 * Math.sin(now / 300);
    let inRing: Ring | null = null;
    for (const r of this.rings) {
      const on = r.floor.group.visible && (r.floor === this.floor || r.kind === "ticket");
      r.group.visible = on && (r.kind === "ticket" || (r.floor === this.floor && !!this.lift));
      if (r.floor !== this.floor) continue;
      if (Math.hypot(r.x - this.pos.x, r.z - this.pos.z) < RING_R) inRing = r;
      r.group.children[1]!.scale.y = 0.9 + 0.1 * pulse;
      r.group.children[1]!.visible = Math.hypot(r.x - this.pos.x, r.z - this.pos.z) > RING_R + 0.6; // no blue veil over the view in the ring
    }
    // After a ride the lift stays off until the player steps out of its ring.
    const raw = inRing;
    if (raw?.kind === "lift" && !this.liftArmed) inRing = null;
    if (raw?.kind !== "lift") this.liftArmed = true;
    if (inRing?.id !== this.ringId) this.dwell = 0;
    this.ringId = inRing?.id ?? null;
    if (inRing && !moving && this.grounded) {
      this.dwell += dt;
      if (this.dwell >= DWELL && this.dwell - dt < DWELL) {
        if (inRing.kind === "ticket") this.onRing(inRing.id);
        else this.ride();
      }
    } else this.dwell = 0;
    for (const r of this.rings) r.fill.scale.setScalar(r === inRing ? Math.max(0.001, Math.min(1, this.dwell / DWELL)) : 0.001);
    const lift = inRing?.kind === "lift";
    const next = lift ? this.liftTarget() : null;
    this.setPrompt(inRing ? (lift ? `E or wait: lift to ${next}` : "E: open evidence") : this.nearItemPrompt());
  }

  private liftTarget() {
    const floors = this.e.floors;
    const target = this.rings.find((r) => r.kind === "ticket" && r.mats[0]!.opacity > 0.9 && r.floor !== this.floor);
    return (target?.floor ?? floors[(floors.indexOf(this.floor) + 1) % floors.length]!).f.name;
  }

  /** The item in front of the player within 4 m. */
  itemInFront() {
    const fx = Math.sin(this.heading);
    const fz = Math.cos(this.heading);
    let best: TwinEngine["items"][number] | null = null;
    let bestD = 4;
    for (const o of this.e.items) {
      if (o.floor !== this.floor || o.mesh.state === "hidden") continue;
      const dx = o.mesh.group.position.x - this.pos.x;
      const dz = o.mesh.group.position.z - this.pos.z;
      const d = Math.max(0, Math.hypot(dx, dz) - o.mesh.radius * o.mesh.group.scale.x);
      if (d < bestD && (dx * fx + dz * fz) / (Math.hypot(dx, dz) || 1) > 0.5) {
        best = o;
        bestD = d;
      }
    }
    return best;
  }

  private nearItemPrompt() {
    const o = this.itemInFront();
    return o ? `E: inspect ${o.item.label.toLowerCase()}` : null;
  }

  roomHere() {
    const fo = this.floor;
    return roomAt(this.e.building.rooms, fo.f.floor, [this.pos.x / fo.w + 0.5, this.pos.z / fo.h + 0.5]);
  }

  // ---------- minimap ----------

  /** Round minimap that turns with the camera (yard minimap.ts): rooms by state, the target with its distance, the player. */
  drawMinimap(c: HTMLCanvasElement, target: { id: string } | null) {
    const g = c.getContext("2d");
    if (!g) return;
    const W = c.width;
    const R = W / 2;
    const S = (W / 150) * 1.0; // pixels per meter: about 150 m across
    const fo = this.floor;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, W, W);
    g.save();
    g.beginPath();
    g.arc(R, R, R - 1, 0, Math.PI * 2);
    g.clip();
    g.fillStyle = this.night > 0.5 ? "#1d2140" : "#eef3e8";
    g.fillRect(0, 0, W, W);
    g.translate(R, R);
    g.rotate(this.yaw);
    g.scale(S, S);
    g.translate(-this.pos.x, -this.pos.z);
    // Building outline (inside cells), the ink, then the rooms by state.
    g.globalAlpha = 0.95;
    g.drawImage(fo.mask, -fo.w / 2, -fo.h / 2, fo.w, fo.h);
    g.globalAlpha = 0.45;
    g.drawImage(fo.ink, -fo.w / 2, -fo.h / 2, fo.w, fo.h);
    g.globalAlpha = 1;
    for (const r of fo.rooms) {
      const st = this.e.roomStateOf(r.room_id);
      if (st === "hidden") continue;
      g.beginPath();
      r.polygon.forEach(([u, v], i) => (i ? g.lineTo((u! - 0.5) * fo.w, (v! - 0.5) * fo.h) : g.moveTo((u! - 0.5) * fo.w, (v! - 0.5) * fo.h)));
      g.closePath();
      g.fillStyle = STATE_COLOR[st] + "55";
      g.fill();
      g.strokeStyle = STATE_COLOR[st];
      g.lineWidth = 1.2 / S;
      g.stroke();
    }
    if (this.lift && this.e.floors.length > 1) {
      g.beginPath();
      g.arc(this.lift.x, this.lift.z, 2.2, 0, Math.PI * 2);
      g.strokeStyle = "#8f88cc";
      g.lineWidth = 2 / S;
      g.stroke();
    }
    g.restore();
    // Target: the ticket ring, or the lift when the ring is on another floor. Clamped to the rim.
    const tp = target && this.targetPoint(target.id);
    if (tp) {
      const { viaLift } = tp;
      const dx = tp.x - this.pos.x;
      const dz = tp.z - this.pos.z;
      const c0 = Math.cos(this.yaw);
      const s0 = Math.sin(this.yaw);
      let px = R + (dx * c0 - dz * s0) * S;
      let py = R + (dx * s0 + dz * c0) * S;
      const d = Math.hypot(px - R, py - R);
      const edge = R - 14;
      if (d > edge) {
        px = R + ((px - R) / d) * edge;
        py = R + ((py - R) / d) * edge;
      }
      const pulse = 7 + Math.sin(performance.now() / 200) * 2.5;
      g.beginPath();
      g.arc(px, py, pulse, 0, Math.PI * 2);
      g.fillStyle = "rgba(74,144,240,0.3)";
      g.fill();
      g.beginPath();
      g.arc(px, py, 4.5, 0, Math.PI * 2);
      g.fillStyle = C.primary;
      g.fill();
      g.strokeStyle = "#fff";
      g.lineWidth = 1.5;
      g.stroke();
      // The 120 px touch minimap has no room for the prefix. Its ticket line says "lift".
      const label = viaLift && R >= 80 ? `Lift · ${tp.m} m` : `${tp.m} m`;
      g.font = `600 12px "JetBrains Mono Variable", ui-monospace, monospace`;
      g.textAlign = "center";
      const w = g.measureText(label).width;
      // Keep the label inside the round map: its x stays within the chord at its height (the text box is about y - 10 to y + 3).
      const fit = (y: number) => {
        const half = Math.sqrt(Math.max(0, (R - 5) ** 2 - Math.max((y - 10 - R) ** 2, (y + 3 - R) ** 2)));
        return half < w / 2 ? R : Math.min(Math.max(px, R - half + w / 2), R + half - w / 2);
      };
      const onArrow = (x: number, y: number) => Math.abs(x - R) < w / 2 + 10 && y + 3 > R - 11 && y - 10 < R + 11;
      // The label goes toward the centre, except near the centre, where it moves away. It never covers the player arrow.
      const away = Math.hypot(px - R, py - R) < 24;
      let ty = py > R !== away ? py - 11 : py + 19;
      if (onArrow(fit(ty), ty)) ty = ty < py ? py + 19 : py - 11;
      const tx = fit(ty);
      g.lineWidth = 3;
      g.strokeStyle = "#fff";
      g.strokeText(label, tx, ty);
      g.fillStyle = C.ink;
      g.fillText(label, tx, ty);
    }
    // Player arrow: the body heading in the turned map.
    g.translate(R, R);
    g.rotate(this.yaw + Math.PI - this.heading);
    g.beginPath();
    g.moveTo(0, -9);
    g.lineTo(6.5, 7);
    g.lineTo(0, 3);
    g.lineTo(-6.5, 7);
    g.closePath();
    g.fillStyle = C.primary;
    g.strokeStyle = "#fff";
    g.lineWidth = 2;
    g.fill();
    g.stroke();
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.beginPath();
    g.arc(R, R, R - 1.5, 0, Math.PI * 2);
    g.strokeStyle = C.primary;
    g.lineWidth = 3;
    g.stroke();
  }

  /** Where the ticket ring is, or the lift when the ring is on another floor, and its distance in whole meters. */
  targetPoint(id: string) {
    const ring = this.ringOf(id);
    if (!ring) return null;
    const viaLift = ring.floor !== this.floor && !!this.lift;
    const x = viaLift ? this.lift!.x : ring.x;
    const z = viaLift ? this.lift!.z : ring.z;
    return { x, z, viaLift, m: Math.round(Math.hypot(x - this.pos.x, z - this.pos.z)) };
  }

  state(): GameState {
    const fo = this.floor;
    const outside = fo === this.e.floors[0] && !this.isInside(fo, this.pos.x, this.pos.z);
    return { loaded: this.loaded, floor: fo.f.floor, x: +this.pos.x.toFixed(2), z: +this.pos.z.toFixed(2), outside, night: this.nightTarget === 1, flashlight: this.flashlight, ring: this.ringId, walking: !!this.auto, prompt: this.prompt, yaw: +this.yaw.toFixed(4) };
  }

  private isInside(fo: FloorObj, x: number, z: number) {
    const cm = CELL * fo.mpp;
    const gx = Math.floor((x + fo.w / 2) / cm);
    const gz = Math.floor((z + fo.h / 2) / cm);
    return gx >= 0 && gz >= 0 && gx < fo.gw && gz < fo.gh && fo.inside[gz * fo.gw + gx] === 1;
  }

  dispose() {
    this.root.removeFromParent();
    for (const r of this.rings) r.group.removeFromParent();
    this.mixer?.stopAllAction();
    void this.model;
  }
}
