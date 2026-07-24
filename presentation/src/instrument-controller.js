import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

const clamp01 = (value) => Math.max(0, Math.min(1, value));
const smooth = (value) => {
  const t = clamp01(value);
  return t * t * (3 - 2 * t);
};

const COLORS = Object.freeze({
  canvas: 0xeee9df,
  ink: 0x20221e,
  product: 0xf3a712,
  fact: 0xd65f37,
  source: 0xa8783e,
  time: 0x91aa6f,
  recipe: 0x647f8b,
  porcelain: 0xf4f0e8,
  brass: 0xad8247,
});

const MODULE_STATES = [
  [[-2.7, 0.15, 0], [-0.9, 0.15, 0], [1.05, 0.15, 0], [3.05, 0.15, 0]],
  [[-3.5, 0.9, 0], [-1.25, -0.5, 0], [1.4, 0.75, 0], [3.55, -0.35, 0]],
  [[-3.35, 0, 0], [-1.1, 0, 0], [1.25, 0, 0], [3.55, 0, 0]],
  [[-2.7, 0.2, 0], [-0.55, 0.2, 0], [1.55, 0.2, 0], [3.55, 0.2, 0]],
  [[-3.35, 0.1, 0], [-1.1, 0.1, 0], [1.25, 0.1, 0], [3.55, 0.1, 0]],
  [[-2.9, 0.1, 0], [-0.85, 0.1, 0], [1.2, 0.1, 0], [3.2, 0.1, 0]],
  [[-2.65, 0.15, 0], [-0.55, 0.15, 0], [1.55, 0.15, 0], [3.55, 0.15, 0]],
  [[-2.65, 0.05, 0], [-0.65, 0.05, 0], [1.35, 0.05, 0], [3.35, 0.05, 0]],
  [[-2.8, 0.1, 0], [-0.75, 0.1, 0], [1.3, 0.1, 0], [3.35, 0.1, 0]],
  [[-2.45, 0.15, 0], [-0.7, 0.15, 0], [1.15, 0.15, 0], [2.95, 0.15, 0]],
];

const CAMERA_STATES = [
  [[0, 1.1, 11.6], [0.3, 0, 0]],
  [[0, 1.3, 12.2], [0.1, 0.1, 0]],
  [[0.15, 0.7, 10.8], [0.2, 0, 0]],
  [[0.8, 1.4, 11.2], [0.6, 0.1, 0]],
  [[0, 0.7, 10.5], [0.15, 0, 0]],
  [[0.5, 1.6, 10.6], [0.35, 0.05, 0]],
  [[0.3, 1.9, 11.6], [0.45, -0.05, 0]],
  [[0, 1.0, 11.3], [0.3, 0.05, 0]],
  [[0.3, 1.2, 10.7], [0.25, 0, 0]],
  [[0, 2.2, 11.8], [0.25, 0, 0]],
];

const LAYOUT_OFFSETS = [1.75, -2.9, 1.55, 1.7, -2.85, -2.8, 1.65, -3, 1.45, 1.5];

function material(color, options = {}) {
  return new THREE.MeshPhysicalMaterial({
    color,
    roughness: options.roughness ?? 0.48,
    metalness: options.metalness ?? 0.03,
    clearcoat: options.clearcoat ?? 0.08,
    clearcoatRoughness: 0.38,
    transmission: options.transmission ?? 0,
    transparent: Boolean(options.transparent),
    opacity: options.opacity ?? 1,
    emissive: options.emissive ?? 0x000000,
    emissiveIntensity: options.emissiveIntensity ?? 0,
  });
}

function roundedMesh(size, radius, mat) {
  const geometry = new RoundedBoxGeometry(size[0], size[1], size[2], 6, radius);
  const mesh = new THREE.Mesh(geometry, mat);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function alignCylinder(mesh, start, end) {
  const midpoint = start.clone().add(end).multiplyScalar(0.5);
  const delta = end.clone().sub(start);
  mesh.position.copy(midpoint);
  mesh.scale.set(1, delta.length(), 1);
  mesh.quaternion.setFromUnitVectors(
    new THREE.Vector3(0, 1, 0),
    delta.normalize(),
  );
}

function interpolateState(states, progress) {
  const scaled = clamp01(progress) * (states.length - 1);
  const index = Math.min(states.length - 2, Math.floor(scaled));
  const local = smooth(scaled - index);
  return { index, local, current: states[index], next: states[index + 1] };
}

export class InstrumentController {
  constructor(canvas, onContextLost) {
    this.canvas = canvas;
    this.onContextLost = onContextLost;
    this.progress = 0;
    this.chapter = 0;
    this.activeType = "Fact";
    this.reducedMotion = false;
    this.pointer = new THREE.Vector2();
    this.clock = new THREE.Clock();
    this.eventController = new AbortController();

    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
      powerPreference: "high-performance",
    });
    this.renderer.setClearColor(COLORS.canvas, 1);
    this.renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.6));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.03;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(COLORS.canvas);
    this.scene.fog = new THREE.Fog(COLORS.canvas, 15, 25);
    this.camera = new THREE.PerspectiveCamera(38, 1, 0.1, 50);
    this.cameraTarget = new THREE.Vector3();

    this.buildEnvironment();
    this.buildInstrument();
    this.bindEvents();
    this.handleResize();
    this.setJourneyProgress(0, true);
    this.animate();
  }

  buildEnvironment() {
    this.scene.add(new THREE.HemisphereLight(0xfffaf0, 0xb7aa94, 2.25));
    const key = new THREE.DirectionalLight(0xfff3dc, 3.2);
    key.position.set(-5, 8, 7);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    key.shadow.camera.left = -10;
    key.shadow.camera.right = 10;
    key.shadow.camera.top = 7;
    key.shadow.camera.bottom = -7;
    this.scene.add(key);
    const rim = new THREE.DirectionalLight(0xdce6d7, 1.2);
    rim.position.set(7, 3, -5);
    this.scene.add(rim);

    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(40, 30),
      material(0xe3dace, { roughness: 0.94 }),
    );
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -2;
    floor.receiveShadow = true;
    this.scene.add(floor);

    const back = new THREE.Mesh(
      new THREE.PlaneGeometry(34, 16),
      material(0xf1ede5, { roughness: 0.98 }),
    );
    back.position.set(0, 4, -4.4);
    back.receiveShadow = true;
    this.scene.add(back);

    const counter = roundedMesh(
      [15.5, 0.22, 4.8],
      0.08,
      material(0xc8b9a4, { roughness: 0.78 }),
    );
    counter.position.set(0.6, -1.72, 0.4);
    counter.receiveShadow = true;
    this.scene.add(counter);
  }

  buildInstrument() {
    this.instrument = new THREE.Group();
    this.instrument.position.set(0.4, 0.05, 0);
    this.scene.add(this.instrument);

    this.semanticMaterials = {
      Product: material(COLORS.product, { roughness: 0.4, emissive: COLORS.product, emissiveIntensity: 0.04 }),
      Fact: material(COLORS.fact, { roughness: 0.44, emissive: COLORS.fact, emissiveIntensity: 0.04 }),
      Source: material(COLORS.source, { roughness: 0.5, metalness: 0.08, emissive: COLORS.source, emissiveIntensity: 0.03 }),
      Time: material(COLORS.time, { roughness: 0.52, emissive: COLORS.time, emissiveIntensity: 0.04 }),
    };
    const porcelain = material(COLORS.porcelain, { roughness: 0.62 });
    const brass = material(COLORS.brass, { roughness: 0.3, metalness: 0.62 });

    const product = new THREE.Group();
    const productBody = roundedMesh([1.25, 1.25, 0.82], 0.28, this.semanticMaterials.Product);
    product.add(productBody);
    const productCore = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.13, 64), porcelain);
    productCore.rotation.x = Math.PI / 2;
    productCore.position.z = 0.48;
    product.add(productCore);

    const fact = new THREE.Group();
    const factBody = roundedMesh([1.38, 1.0, 0.72], 0.24, this.semanticMaterials.Fact);
    fact.rotation.z = Math.PI / 4;
    fact.add(factBody);
    const factCore = roundedMesh([0.42, 0.42, 0.14], 0.1, porcelain);
    factCore.position.z = 0.43;
    fact.add(factCore);

    const source = new THREE.Group();
    const sourceBody = roundedMesh([1.42, 1.18, 0.6], 0.18, this.semanticMaterials.Source);
    source.add(sourceBody);
    [-0.28, 0, 0.28].forEach((y, index) => {
      const groove = roundedMesh([0.72 - index * 0.08, 0.035, 0.045], 0.015, brass);
      groove.position.set(-0.14 + index * 0.07, y, 0.33);
      source.add(groove);
    });

    const time = new THREE.Group();
    const timeRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.68, 0.18, 32, 128),
      this.semanticMaterials.Time,
    );
    timeRing.castShadow = true;
    time.add(timeRing);
    const hand = roundedMesh([0.055, 0.48, 0.06], 0.02, brass);
    hand.position.set(0.11, 0.16, 0.1);
    hand.rotation.z = -0.55;
    time.add(hand);

    this.modules = [product, fact, source, time];
    this.moduleTypes = ["Product", "Fact", "Source", "Time"];
    this.modules.forEach((module) => this.instrument.add(module));

    const connectorMaterial = material(COLORS.brass, {
      roughness: 0.34,
      metalness: 0.58,
      emissive: COLORS.product,
      emissiveIntensity: 0.04,
    });
    this.links = Array.from({ length: 3 }, () => {
      const mesh = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 1, 18), connectorMaterial);
      mesh.castShadow = true;
      this.instrument.add(mesh);
      return mesh;
    });

    this.token = new THREE.Mesh(
      new THREE.SphereGeometry(0.11, 32, 20),
      material(COLORS.product, { emissive: COLORS.product, emissiveIntensity: 1.7, roughness: 0.28 }),
    );
    this.instrument.add(this.token);

    this.gates = Array.from({ length: 4 }, (_, index) => {
      const gate = new THREE.Mesh(
        new THREE.TorusGeometry(0.92, 0.026, 16, 72),
        material(index === 3 ? COLORS.time : COLORS.brass, {
          roughness: 0.38,
          metalness: 0.48,
          transparent: true,
          opacity: 0,
        }),
      );
      gate.position.set(-3.4 + index * 2.3, 0.1, 0);
      gate.rotation.y = Math.PI / 2;
      this.instrument.add(gate);
      return gate;
    });

    this.recipeNodes = Array.from({ length: 5 }, (_, index) => {
      const node = new THREE.Mesh(
        new THREE.SphereGeometry(0.13 + index * 0.015, 32, 20),
        material(index === 4 ? COLORS.recipe : 0xc39a65, {
          roughness: 0.62,
          transparent: true,
          opacity: 0,
        }),
      );
      this.instrument.add(node);
      return node;
    });

    const archiveMaterial = material(0xd9d0c1, {
      roughness: 0.82,
      transparent: true,
      opacity: 0,
    });
    this.archive = new THREE.Group();
    [-1, 1].forEach((side) => {
      const panel = roundedMesh([0.16, 4.1, 2.1], 0.06, archiveMaterial);
      panel.position.x = side * 4.75;
      this.archive.add(panel);
    });
    this.instrument.add(this.archive);

    this.wave = new THREE.Mesh(
      new THREE.TorusGeometry(1.1, 0.035, 16, 128),
      material(COLORS.recipe, {
        roughness: 0.4,
        emissive: COLORS.recipe,
        emissiveIntensity: 0.35,
        transparent: true,
        opacity: 0,
      }),
    );
    this.wave.rotation.y = Math.PI / 2;
    this.instrument.add(this.wave);
  }

  bindEvents() {
    const { signal } = this.eventController;
    window.addEventListener("resize", this.handleResize, { passive: true, signal });
    window.addEventListener("pointermove", (event) => {
      this.pointer.set(
        (event.clientX / Math.max(innerWidth, 1)) * 2 - 1,
        (event.clientY / Math.max(innerHeight, 1)) * 2 - 1,
      );
    }, { passive: true, signal });
    this.canvas.addEventListener("webglcontextlost", this.handleContextLost, { signal });
  }

  handleContextLost = (event) => {
    event.preventDefault();
    this.onContextLost?.();
  };

  handleResize = () => {
    const width = this.canvas.clientWidth || innerWidth;
    const height = this.canvas.clientHeight || innerHeight;
    this.renderer.setPixelRatio(Math.min(devicePixelRatio || 1, width < 800 ? 1.25 : 1.6));
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / Math.max(height, 1);
    this.camera.updateProjectionMatrix();
  };

  setJourneyProgress(progress) {
    this.progress = clamp01(progress);
    const state = interpolateState(MODULE_STATES, this.progress);
    const layoutState = interpolateState(LAYOUT_OFFSETS, this.progress);
    this.chapter = Math.round(this.progress * 9);
    this.instrument.position.x = THREE.MathUtils.lerp(
      layoutState.current,
      layoutState.next,
      layoutState.local,
    );

    this.modules.forEach((module, moduleIndex) => {
      const from = state.current[moduleIndex];
      const to = state.next[moduleIndex];
      module.position.set(
        THREE.MathUtils.lerp(from[0], to[0], state.local),
        THREE.MathUtils.lerp(from[1], to[1], state.local),
        THREE.MathUtils.lerp(from[2], to[2], state.local),
      );
    });

    const cameraState = interpolateState(CAMERA_STATES, this.progress);
    const [fromCamera, fromTarget] = cameraState.current;
    const [toCamera, toTarget] = cameraState.next;
    this.camera.position.set(
      THREE.MathUtils.lerp(fromCamera[0], toCamera[0], cameraState.local),
      THREE.MathUtils.lerp(fromCamera[1], toCamera[1], cameraState.local),
      THREE.MathUtils.lerp(fromCamera[2], toCamera[2], cameraState.local),
    );
    this.cameraTarget.set(
      THREE.MathUtils.lerp(fromTarget[0], toTarget[0], cameraState.local),
      THREE.MathUtils.lerp(fromTarget[1], toTarget[1], cameraState.local),
      THREE.MathUtils.lerp(fromTarget[2], toTarget[2], cameraState.local),
    );

    this.links.forEach((link, index) => {
      const start = this.modules[index].position.clone();
      const end = this.modules[index + 1].position.clone();
      alignCylinder(link, start, end);
      link.visible = this.chapter !== 1;
    });

    this.gates.forEach((gate) => {
      gate.material.opacity = this.chapter === 4 ? 0.62 : 0;
      gate.visible = gate.material.opacity > 0;
    });

    const recipeVisible = this.chapter === 6;
    this.recipeNodes.forEach((node, index) => {
      node.material.opacity = recipeVisible ? 0.96 : 0;
      node.visible = recipeVisible;
      const angle = -1.25 + index * 0.58;
      node.position.set(-0.2 + Math.cos(angle) * 3.3, -0.35 + Math.sin(angle) * 2.15, -0.3);
    });

    const archiveVisible = this.chapter === 7;
    this.archive.visible = archiveVisible;
    this.archive.children.forEach((panel) => {
      panel.material.opacity = archiveVisible ? 0.55 : 0;
      panel.position.x = Math.sign(panel.position.x) * (archiveVisible ? 4.3 : 6);
    });

    this.wave.visible = this.chapter === 8;
    this.wave.material.opacity = this.wave.visible ? 0.75 : 0;
    this.modules.forEach((module, index) => {
      const selected = this.moduleTypes[index] === this.activeType;
      module.scale.setScalar(selected ? 1.08 : 1);
    });
  }

  applyChapter(index) {
    this.setJourneyProgress(clamp01(index / 9));
  }

  highlightScenario(scenarioId) {
    this.activeType = scenarioId === "source" ? "Source" : scenarioId === "time" ? "Time" : "Fact";
    this.setJourneyProgress(this.progress);
  }

  setReducedMotion(reduced) {
    this.reducedMotion = reduced;
  }

  resetCurrent() {
    this.applyChapter(this.chapter);
  }

  animate = () => {
    if (!this.renderer) return;
    const elapsed = this.clock.getElapsedTime();
    const drift = this.reducedMotion ? 0 : Math.sin(elapsed * 0.65) * 0.035;
    this.instrument.rotation.y += ((this.pointer.x * 0.055) - this.instrument.rotation.y) * 0.035;
    this.instrument.rotation.x += ((-this.pointer.y * 0.025) - this.instrument.rotation.x) * 0.035;
    this.instrument.position.y = 0.05 + drift;

    this.modules.forEach((module, index) => {
      if (!this.reducedMotion) module.rotation.y += 0.0008 * (index % 2 ? -1 : 1);
    });

    const path = this.modules.map((module) => module.position);
    const scaled = (elapsed * 0.28 + this.progress * 1.7) % 1;
    const linkIndex = Math.min(2, Math.floor(scaled * 3));
    const local = scaled * 3 - linkIndex;
    this.token.position.lerpVectors(path[linkIndex], path[linkIndex + 1], local);
    this.token.position.z += 0.52;
    this.token.visible = this.chapter !== 1;

    if (this.wave.visible && !this.reducedMotion) {
      const pulse = 1 + Math.sin(elapsed * 3.2) * 0.09;
      this.wave.scale.setScalar(pulse);
    }

    this.camera.position.x += this.pointer.x * 0.002;
    this.camera.position.y -= this.pointer.y * 0.001;
    this.camera.lookAt(this.cameraTarget);
    this.renderer.render(this.scene, this.camera);
    this.frame = requestAnimationFrame(this.animate);
  };

  dispose() {
    cancelAnimationFrame(this.frame);
    this.eventController.abort();
    this.scene.traverse((object) => {
      object.geometry?.dispose();
      if (Array.isArray(object.material)) object.material.forEach((item) => item.dispose());
      else object.material?.dispose();
    });
    this.renderer.dispose();
    this.renderer = null;
  }
}
