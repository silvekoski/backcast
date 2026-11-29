// The 3D twin engine: one canvas texture per floor, walls raised from the walls layer, procedural items,
// a homography hit test, top, orbit and walk cameras. WebGPU when the browser has it, WebGL 2 otherwise.
import * as THREE from "three/webgpu";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { TwinBuilding, TwinFloor, TwinItem, TwinRoom } from "@/types/backcast";
import { apply, invert, solve, type Point } from "./homography";
import { applyState, buildItem, makeMaterials, type ItemMesh, type Materials } from "./items";
import { Game } from "./game";
import { bounds, centroid, cutDoors, insideMask, itemState, placeItems, RANK, roomAt, roomState, wallBoxes, type ItemState } from "./model";

export type View = "top" | "orbit" | "walk";
export type FloorSel = number | "all";

// Kit tokens (ui/src/index.css). Canvas and three.js need literal colors.
export const C = { ink: "#1c1a33", paper: "#fdfcff", bg: "#eeecf8", primary: "#4a90f0", good: "#2f8a3e", muted: "#67638a", border: "#e5e2f4" };

// shortcut: plans without a scale get 0.2 m per pixel (a 7.2 m column grid is about 36 px in the Noodi plans), use meters_per_unit when the export has it.
const DEFAULT_MPP = 0.2;
export const CELL = 2; // walls layer pixels per wall cell
export const WALL_H = 3.0;
const ITEM_SCALE = { overview: 4, walk: 1.25 };
const TOP_PHI = 0;
/** A phone or a tablet: a lower pixel ratio, WebGL 2 and fewer trees, for about 30 fps on a mid-range phone. */
export const COARSE = matchMedia("(pointer: coarse)").matches;
const ORBIT_PHI = 0.95;

export interface EngineHooks {
  hover(room: TwinRoom | null, x: number, y: number): void;
  select(room: TwinRoom, itemId?: string, tab?: "items" | "evidence"): void;
  lock(locked: boolean): void;
  /** The WebGPU device was lost: the caller rebuilds the engine on WebGL 2. */
  lost(): void;
  /** The game moved the player to another floor (lift). */
  floor?(floor: number): void;
}

// three r181 leaves some popErrorScope promises without a catch. They reject after a device loss, which the WebGL 2 rebuild handles.
window.addEventListener("unhandledrejection", (e) => {
  if (String((e.reason as Error | undefined)?.message ?? e.reason).includes("popErrorScope")) e.preventDefault();
});

export interface FloorObj {
  f: TwinFloor;
  group: THREE.Group;
  plane: THREE.Mesh;
  slab: THREE.Mesh;
  /** 1 for the cells inside the building outline. */
  inside: Uint8Array;
  /** The inside cells as a white canvas (minimap, game floor mask). */
  mask: HTMLCanvasElement;
  /** Entrances cut into the ground floor walls (local meters, outward normal). */
  doors: { x: number; z: number; nx: number; nz: number }[];
  w: number;
  h: number;
  mpp: number;
  canvas: HTMLCanvasElement;
  ctx: CanvasRenderingContext2D;
  tex: THREE.CanvasTexture;
  ink: HTMLCanvasElement;
  shadow: HTMLCanvasElement;
  grid: Uint8Array;
  gw: number;
  gh: number;
  rooms: TwinRoom[];
  toScreenInv: ReturnType<typeof invert>;
}

export interface ItemObj {
  item: TwinItem;
  room: TwinRoom;
  floor: FloorObj;
  at: Point;
  mesh: ItemMesh;
  halo: THREE.Mesh;
  label: HTMLDivElement | null;
  labelSize: [number, number] | null;
}

interface Pose {
  target: THREE.Vector3;
  radius: number;
  phi: number;
  theta: number;
}

const loadImage = (url: string) =>
  new Promise<HTMLImageElement>((res, rej) => {
    const img = new Image();
    img.onload = () => res(img);
    img.onerror = () => rej(new Error(`Image did not load: ${url}`));
    img.src = url;
  });

const area = (poly: number[][]) => {
  const b = bounds(poly);
  return (b.x1 - b.x0) * (b.y1 - b.y0);
};

const canvasOf = (w: number, h: number) => {
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w));
  c.height = Math.max(1, Math.round(h));
  return c;
};

/** The image in one color, keeping its alpha (Stoa sheet-painter `tinted`). */
const tinted = (img: CanvasImageSource, color: string, w: number, h: number) => {
  const c = canvasOf(w, h);
  const x = c.getContext("2d")!;
  x.drawImage(img, 0, 0, c.width, c.height);
  x.globalCompositeOperation = "source-in";
  x.fillStyle = color;
  x.fillRect(0, 0, c.width, c.height);
  return c;
};


const STATE_FILL: Record<ItemState, string | null> = {
  hidden: null,
  predicted: "rgba(143,136,204,0.10)",
  signal: "rgba(74,144,240,0.10)",
  tender: "rgba(74,144,240,0.22)",
  awarded: "rgba(47,138,62,0.16)",
};
export const STATE_COLOR: Record<ItemState, string> = {
  hidden: "#d9d6ea",
  predicted: "#b9b3e3",
  signal: "#9cc2f6",
  tender: C.primary,
  awarded: C.good,
};

export class TwinEngine {
  readonly ready: Promise<void>;
  backend = "WebGL 2";
  private renderer!: THREE.WebGPURenderer;
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(35, 1, 1, 6000);
  private controls!: OrbitControls;
  private mats: Materials;
  floors: FloorObj[] = [];
  items: ItemObj[] = [];
  lights: THREE.Light[] = [];
  game: Game | null = null;
  /** The ticket that the minimap points to. */
  gameTarget: { id: string } | null = null;
  private roomStates = new Map<string, ItemState>();
  private day = "0000-00-00";
  private floorSel: FloorSel = 1;
  private view: View = "top";
  private lastOverview: View = "top";
  private hovered: TwinRoom | null = null;
  private selected: string | null = null;
  private pointer: { x: number; y: number; inside: boolean } = { x: 0, y: 0, inside: false };
  private down: { x: number; y: number; t: number } | null = null;
  private tween: { from: Pose; to: Pose; t0: number; ms: number; done: () => void } | null = null;
  private keys = new Set<string>();
  private disposed = false;
  private last = performance.now();
  private size = { w: 1, h: 1 };
  private inset = 0;
  private fps = 0;
  private paints = 0;
  // Hover and selection outlines are small meshes over the floor, so a hover change never repaints a floor canvas.
  private outlines: Partial<Record<"hover" | "sel", THREE.Mesh>> = {};
  private outlineMats = {
    hover: new THREE.MeshBasicMaterial({ color: C.primary, transparent: true, opacity: 0.7, depthWrite: false, side: THREE.DoubleSide }),
    sel: new THREE.MeshBasicMaterial({ color: C.primary, transparent: true, opacity: 1, depthWrite: false, side: THREE.DoubleSide }),
  };
  private resize: ResizeObserver;
  private off: (() => void)[] = [];
  minimap: HTMLCanvasElement | null = null;

  constructor(
    private host: HTMLElement,
    private labels: HTMLElement,
    readonly building: TwinBuilding,
    private data: TwinItem[],
    private url: (file: string) => string,
    readonly hooks: EngineHooks,
    opts: { webgl?: boolean; floor?: FloorSel; day?: string } = {},
  ) {
    if (opts.floor !== undefined) this.floorSel = opts.floor;
    if (opts.day) this.day = opts.day;
    this.mats = makeMaterials(C);
    // WebGPU on phones still fails on many drivers, so phones take WebGL 2 (the safe default).
    this.renderer = new THREE.WebGPURenderer({ antialias: true, forceWebGL: !!opts.webgl || COARSE });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, COARSE ? 1.5 : 2));
    this.renderer.setClearColor(C.bg, 1);
    // Headless Chromium on SwiftShader drops its WebGPU device after a few frames. Fall back instead of a blank view.
    this.renderer.onDeviceLost = (info: { api: string; message: string }) => {
      console.warn(`Twin: the ${info.api} device was lost (${info.message}). Switching to WebGL 2.`);
      if (!this.disposed) hooks.lost();
    };
    const canvas = this.renderer.domElement;
    canvas.className = "block size-full touch-none outline-none";
    canvas.tabIndex = 0;
    canvas.setAttribute("aria-label", "3D model of the building. Drag to move, wheel to zoom.");
    host.prepend(canvas);
    this.resize = new ResizeObserver(() => this.fit());
    this.resize.observe(host);
    this.ready = this.init();
  }

  private async init() {
    await this.renderer.init();
    if (this.disposed) return;
    const backend = this.renderer.backend as { isWebGPUBackend?: boolean };
    this.backend = backend.isWebGPUBackend ? "WebGPU" : "WebGL 2";

    const hemi = new THREE.HemisphereLight("#ffffff", "#d6d2ec", 2.2);
    const sun = new THREE.DirectionalLight("#ffffff", 1.6);
    sun.position.set(1, 1.6, -1); // top right of the plan, as the baked shadows
    this.scene.add(hemi, sun);
    this.lights = [hemi, sun];

    await document.fonts?.load(`600 32px "Inter Variable"`).catch(() => undefined);
    await Promise.all(this.building.floors.map((f) => this.addFloor(f)));
    if (this.disposed) return;
    this.floors.sort((a, b) => a.f.floor - b.f.floor);
    this.addGround();
    this.addItems();
    this.setDate(this.day);
    this.paintAll();
    this.addControls();
    this.bindInput();
    this.fit();
    this.setFloor(this.floorSel, false);
    this.home(false);
    this.renderer.setAnimationLoop(() => this.frame());
  }

  // ---------- building ----------

  private async addFloor(f: TwinFloor) {
    const [ink, walls] = await Promise.all([loadImage(this.url(f.ink_image)), loadImage(this.url(f.walls_image))]);
    const mpp = f.meters_per_unit ?? DEFAULT_MPP;
    const w = f.width_px * mpp;
    const h = f.height_px * mpp;
    // One canvas per floor holds paper, room tints, the soft wall shadow and the ink.
    const k = Math.min(2.5, 2048 / Math.max(f.width_px, f.height_px));
    const canvas = canvasOf(f.width_px * k, f.height_px * k);
    const ctx = canvas.getContext("2d")!;
    const pxPerM = canvas.width / w;
    const shade = tinted(walls, "#000", canvas.width, canvas.height);
    const shadow = canvasOf(canvas.width, canvas.height);
    const sx = shadow.getContext("2d")!;
    sx.filter = `blur(${(0.7 * pxPerM).toFixed(1)}px)`;
    sx.globalAlpha = 0.32;
    sx.drawImage(shade, -1.6 * pxPerM, 1.6 * pxPerM); // light from the top right: the shadow falls to the bottom left
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = Math.min(16, this.renderer.getMaxAnisotropy() || 4); // walk mode sees the floor at grazing angles

    const group = new THREE.Group();
    group.userData.floor = f.floor;
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, alphaTest: 0.5 }));
    plane.rotation.x = -Math.PI / 2;
    plane.position.y = 0.02;
    // The slab top stays 0.1 m under the plan plane, so the two never fight for depth from far away.
    const slab = new THREE.Mesh(new THREE.BoxGeometry(w, 0.5, h), new THREE.MeshStandardMaterial({ color: "#dcd8ef", roughness: 1 }));
    slab.position.y = -0.33;
    slab.visible = false; // the plan sheet frame reads as a slab around the building: the outline floor replaces it
    group.add(slab, plane);

    // Walls: the walls layer at one cell per CELL pixels, alpha above the threshold is a wall.
    const gw = Math.ceil(f.width_px / CELL);
    const gh = Math.ceil(f.height_px / CELL);
    const small = canvasOf(gw, gh).getContext("2d", { willReadFrequently: true })!;
    small.drawImage(walls, 0, 0, gw, gh);
    const px = small.getImageData(0, 0, gw, gh).data;
    const alpha = new Uint8Array(gw * gh);
    for (let i = 0; i < gw * gh; i++) alpha[i] = px[i * 4 + 3]!;
    const inside = insideMask((i) => alpha[i]!, gw, gh);
    // Close the outer wall: an inside cell next to an outside cell is a wall, so the building reads as one block from outside.
    for (let i = 0; i < gw * gh; i++) {
      const x = i % gw;
      if (inside[i] && (x === 0 || x === gw - 1 || i < gw || i >= gw * (gh - 1) || !inside[i - 1] || !inside[i + 1] || !inside[i - gw] || !inside[i + gw])) alpha[i] = 255;
    }
    const cm = CELL * mpp;
    // The ground floor gets four entrances (2 m either side of the line, 4 m deep) on the lines through its largest room.
    let doors: FloorObj["doors"] = [];
    if (f.floor === Math.min(...this.building.floors.map((x) => x.floor))) {
      const big = this.building.rooms.filter((r) => r.floor === f.floor).sort((a, b) => area(b.polygon) - area(a.polygon))[0];
      const [cu, cv] = big ? centroid(big.polygon) : [0.5, 0.5];
      const gx = Math.round(cu * gw);
      const gy = Math.round(cv * gh);
      const cells = cutDoors(alpha, inside, gw, gh, [
        { axis: "row", at: gy, from: -1 },
        { axis: "row", at: gy, from: 1 },
        { axis: "col", at: gx, from: 1 },
        { axis: "col", at: gx, from: -1 },
      ], Math.round(2 / cm), Math.round(4 / cm));
      doors = cells.map((d) => ({ x: (d.cx + 0.5) * cm - w / 2, z: (d.cy + 0.5) * cm - h / 2, nx: d.nx, nz: d.ny }));
    }
    const { grid, boxes } = wallBoxes((i) => alpha[i]!, gw, gh);
    const mask = canvasOf(gw, gh);
    const mctx = mask.getContext("2d")!;
    const mimg = mctx.createImageData(gw, gh);
    for (let i = 0; i < gw * gh; i++) {
      mimg.data.set([253, 252, 255, inside[i] ? 255 : 0], i * 4);
    }
    mctx.putImageData(mimg, 0, 0);
    const wallMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ color: "#b8b3d6", roughness: 0.9 }), Math.max(1, boxes.length));
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    boxes.forEach(([x0, y0, x1, y1], i) => {
      m.compose(new THREE.Vector3(((x0 + x1) / 2) * cm - w / 2, WALL_H / 2, ((y0 + y1) / 2) * cm - h / 2), q, new THREE.Vector3((x1 - x0) * cm, WALL_H, (y1 - y0) * cm));
      wallMesh.setMatrixAt(i, m);
    });
    wallMesh.count = boxes.length;
    wallMesh.userData.walls = boxes.length;
    group.add(wallMesh);
    this.scene.add(group);

    this.floors.push({
      f,
      group,
      plane,
      slab,
      inside,
      mask,
      doors,
      w,
      h,
      mpp,
      canvas,
      ctx,
      tex,
      ink: tinted(ink, C.ink, canvas.width, canvas.height),
      shadow,
      grid,
      gw,
      gh,
      rooms: this.building.rooms.filter((r) => r.floor === f.floor),
      toScreenInv: null,
    });
  }

  private addGround() {
    const f = this.floors[0];
    if (!f) return;
    // A soft shadow of the whole stack on the ground, baked once into a small canvas.
    const c = canvasOf(256, 256);
    const x = c.getContext("2d")!;
    x.filter = "blur(18px)";
    x.fillStyle = "rgba(28,26,51,0.28)";
    x.fillRect(48, 48, 160, 160);
    const tex = new THREE.CanvasTexture(c);
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(f.w * 1.6, f.h * 1.6), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false }));
    ground.rotation.x = -Math.PI / 2;
    ground.position.set(-0.04 * f.w, -0.6, 0.04 * f.h);
    this.scene.add(ground);
  }

  private planToLocal(fo: FloorObj, [u, v]: Point) {
    return { x: (u - 0.5) * fo.w, z: (v - 0.5) * fo.h };
  }

  private localToPlan(fo: FloorObj, x: number, z: number): Point {
    return [x / fo.w + 0.5, z / fo.h + 0.5];
  }

  private addItems() {
    const byRoom = new Map<string, TwinItem[]>();
    for (const it of this.data) byRoom.set(it.room_id, [...(byRoom.get(it.room_id) ?? []), it]);
    for (const room of this.building.rooms) {
      const fo = this.floors.find((f) => f.f.floor === room.floor);
      const list = byRoom.get(room.room_id) ?? [];
      if (!fo) continue;
      const places = placeItems(room.polygon, list.length, fo.w / fo.h);
      list.forEach((item, i) => {
        const at = places[i]!;
        const mesh = buildItem(item.item_class, this.mats);
        const { x, z } = this.planToLocal(fo, at);
        mesh.group.position.set(x, 0, z);
        mesh.group.rotation.y = 0;
        const halo = new THREE.Mesh(new THREE.RingGeometry(1, 1.25, 40), new THREE.MeshBasicMaterial({ color: C.primary, transparent: true, opacity: 0.5, depthWrite: false }));
        halo.rotation.x = -Math.PI / 2;
        halo.position.set(x, 0.06, z);
        halo.visible = false;
        fo.group.add(mesh.group, halo);
        this.items.push({ item, room, floor: fo, at, mesh, halo, label: null, labelSize: null });
      });
    }
    this.scaleItems();
  }

  private scaleItems() {
    const s = this.view === "walk" ? ITEM_SCALE.walk : ITEM_SCALE.overview;
    for (const o of this.items) {
      o.mesh.group.scale.setScalar(s);
      const r = Math.max(0.8, o.mesh.radius) * s;
      o.halo.scale.setScalar(r);
    }
  }

  // ---------- painting ----------

  private paint(fo: FloorObj) {
    const { ctx, canvas } = fo;
    this.paints++;
    const W = canvas.width;
    const H = canvas.height;
    const pxPerM = W / fo.w;
    const path = (poly: number[][]) => {
      ctx.beginPath();
      poly.forEach(([u, v], i) => (i ? ctx.lineTo(u! * W, v! * H) : ctx.moveTo(u! * W, v! * H)));
      ctx.closePath();
    };
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    ctx.fillStyle = C.paper;
    ctx.fillRect(0, 0, W, H);
    for (const r of fo.rooms) {
      const fill = STATE_FILL[this.roomStates.get(r.room_id) ?? "hidden"];
      if (!fill) continue;
      path(r.polygon);
      ctx.fillStyle = fill;
      ctx.fill();
    }
    ctx.drawImage(fo.shadow, 0, 0);
    // Contact shadows of the items, baked with the floor, so no shadow map is needed.
    const s = this.view === "walk" ? ITEM_SCALE.walk : ITEM_SCALE.overview;
    for (const o of this.items) {
      if (o.floor !== fo || o.mesh.state === "hidden") continue;
      const r = Math.max(0.6, o.mesh.radius) * s * pxPerM;
      const g = ctx.createRadialGradient(o.at[0] * W - 0.25 * r, o.at[1] * H + 0.25 * r, 0, o.at[0] * W - 0.25 * r, o.at[1] * H + 0.25 * r, r * 1.3);
      const a = o.mesh.state === "predicted" ? 0.08 : o.mesh.state === "signal" ? 0.12 : 0.26;
      g.addColorStop(0, `rgba(28,26,51,${a})`);
      g.addColorStop(1, "rgba(28,26,51,0)");
      ctx.fillStyle = g;
      ctx.fillRect(o.at[0] * W - 1.6 * r, o.at[1] * H - 1.6 * r, 3.2 * r, 3.2 * r);
    }
    // The plan has about 5 px per metre, so at eye height the ink is a smear: walk mode draws it fainter.
    ctx.globalAlpha = this.view === "walk" ? 0.1 : 0.16; // the scan only as a faint trace: the raised walls carry the plan
    ctx.drawImage(fo.ink, 0, 0);
    ctx.globalAlpha = 1;
    for (const r of fo.rooms) {
      const st = this.roomStates.get(r.room_id) ?? "hidden";
      if (RANK[st] < RANK.signal) continue;
      path(r.polygon);
      ctx.setLineDash(st === "signal" ? [10, 8] : []);
      ctx.lineWidth = 0.4 * pxPerM;
      ctx.strokeStyle = st === "awarded" ? C.good : C.primary;
      ctx.stroke();
    }
    ctx.setLineDash([]);
    // Room names fitted to the room, with a paper halo so the ink does not hide them.
    for (const r of fo.rooms) {
      const b = bounds(r.polygon);
      const [cu, cv] = centroid(r.polygon);
      const rw = (b.x1 - b.x0) * W;
      const rh = (b.y1 - b.y0) * H;
      let size = Math.min(rh * 0.22, 5 * pxPerM);
      ctx.font = `600 ${size}px "Inter Variable", sans-serif`;
      const tw = ctx.measureText(r.label).width;
      if (tw > rw * 0.85) size *= (rw * 0.85) / tw;
      if (size < 6) continue;
      ctx.font = `600 ${size}px "Inter Variable", sans-serif`;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.lineJoin = "round";
      ctx.lineWidth = size * 0.35;
      ctx.strokeStyle = C.paper;
      const y = cv * H - rh * 0.3;
      ctx.strokeText(r.label, cu * W, y);
      ctx.fillStyle = C.ink;
      ctx.fillText(r.label, cu * W, y);
    }
    // Only the building outline is floor: the hatching, dimension lines and sheet frame outside it go (alpha test).
    ctx.globalCompositeOperation = "destination-in";
    ctx.drawImage(fo.mask, 0, 0, W, H);
    ctx.globalCompositeOperation = "source-over";
    fo.tex.needsUpdate = true;
  }

  private paintAll() {
    for (const fo of this.floors) this.paint(fo);
  }

  // ---------- state ----------

  setDate(day: string) {
    this.day = day;
    if (!this.floors.length) return;
    const dirty = new Set<FloorObj>();
    for (const o of this.items) {
      const s = itemState(o.item, day);
      if (s === o.mesh.state) continue;
      applyState(o.mesh, s, this.mats);
      o.halo.visible = s === "tender";
      dirty.add(o.floor);
      this.syncLabel(o);
    }
    const byRoom = new Map<string, TwinItem[]>();
    for (const it of this.data) byRoom.set(it.room_id, [...(byRoom.get(it.room_id) ?? []), it]);
    for (const r of this.building.rooms) {
      const s = roomState(byRoom.get(r.room_id) ?? [], day);
      if (this.roomStates.get(r.room_id) !== s) {
        this.roomStates.set(r.room_id, s);
        const fo = this.floors.find((f) => f.f.floor === r.floor);
        if (fo) dirty.add(fo);
      }
    }
    for (const fo of dirty) this.paint(fo);
  }

  roomStateOf(roomId: string): ItemState {
    return this.roomStates.get(roomId) ?? "hidden";
  }

  private syncLabel(o: ItemObj) {
    if (o.mesh.state === "awarded" && o.item.timeline.winner) {
      if (!o.label) {
        o.label = document.createElement("div");
        o.label.className =
          "pointer-events-none absolute left-0 top-0 max-w-56 truncate rounded-md border border-[color-mix(in_oklch,var(--good)_40%,white)] bg-white/95 px-1.5 py-0.5 text-[11px] font-medium text-good shadow-sm will-change-transform";
        o.label.textContent = o.item.timeline.winner;
        o.label.title = `Winner: ${o.item.timeline.winner}`;
        this.labels.append(o.label);
      }
    } else if (o.label) {
      o.label.remove();
      o.label = null;
    }
  }

  setSelected(roomId: string | null) {
    this.selected = roomId;
    this.outline("sel", this.building.rooms.find((x) => x.room_id === roomId) ?? null);
  }

  /** A flat band along the room outline, laid over the floor texture. */
  private outline(kind: "hover" | "sel", room: TwinRoom | null) {
    let m = this.outlines[kind];
    if (!m) {
      // One mesh per kind with a buffer for the largest room: a hover change rewrites the buffer and builds no new render object.
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(Math.max(4, ...this.building.rooms.map((r) => r.polygon.length)) * 18), 3));
      m = new THREE.Mesh(g, this.outlineMats[kind]);
      m.position.y = WALL_H + 0.05; // on the wall tops: walls stand on the room outlines and would hide a band on the floor
      m.renderOrder = 2;
      m.frustumCulled = false; // the bounds change with each room
      this.outlines[kind] = m;
    }
    const fo = room && this.floors.find((f) => f.f.floor === room.floor);
    m.visible = !!fo;
    if (!room || !fo) return;
    const hw = (kind === "sel" ? 1.2 : 0.8) / 2;
    const pts = room.polygon.map((p) => this.planToLocal(fo, [p[0]!, p[1]!]));
    const pos: number[] = [];
    pts.forEach((a, i) => {
      const b = pts[(i + 1) % pts.length]!;
      const len = Math.hypot(b.x - a.x, b.z - a.z);
      if (len < 1e-6) return;
      const dx = (b.x - a.x) / len;
      const dz = (b.z - a.z) / len;
      // Square caps (each segment runs on by half the width) fill the corners.
      const [ax, az, bx, bz, nx, nz] = [a.x - dx * hw, a.z - dz * hw, b.x + dx * hw, b.z + dz * hw, -dz * hw, dx * hw];
      pos.push(ax + nx, 0, az + nz, ax - nx, 0, az - nz, bx + nx, 0, bz + nz, bx + nx, 0, bz + nz, ax - nx, 0, az - nz, bx - nx, 0, bz - nz);
    });
    const attr = m.geometry.getAttribute("position") as THREE.BufferAttribute;
    (attr.array as Float32Array).set(pos);
    attr.needsUpdate = true;
    m.geometry.setDrawRange(0, pos.length / 3);
    if (m.parent !== fo.group) fo.group.add(m);
  }

  setFloor(sel: FloorSel, animate = true) {
    const changed = sel !== this.floorSel; // flyTo already switched the floor: do not undo its flight with home()
    this.floorSel = sel;
    if (!this.floors.length) return;
    const span = Math.max(...this.floors.map((f) => Math.max(f.w, f.h)));
    this.floors.forEach((fo, i) => {
      fo.group.visible = sel === "all" || fo.f.floor <= sel;
      fo.group.position.y = sel === "all" ? i * span * 0.16 : fo.f.elevation_m;
    });
    if (animate && changed && this.view !== "walk") this.home(true);
    // In walk mode a floor change moves the player to the same spot on the new floor.
    const to = this.floors.find((f) => f.f.floor === sel);
    if (this.view === "walk" && to && this.game && to !== this.game.floor) this.game.toFloor(to);
  }

  get floor() {
    return this.floorSel;
  }

  private visibleFloors() {
    return this.floors.filter((f) => f.group.visible).reverse();
  }

  // ---------- camera ----------

  private addControls() {
    const c = new OrbitControls(this.camera, this.renderer.domElement);
    c.enableDamping = true;
    c.dampingFactor = 0.12;
    c.zoomToCursor = true;
    c.screenSpacePanning = true;
    c.minDistance = 6;
    this.controls = c;
    this.applyControlMode();
  }

  private applyControlMode() {
    const c = this.controls;
    const top = this.view === "top";
    c.enabled = this.view !== "walk" && !this.tween;
    c.minPolarAngle = 0;
    c.maxPolarAngle = top ? TOP_PHI : 1.35;
    c.mouseButtons = top
      ? { LEFT: THREE.MOUSE.PAN, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.ROTATE }
      : { LEFT: THREE.MOUSE.ROTATE, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.PAN };
    c.touches = top ? { ONE: THREE.TOUCH.PAN, TWO: THREE.TOUCH.DOLLY_ROTATE } : { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_PAN };
  }

  private pose(): Pose {
    const off = this.camera.position.clone().sub(this.controls.target);
    const s = new THREE.Spherical().setFromVector3(off);
    return { target: this.controls.target.clone(), radius: s.radius, phi: s.phi, theta: s.theta };
  }

  private setPose(p: Pose) {
    const s = new THREE.Spherical(p.radius, Math.max(1e-4, p.phi), p.theta);
    this.controls.target.copy(p.target);
    this.camera.position.copy(p.target).add(new THREE.Vector3().setFromSpherical(s));
    this.camera.lookAt(p.target);
  }

  /** Distance that fits a w by h box (meters) in the view. */
  private fitDistance(w: number, h: number, phi: number) {
    const v = THREE.MathUtils.degToRad(this.camera.fov) / 2;
    const hv = Math.atan(Math.tan(v) * this.camera.aspect);
    const d = Math.max(h / 2 / Math.tan(v), w / 2 / Math.tan(hv));
    // Keep the plan clear of the mode bar on top and the time strip at the bottom (about 170 px).
    const room = this.size.h / Math.max(200, this.size.h - 170);
    return d * room * (1.04 + 0.2 * Math.sin(phi));
  }

  private go(to: Pose, animate: boolean, ms = 900) {
    return new Promise<void>((done) => {
      if (!animate || !this.controls) {
        this.tween = null;
        if (this.controls) {
          this.setPose(to);
          this.applyControlMode();
        }
        done();
        return;
      }
      this.tween = { from: this.pose(), to, t0: performance.now(), ms, done };
      this.applyControlMode();
    });
  }

  private phiFor(view: View) {
    return view === "top" ? 1e-4 : ORBIT_PHI;
  }

  /** Frame the visible floors. */
  home(animate = true) {
    if (!this.floors.length) return Promise.resolve();
    return this.go(this.fitPose(this.phiFor(this.lastOverview), this.lastOverview === "top" ? 0 : -0.55), animate);
  }

  /**
   * Pose at (phi, theta) whose view holds the visible floors (slab to wall top) inside the screen less the margins (CSS px).
   * Projects the floor corners and corrects the radius and the target a few times, so the framing is tight at any angle.
   */
  private fitPose(phi: number, theta: number, m = { top: 64, bottom: 124, side: 24 }): Pose {
    const sel = this.floorSel === "all" ? this.visibleFloors() : this.visibleFloors().slice(0, 1);
    const pts = sel.flatMap((f) =>
      [-0.5, 0.5].flatMap((sx) => [-0.5, 0.5].flatMap((sz) => [0, WALL_H].map((dy) => new THREE.Vector3(sx * f.w, f.group.position.y + dy, sz * f.h)))),
    );
    const box = new THREE.Box3().setFromPoints(pts);
    const target = box.getCenter(new THREE.Vector3());
    if (sel.length === 1) target.y = sel[0]!.group.position.y;
    let radius = box.getSize(new THREE.Vector3()).length() * 1.5;
    const { w, h } = this.size;
    const fx = [-1 + (2 * m.side) / w, 1 - (2 * m.side) / w];
    const fy = [-1 + (2 * m.bottom) / h, 1 - (2 * m.top) / h];
    const saved = this.pose();
    const v = new THREE.Vector3();
    const right = new THREE.Vector3();
    const up = new THREE.Vector3();
    for (let k = 0; k < 8; k++) {
      this.setPose({ target, radius, phi, theta });
      this.camera.updateMatrixWorld();
      let [x0, x1, y0, y1] = [Infinity, -Infinity, Infinity, -Infinity];
      for (const p of pts) {
        v.copy(p).project(this.camera);
        [x0, x1, y0, y1] = [Math.min(x0, v.x), Math.max(x1, v.x), Math.min(y0, v.y), Math.max(y1, v.y)];
      }
      const half = radius * Math.tan(THREE.MathUtils.degToRad(this.camera.fov) / 2);
      right.setFromMatrixColumn(this.camera.matrixWorld, 0);
      up.setFromMatrixColumn(this.camera.matrixWorld, 1);
      target.addScaledVector(right, ((x0 + x1 - fx[0]! - fx[1]!) / 2) * half * this.camera.aspect);
      target.addScaledVector(up, ((y0 + y1 - fy[0]! - fy[1]!) / 2) * half);
      radius *= Math.max((x1 - x0) / (fx[1]! - fx[0]!), (y1 - y0) / (fy[1]! - fy[0]!));
    }
    this.setPose(saved);
    return { target, radius, phi, theta };
  }

  setView(view: View) {
    if (view === this.view || !this.controls) return;
    const was = this.view;
    this.view = view;
    if (view === "walk") {
      this.enterWalk();
    } else {
      this.lastOverview = view;
      if (was === "walk") {
        // Fly from the walker spot back to the selected room, or to the whole floor.
        this.exitWalk();
        void (this.selected ? this.flyTo(this.selected) : this.home(true));
      } else if (this.floorSel === "all") {
        void this.home(true); // the spread stack has a different size from above and in 3D: frame it again
      } else {
        const p = this.pose();
        this.go({ ...p, phi: this.phiFor(view), theta: view === "top" ? 0 : p.theta === 0 ? -0.55 : p.theta, radius: p.radius }, true);
      }
    }
    this.applyControlMode();
    this.fit();
  }

  get currentView() {
    return this.view;
  }

  /** Fly to a room: its floor shows, the camera frames it. */
  flyTo(roomId: string, animate = true) {
    const room = this.building.rooms.find((r) => r.room_id === roomId);
    const fo = room && this.floors.find((f) => f.f.floor === room.floor);
    if (!room || !fo) return Promise.resolve();
    if (this.floorSel !== "all" && this.floorSel !== room.floor) this.setFloor(room.floor, false);
    if (this.view === "walk") {
      this.game?.teleport(room);
      return Promise.resolve();
    }
    const b = bounds(room.polygon);
    const c = this.planToLocal(fo, centroid(room.polygon));
    const phi = this.phiFor(this.view);
    const p = this.pose();
    const w = (b.x1 - b.x0) * fo.w;
    const h = (b.y1 - b.y0) * fo.h;
    return this.go({ target: new THREE.Vector3(c.x, fo.group.position.y, c.z), radius: Math.max(30, this.fitDistance(w * 1.25, h * 1.25, phi)), phi, theta: this.view === "top" ? 0 : p.theta }, animate);
  }

  /** A clean three-quarter shot of the visible floors for photo mode. */
  photo() {
    if (this.view === "walk") return Promise.resolve();
    this.view = "orbit";
    this.lastOverview = "orbit";
    this.applyControlMode();
    return this.go(this.fitPose(0.9, -0.62, { top: 20, bottom: 44, side: 20 }), true, 1200);
  }

  // ---------- walk (the field shift game, game.ts) ----------

  private enterWalk() {
    this.controls.enabled = false;
    const first = !this.game;
    this.game ??= new Game(this);
    const fo = this.floors.find((f) => f.f.floor === this.floorSel) ?? this.floors[0]!;
    this.game.enter();
    if (first) this.game.reset();
    else this.game.toFloor(fo);
    this.scaleItems();
    this.paintAll();
    this.hooks.hover(null, 0, 0);
  }

  private exitWalk() {
    if (document.pointerLockElement === this.renderer.domElement) document.exitPointerLock();
    this.game?.leave();
    this.camera.fov = 35;
    this.camera.near = 1;
    this.camera.far = 6000;
    this.fit(); // the overview projection, with the panel offset
    this.scaleItems();
    this.paintAll();
    const g = this.game;
    if (g) {
      const p = this.pose();
      this.setPose({ ...p, target: new THREE.Vector3(g.pos.x, g.floor.group.position.y, g.pos.z), radius: 120, phi: this.phiFor(this.lastOverview) });
    }
  }

  /** E: the ring the player stands in, else the item in front, else the room the player stands in. */
  inspect() {
    const g = this.game;
    if (this.view !== "walk" || !g) return;
    if (g.interact()) return;
    const o = g.itemInFront();
    if (o) return this.hooks.select(o.room, o.item.item_id, "items");
    const room = g.roomHere();
    if (room) this.hooks.select(room, undefined, "items");
  }

  // ---------- input ----------

  private bindInput() {
    const el = this.renderer.domElement;
    const on = <K extends keyof DocumentEventMap>(t: HTMLElement | Document | Window, ev: K, fn: (e: DocumentEventMap[K]) => void) => {
      t.addEventListener(ev, fn as EventListener);
      this.off.push(() => t.removeEventListener(ev, fn as EventListener));
    };
    on(el, "pointermove", (e) => {
      const r = el.getBoundingClientRect();
      this.pointer = { x: e.clientX - r.left, y: e.clientY - r.top, inside: true };
    });
    on(el, "pointerleave", () => {
      this.pointer.inside = false;
      this.setHover(null);
    });
    on(el, "pointerdown", (e) => {
      this.down = { x: e.clientX, y: e.clientY, t: performance.now() };
    });
    on(el, "pointerup", (e) => {
      const d = this.down;
      this.down = null;
      if (this.view === "walk") {
        // No pointer lock on touch: the touch controls turn the camera.
        if (document.pointerLockElement !== el && e.pointerType === "mouse") el.requestPointerLock?.()?.catch?.(() => undefined);
        return;
      }
      if (!d || Math.hypot(e.clientX - d.x, e.clientY - d.y) > 5 || performance.now() - d.t > 600) return;
      if (this.hovered) this.hooks.select(this.hovered);
    });
    on(document, "pointerlockchange", () => this.hooks.lock(document.pointerLockElement === el));
    on(document, "mousemove", (e) => {
      if (document.pointerLockElement !== el) return;
      this.game?.look(e.movementX, e.movementY);
    });
    on(window, "keydown", (e) => {
      if (this.view !== "walk" || (e.target as HTMLElement | null)?.closest?.("input, textarea, select")) return;
      this.keys.add(e.code);
      if (e.code === "Space") e.preventDefault(); // no page scroll
      if (e.repeat) return;
      if (e.code === "KeyE") this.inspect();
      else if (e.code === "KeyT") this.game?.setNight(this.game.night < 0.5);
      else if (e.code === "KeyL") this.game?.toggleFlashlight();
    });
    on(window, "keyup", (e) => this.keys.delete(e.code));
    on(window, "blur", () => this.keys.clear());
  }

  /** Drive the walker from a script: hold keys for some milliseconds. */
  hold(codes: string[], ms: number) {
    codes.forEach((c) => this.keys.add(c));
    return new Promise<void>((done) =>
      setTimeout(() => {
        codes.forEach((c) => this.keys.delete(c));
        done();
      }, ms),
    );
  }

  look(yaw: number, pitch = 0) {
    this.game?.setLook(yaw, pitch);
  }

  private setHover(room: TwinRoom | null) {
    if (room?.room_id === this.hovered?.room_id) {
      if (room) this.hooks.hover(room, this.pointer.x, this.pointer.y);
      return;
    }
    this.hovered = room;
    this.hooks.hover(room, this.pointer.x, this.pointer.y);
    this.outline("hover", room);
    this.renderer.domElement.style.cursor = room ? "pointer" : "";
  }

  /** Homography per visible floor from four plan points near the view center (Stoa studio method). */
  private solveHomographies() {
    const v = new THREE.Vector3();
    for (const fo of this.floors) {
      fo.toScreenInv = null;
      if (!fo.group.visible) continue;
      const y = fo.group.position.y + 0.02;
      const [cu, cv] = this.localToPlan(fo, this.controls.target.x, this.controls.target.z);
      const d = 0.08;
      const quad: Point[] = [
        [cu - d, cv - d],
        [cu + d, cv - d],
        [cu + d, cv + d],
        [cu - d, cv + d],
      ];
      const screen: Point[] = [];
      for (const p of quad) {
        const l = this.planToLocal(fo, p);
        v.set(l.x, y, l.z).project(this.camera);
        if (v.z > 1 || v.z < -1) break;
        screen.push([((v.x + 1) / 2) * this.size.w, ((1 - v.y) / 2) * this.size.h]);
      }
      if (screen.length < 4) continue;
      const fwd = solve(quad, screen);
      fo.toScreenInv = fwd ? invert(fwd) : null;
    }
  }

  private hitTest() {
    if (!this.pointer.inside || this.view === "walk" || this.tween) return;
    for (const fo of this.visibleFloors()) {
      if (!fo.toScreenInv) continue;
      const at = apply(fo.toScreenInv, [this.pointer.x, this.pointer.y]);
      const room = roomAt(fo.rooms, fo.f.floor, at);
      if (room) return this.setHover(room);
      if (this.floorSel !== "all") break;
    }
    this.setHover(null);
  }

  /** Room under a screen point (CSS px in the canvas), for scripts and tests. */
  roomAtScreen(x: number, y: number) {
    for (const fo of this.visibleFloors()) {
      if (!fo.toScreenInv) continue;
      const room = roomAt(fo.rooms, fo.f.floor, apply(fo.toScreenInv, [x, y]));
      if (room) return room.room_id;
    }
    return null;
  }

  /** Screen point (CSS px) of a room's centroid. */
  screenOfRoom(roomId: string) {
    const room = this.building.rooms.find((r) => r.room_id === roomId);
    const fo = room && this.floors.find((f) => f.f.floor === room.floor);
    if (!room || !fo) return null;
    const l = this.planToLocal(fo, centroid(room.polygon));
    const v = new THREE.Vector3(l.x, fo.group.position.y, l.z).project(this.camera);
    return { x: ((v.x + 1) / 2) * this.size.w, y: ((1 - v.y) / 2) * this.size.h };
  }

  // ---------- frame ----------

  private fit() {
    const w = Math.max(1, this.host.clientWidth);
    const h = Math.max(1, this.host.clientHeight);
    this.size = { w, h };
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    // A side panel covers the right edge: shift the projection so the scene centers in the free part.
    if (this.inset > 0 && this.view !== "walk") this.camera.setViewOffset(w + this.inset, h, this.inset, 0, w, h);
    else this.camera.clearViewOffset();
    this.camera.updateProjectionMatrix();
  }

  /** Width in CSS px that a panel covers on the right. */
  setInset(px: number) {
    this.inset = px;
    this.fit();
  }

  private frame() {
    if (this.disposed) return;
    const now = performance.now();
    const dt = Math.min(0.2, (now - this.last) / 1000);
    this.fps = this.fps * 0.95 + (dt > 0 ? 1 / dt : 0) * 0.05;
    this.last = now;
    if (this.tween) {
      const { from, to, t0, ms } = this.tween;
      const t = Math.min(1, (now - t0) / ms);
      const e = t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
      let dth = to.theta - from.theta;
      dth = Math.atan2(Math.sin(dth), Math.cos(dth));
      this.setPose({
        target: from.target.clone().lerp(to.target, e),
        radius: from.radius + (to.radius - from.radius) * e,
        phi: from.phi + (to.phi - from.phi) * e,
        theta: from.theta + dth * e,
      });
      if (t >= 1) {
        const done = this.tween.done;
        this.tween = null;
        this.applyControlMode();
        this.controls.update();
        done();
      }
    } else if (this.view === "walk") {
      this.game?.step(dt, now, this.keys);
    } else {
      this.controls.update(dt);
    }
    const pulse = 0.5 + 0.5 * Math.sin(now / 320);
    this.mats.lit.emissiveIntensity = 0.45 + 0.55 * pulse;
    for (const o of this.items) if (o.halo.visible) (o.halo.material as THREE.MeshBasicMaterial).opacity = 0.25 + 0.45 * pulse;
    if (this.view !== "walk") {
      this.solveHomographies();
      this.hitTest();
    } else if (this.minimap) this.game?.drawMinimap(this.minimap, this.gameTarget);
    this.placeLabels();
    this.renderer.render(this.scene, this.camera);
  }

  private placeLabels() {
    const v = new THREE.Vector3();
    const placed: [number, number, number, number][] = [];
    const seen = new Set<string>();
    const hits = (x0: number, y0: number, x1: number, y1: number) => placed.some((r) => x0 < r[2] && x1 > r[0] && y0 < r[3] && y1 > r[1]);
    for (const o of this.items) {
      if (!o.label) continue;
      // HTML labels ignore depth, so the floors under the slab keep theirs hidden. One label per tender and floor.
      const key = `${o.floor.f.floor}|${o.item.timeline.tender_ref ?? o.item.item_id}`;
      let ok = o.floor.group.visible && o.mesh.group.visible && (this.floorSel === "all" || o.floor.f.floor === this.floorSel) && !seen.has(key);
      let x = 0;
      let y = 0;
      if (ok) {
        o.mesh.group.getWorldPosition(v);
        v.y += o.mesh.height * o.mesh.group.scale.y + 0.6;
        v.project(this.camera);
        ok = v.z < 1 && v.z > -1;
        x = ((v.x + 1) / 2) * this.size.w;
        y = ((1 - v.y) / 2) * this.size.h;
      }
      if (ok) {
        seen.add(key);
        if (!o.labelSize) {
          o.label.style.display = "";
          if (o.label.offsetWidth) o.labelSize = [o.label.offsetWidth, o.label.offsetHeight];
        }
        const [w, h] = o.labelSize ?? [120, 20];
        // A label that would cover a placed one moves up a step, at most four times, and then hides.
        for (let k = 0; k < 4 && hits(x - w / 2, y - h, x + w / 2, y); k++) y -= h + 2;
        ok = !hits(x - w / 2, y - h, x + w / 2, y);
        if (ok) placed.push([x - w / 2, y - h, x + w / 2, y]);
      }
      o.label.style.display = ok ? "" : "none";
      if (ok) o.label.style.transform = `translate(-50%, -100%) translate(${x}px, ${y}px)`;
    }
  }

  stats() {
    let textures = 0;
    let walls = 0;
    this.scene.traverse((o) => {
      const m = (o as THREE.Mesh).material as THREE.MeshBasicMaterial | undefined;
      if (m?.map && (m.map as THREE.CanvasTexture).isCanvasTexture && o.parent?.userData.floor !== undefined) textures++;
      if ((o as THREE.InstancedMesh).isInstancedMesh) walls += (o as THREE.InstancedMesh).count;
    });
    return { backend: this.backend, fps: Math.round(this.fps), paints: this.paints, labels: [...this.labels.children].filter((e) => (e as HTMLElement).style.display !== "none").map((e) => e.textContent), floors: this.floors.length, floorTextures: textures, wallBoxes: walls, items: this.items.length, view: this.view, floor: this.floorSel, day: this.day };
  }

  dispose() {
    this.disposed = true;
    this.resize.disconnect();
    this.off.forEach((f) => f());
    this.renderer.setAnimationLoop(null);
    this.controls?.dispose();
    this.game?.dispose();
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      m.geometry?.dispose();
      const mat = m.material as THREE.MeshBasicMaterial | undefined;
      mat?.map?.dispose();
      mat?.dispose?.();
    });
    for (const o of this.items) o.label?.remove();
    this.renderer.onDeviceLost = () => undefined; // a dropped device after unmount is expected
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}
