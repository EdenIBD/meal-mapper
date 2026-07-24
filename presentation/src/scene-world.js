import * as THREE from "three";

export const PALETTE = Object.freeze({
  canvas: 0xf1eee6,
  plaster: 0xe8e2d7,
  stone: 0xd8cfc1,
  oak: 0x9a7652,
  steel: 0xa2a59f,
  ink: 0x1b1d1a,
  product: 0xffb000,
  fact: 0xd86135,
  source: 0xb58a45,
  time: 0x9dba84,
  recipe: 0x6387a2,
  ingredient: 0x6d8ba2,
  validated: 0x7da06e,
});

export const ROOM_CENTERS = Object.freeze([
  0, 26, 52, 78, 104, 130, 156, 182, 208, 234,
]);

export const CAMERA_STOPS = Object.freeze([
  { camera: [-10, 5.4, 12.5], target: [0, 0.4, 0], fov: 42 },
  { camera: [19, 0.8, 5.6], target: [28, 0.1, 0], fov: 49 },
  { camera: [43, 0.2, 0], target: [57, 0.2, 0], fov: 48 },
  { camera: [69, 1.1, 0], target: [84, 0.8, 0], fov: 45 },
  { camera: [95, 0.7, 0], target: [111, 0.4, 0], fov: 48 },
  { camera: [121, 4.8, 9.5], target: [131, 0.1, 0], fov: 43 },
  { camera: [147, 6.4, 10.5], target: [157, -0.2, 0], fov: 46 },
  { camera: [174, 2.4, 8.7], target: [183, 0.7, 0], fov: 44 },
  { camera: [199, 1.8, 8.2], target: [209, 0.8, 0], fov: 47 },
  { camera: [224, 6.2, 13.5], target: [236, -0.4, 0], fov: 42 },
]);

const clamp01 = (value) => Math.max(0, Math.min(1, value));
const smooth = (value) => {
  const t = clamp01(value);
  return t * t * (3 - 2 * t);
};

function standard(color, options = {}) {
  return new THREE.MeshStandardMaterial({
    color,
    roughness: options.roughness ?? 0.76,
    metalness: options.metalness ?? 0,
    emissive: options.emissive ?? 0x000000,
    emissiveIntensity: options.emissiveIntensity ?? 0,
    transparent: options.opacity !== undefined && options.opacity < 1,
    opacity: options.opacity ?? 1,
    side: options.side ?? THREE.FrontSide,
  });
}

function makeMaterials() {
  return {
    plaster: standard(PALETTE.plaster, { roughness: 0.94 }),
    stone: standard(PALETTE.stone, { roughness: 0.86 }),
    oak: standard(PALETTE.oak, { roughness: 0.78 }),
    steel: standard(PALETTE.steel, { metalness: 0.76, roughness: 0.32 }),
    ink: standard(PALETTE.ink, { roughness: 0.56 }),
    product: standard(PALETTE.product, {
      metalness: 0.18,
      roughness: 0.5,
      emissive: PALETTE.product,
      emissiveIntensity: 0.12,
    }),
    fact: standard(PALETTE.fact, {
      roughness: 0.62,
      emissive: PALETTE.fact,
      emissiveIntensity: 0.06,
    }),
    source: standard(PALETTE.source, {
      metalness: 0.38,
      roughness: 0.42,
      emissive: PALETTE.source,
      emissiveIntensity: 0.05,
    }),
    time: standard(PALETTE.time, {
      roughness: 0.64,
      emissive: PALETTE.time,
      emissiveIntensity: 0.08,
    }),
    recipe: standard(PALETTE.recipe, {
      roughness: 0.58,
      emissive: PALETTE.recipe,
      emissiveIntensity: 0.08,
    }),
    ingredient: standard(PALETTE.ingredient, {
      roughness: 0.58,
      emissive: PALETTE.ingredient,
      emissiveIntensity: 0.08,
    }),
    validated: standard(PALETTE.validated, {
      roughness: 0.6,
      emissive: PALETTE.validated,
      emissiveIntensity: 0.12,
    }),
    glass: standard(0xf8f7f2, {
      metalness: 0.06,
      roughness: 0.18,
      opacity: 0.28,
      side: THREE.DoubleSide,
    }),
    thread: new THREE.MeshBasicMaterial({
      color: PALETTE.product,
      transparent: true,
      opacity: 0.92,
    }),
    recipeThread: new THREE.MeshBasicMaterial({
      color: PALETTE.recipe,
      transparent: true,
      opacity: 0.82,
    }),
    mutedThread: new THREE.MeshBasicMaterial({
      color: PALETTE.steel,
      transparent: true,
      opacity: 0.28,
    }),
  };
}

function box(group, size, position, material, rotation = [0, 0, 0]) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), material);
  mesh.position.set(...position);
  mesh.rotation.set(...rotation);
  group.add(mesh);
  return mesh;
}

function cylinder(group, radius, depth, position, material, rotation = [0, 0, 0], segments = 48) {
  const mesh = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, depth, segments),
    material,
  );
  mesh.position.set(...position);
  mesh.rotation.set(...rotation);
  group.add(mesh);
  return mesh;
}

function taperedCylinder(group, topRadius, bottomRadius, depth, position, material, rotation = [0, 0, 0], segments = 48) {
  const mesh = new THREE.Mesh(
    new THREE.CylinderGeometry(topRadius, bottomRadius, depth, segments),
    material,
  );
  mesh.position.set(...position);
  mesh.rotation.set(...rotation);
  group.add(mesh);
  return mesh;
}

function sphere(group, radius, position, material, scale = [1, 1, 1]) {
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(radius, 32, 20), material);
  mesh.position.set(...position);
  mesh.scale.set(...scale);
  group.add(mesh);
  return mesh;
}

function addPendant(group, position, materials) {
  cylinder(group, 0.025, 3.1, [position[0], position[1] + 1.75, position[2]], materials.ink);
  taperedCylinder(group, 0.2, 0.62, 0.42, position, materials.ink);
  sphere(group, 0.17, [position[0], position[1] - 0.2, position[2]], materials.product);
}

function torus(group, radius, tube, position, material, rotation = [0, 0, 0], segments = 72) {
  const mesh = new THREE.Mesh(
    new THREE.TorusGeometry(radius, tube, 16, segments),
    material,
  );
  mesh.position.set(...position);
  mesh.rotation.set(...rotation);
  group.add(mesh);
  return mesh;
}

function tube(group, points, radius, material) {
  const curve = new THREE.CatmullRomCurve3(
    points.map((point) => new THREE.Vector3(...point)),
    false,
    "centripetal",
  );
  const mesh = new THREE.Mesh(
    new THREE.TubeGeometry(curve, Math.max(18, points.length * 10), radius, 6, false),
    material,
  );
  group.add(mesh);
  return mesh;
}

function addFloor(group, length = 18, width = 14) {
  return box(group, [length, 0.28, width], [0, -1.65, 0], group.userData.materials.stone);
}

function addThreshold(group, x, material) {
  box(group, [0.34, 7.5, 0.42], [x, 1.8, -4.8], material);
  box(group, [0.34, 7.5, 0.42], [x, 1.8, 4.8], material);
  box(group, [0.34, 0.42, 10], [x, 5.4, 0], material);
}

function makeObservatory(group, materials, position = [0, 0.5, 0], scale = 1) {
  const root = new THREE.Group();
  root.position.set(...position);
  root.scale.setScalar(scale);
  const ringData = [
    [2.45, 0.24, materials.time, 0],
    [1.92, 0.2, materials.source, 0.16],
    [1.42, 0.18, materials.fact, 0.3],
    [0.94, 0.12, materials.product, 0.42],
  ];
  const rings = ringData.map(([radius, ringTube, material, z]) => (
    torus(root, radius, ringTube, [0, 0, z], material)
  ));
  cylinder(root, 0.52, 0.16, [0, 0, 0.58], materials.glass, [Math.PI / 2, 0, 0]);
  tube(root, [[-3.1, 0, 0.62], [0, 0, 0.66], [3.1, 0, 0.62]], 0.035, materials.thread);
  group.add(root);
  return { root, rings };
}

function makeRoom(index, materials) {
  const group = new THREE.Group();
  group.position.x = ROOM_CENTERS[index];
  group.userData.materials = materials;
  group.userData.mechanisms = {};
  return group;
}

function buildAtrium(materials) {
  const group = makeRoom(0, materials);
  addFloor(group, 20, 16);
  box(group, [0.4, 9, 16], [8.8, 2.5, 0], materials.plaster);
  box(group, [13, 0.45, 3.4], [0, -0.9, 0], materials.stone);
  box(group, [11.5, 0.18, 0.5], [1.4, 4.7, -5.4], materials.steel);
  box(group, [7.8, 0.28, 1.2], [2.7, 1.45, -5.8], materials.oak);
  const observatory = makeObservatory(group, materials, [1.3, 1.1, 0], 0.92);
  const packageMesh = box(group, [0.9, 2.2, 1.15], [-3.3, 0.35, 1.8], materials.oak);
  box(group, [2.7, 0.22, 1.9], [3.1, -0.46, 3.6], materials.plaster, [0, -0.14, 0]);
  const threadMesh = tube(
    group,
    [[-8, -1.34, 0], [-3, -1.2, 0.4], [1.3, 1.1, 0.62]],
    0.045,
    materials.thread,
  );
  group.userData.mechanisms = { ...observatory, packageMesh, threadMesh };
  return group;
}

function buildClaimShell(materials) {
  const group = makeRoom(1, materials);
  addFloor(group, 19, 12);
  const shellRings = [-4.8, -2.4, 0, 2.4, 4.8].map((x) => (
    torus(group, 5.1, 0.16, [x, 0.5, 0], materials.glass, [0, Math.PI / 2, 0], 64)
  ));
  const bridges = [
    box(group, [2.7, 0.34, 1.7], [-4.5, -1.18, 0], materials.stone),
    box(group, [2.3, 0.34, 1.7], [-0.65, -1.18, 0], materials.stone),
    box(group, [2.1, 0.34, 1.7], [3.1, -1.18, 0], materials.stone),
  ];
  const fragments = [
    box(group, [1.2, 0.22, 0.7], [-1.8, 1.8, -2.5], materials.fact, [0.12, 0.2, -0.18]),
    box(group, [1.2, 0.22, 0.7], [0.4, 2.4, 2.2], materials.source, [-0.14, -0.1, 0.18]),
    box(group, [1.2, 0.22, 0.7], [3.2, 1.5, -2.2], materials.time, [0.08, 0.28, 0.08]),
  ];
  const claim = cylinder(group, 3.1, 0.2, [5.5, 0.5, 0], materials.glass, [0, 0, Math.PI / 2]);
  tube(group, [[-7.5, -1.02, 0], [-3.2, -1.02, 0]], 0.04, materials.thread);
  tube(group, [[-1.7, -1.02, 0], [0.4, -1.02, 0]], 0.04, materials.thread);
  tube(group, [[1.8, -1.02, 0], [4.8, -1.02, 0]], 0.04, materials.thread);
  group.userData.mechanisms = { shellRings, bridges, fragments, claim };
  return group;
}

function buildEvidenceChamber(materials) {
  const group = makeRoom(2, materials);
  addFloor(group, 20, 13);
  const configs = [
    [-3.6, materials.product],
    [-1.2, materials.fact],
    [1.2, materials.source],
    [3.6, materials.time],
  ];
  const rings = configs.map(([x, material]) => (
    torus(group, 2.25, 0.17, [x, 0.8, 0], material, [0, Math.PI / 2, 0], 80)
  ));
  configs.forEach(([x, material], index) => {
    const side = index % 2 === 0 ? -1 : 1;
    box(group, [1.7, 1.05, 1.5], [x, -0.98, side * 3.8], materials.stone);
    cylinder(group, 0.46, 0.16, [x, -0.35, side * 3.8], material);
    box(group, [0.9, 0.08, 0.62], [x, -0.24, side * 3.8], materials.glass);
  });
  [-2.4, 2.4].forEach((z) => {
    box(group, [17.5, 0.24, 0.38], [0, 4.75, z], materials.oak);
  });
  tube(group, [[-8, 0.7, 0], [7.6, 0.7, 0]], 0.055, materials.thread);
  addThreshold(group, 8.5, materials.plaster);
  group.userData.mechanisms = { rings, semanticMaterials: configs.map(([, material]) => material) };
  return group;
}

function buildPantry(materials) {
  const group = makeRoom(3, materials);
  addFloor(group, 21, 12);
  [-4.5, 4.5].forEach((z) => {
    [-0.9, 0.9, 2.7, 4.5].forEach((y) => {
      box(group, [18, 0.18, 1.1], [0, y, z], materials.oak);
    });
    [-8.4, -4.2, 0, 4.2, 8.4].forEach((x) => {
      box(group, [0.18, 6.4, 1], [x, 1.7, z], materials.steel);
    });
  });
  const packageGeometry = new THREE.BoxGeometry(0.84, 1.5, 0.72);
  const packages = new THREE.InstancedMesh(packageGeometry, materials.plaster, 18);
  const matrix = new THREE.Matrix4();
  let cursor = 0;
  [-6.8, -4.8, -2.8, -0.8, 1.2, 3.2, 5.2, 7.2, 8.1].forEach((x, index) => {
    [-4.05, 4.05].forEach((z) => {
      matrix.makeTranslation(x, index % 2 ? 0.08 : 1.86, z);
      packages.setMatrixAt(cursor, matrix);
      cursor += 1;
    });
  });
  group.add(packages);
  const selected = box(group, [1.05, 2.05, 0.9], [3.25, 0.18, -3.75], materials.product);
  tube(group, [[-9, -1.23, 0], [0, -1.16, 0], [3.2, 0.18, -3.1], [9, 0.1, 0]], 0.045, materials.thread);
  addThreshold(group, 9.2, materials.steel);
  group.userData.mechanisms = { selected, packages };
  return group;
}

function buildQueryPassage(materials) {
  const group = makeRoom(4, materials);
  addFloor(group, 21, 10);
  const gates = [-4.5, -1.5, 1.5, 4.5].map((x, index) => {
    const gate = new THREE.Group();
    gate.position.x = x;
    box(gate, [0.42, 6.5, 0.62], [0, 1.5, -3.9], materials.oak);
    box(gate, [0.42, 6.5, 0.62], [0, 1.5, 3.9], materials.oak);
    box(gate, [0.42, 0.62, 8.2], [0, 4.65, 0], materials.plaster);
    box(gate, [0.12, 2.25, 2.5], [0.24, 1.2, index % 2 === 0 ? -3.5 : 3.5], materials.glass);
    torus(gate, 0.18, 0.055, [0, -1.12, 0], materials.time, [0, Math.PI / 2, 0], 32);
    group.add(gate);
    return gate;
  });
  tube(group, [[-9.5, -1.22, 0], [9.5, -1.22, 0]], 0.055, materials.thread);
  for (let index = 0; index < 18; index += 1) {
    box(
      group,
      [0.56, 0.04, 0.09],
      [-7.6 + index * 0.88, -1.03, index % 3 === 0 ? -0.22 : 0.18],
      index % 4 === 0 ? materials.fact : materials.ink,
    );
  }
  [-3, 0, 3].forEach((x) => addPendant(group, [x, 3.4, -3.2], materials));
  addThreshold(group, 9.5, materials.plaster);
  group.userData.mechanisms = { gates };
  return group;
}

function buildToolRoom(materials) {
  const group = makeRoom(5, materials);
  addFloor(group, 19, 15);
  box(group, [0.42, 9, 15], [8.7, 2.6, 0], materials.plaster);
  const presses = [-4, 0, 4].map((x, index) => {
    const root = new THREE.Group();
    root.position.x = x;
    cylinder(root, 1.42, 0.36, [0, -1.08, 0], materials.steel);
    cylinder(root, 0.84, 3.4, [0, 0.78, 0], materials.glass);
    const head = cylinder(root, 1.08, 0.5, [0, 2.5, 0], index === 0 ? materials.product : index === 1 ? materials.time : materials.source);
    for (let rail = 0; rail < 6; rail += 1) {
      const angle = (rail / 6) * Math.PI * 2;
      cylinder(root, 0.045, 3.2, [Math.cos(angle) * 0.94, 0.78, Math.sin(angle) * 0.94], materials.steel);
    }
    group.add(root);
    return { root, head };
  });
  tube(group, [[-7.5, -0.96, 0], [-4, -0.75, 0], [0, -0.75, 0], [4, -0.75, 0], [8, -0.92, 0]], 0.05, materials.thread);
  group.userData.mechanisms = { presses };
  return group;
}

function buildRecipeStudio(materials) {
  const group = makeRoom(6, materials);
  addFloor(group, 21, 17);
  box(group, [0.4, 9, 17], [9.2, 2.5, 0], materials.plaster);
  box(group, [13.5, 0.5, 7.8], [0, -0.74, 0], materials.oak);
  const leftPage = box(group, [5.1, 0.18, 5.8], [-2.55, -0.34, 0], materials.plaster, [0, 0.04, 0.03]);
  const rightPage = box(group, [5.1, 0.18, 5.8], [2.55, -0.34, 0], materials.plaster, [0, -0.04, -0.03]);
  const bowls = [
    [-5, 0.2, -2.7, materials.ingredient],
    [-5.3, 0.2, 2.3, materials.recipe],
    [5.1, 0.2, -2.6, materials.product],
    [5.3, 0.2, 2.4, materials.fact],
  ].map(([x, y, z, material]) => {
    const root = new THREE.Group();
    taperedCylinder(root, 0.72, 0.45, 0.38, [x, y - 0.12, z], material);
    torus(root, 0.72, 0.08, [x, y + 0.08, z], materials.glass, [Math.PI / 2, 0, 0], 48);
    group.add(root);
    return root;
  });
  [-5.15, -4.85, -5.4, -5].forEach((x, index) => {
    sphere(group, 0.2 + index * 0.025, [x, 0.42, -2.7 + (index % 2) * 0.35], index % 2 ? materials.fact : materials.ingredient);
  });
  taperedCylinder(group, 0.5, 0.5, 1.4, [5.2, 0.42, 2.4], materials.glass);
  cylinder(group, 0.53, 0.12, [5.2, 1.15, 2.4], materials.ink);
  cylinder(group, 0.055, 2.2, [-0.8, 0.04, 2.15], materials.steel, [0, 0, Math.PI / 2]);
  sphere(group, 0.32, [-1.95, 0.04, 2.15], materials.steel, [1.35, 0.34, 0.78]);
  torus(group, 1.15, 0.08, [4.2, -0.2, 0], materials.ink, [Math.PI / 2, 0, 0], 56);
  cylinder(group, 0.82, 0.16, [4.2, -0.16, 0], materials.fact);
  tube(group, [[-6.2, 0.3, -2.7], [-2.4, -0.12, -1], [0, -0.12, 0], [3, -0.12, 1], [6.2, 0.3, 2.4]], 0.045, materials.recipeThread);
  tube(group, [[-6.2, 0.34, 2.3], [-1.8, -0.06, 0.7], [2.2, -0.06, -0.7], [6.3, 0.34, -2.6]], 0.038, materials.thread);
  group.userData.mechanisms = { leftPage, rightPage, bowls };
  return group;
}

function buildArchive(materials) {
  const group = makeRoom(7, materials);
  addFloor(group, 20, 14);
  box(group, [0.5, 9, 12], [7.8, 2.6, -0.6], materials.oak);
  const geometry = new THREE.BoxGeometry(0.54, 0.78, 1.5);
  const drawers = new THREE.InstancedMesh(geometry, materials.plaster, 30);
  const matrix = new THREE.Matrix4();
  let cursor = 0;
  for (let column = 0; column < 6; column += 1) {
    for (let row = 0; row < 5; row += 1) {
      matrix.makeTranslation(7.42, -0.78 + row * 1.24, -4.6 + column * 1.58);
      drawers.setMatrixAt(cursor, matrix);
      cursor += 1;
    }
  }
  group.add(drawers);
  const remoteMaterial = materials.glass.clone();
  remoteMaterial.opacity = 0.42;
  const remoteWindow = torus(group, 2.5, 0.22, [1.4, 1.1, -4.7], remoteMaterial, [0, 0, 0], 64);
  const seal = torus(group, 0.72, 0.12, [-2.8, 0.3, 1.8], materials.validated, [Math.PI / 2, 0, 0], 48);
  tube(group, [[-8.5, -1.18, 0], [-2.8, 0.28, 1.8], [4.8, 0.25, 0]], 0.05, materials.thread);
  group.userData.mechanisms = { remoteWindow, remoteMaterial, seal, drawers };
  return group;
}

function buildListeningAlcove(materials) {
  const group = makeRoom(8, materials);
  addFloor(group, 18, 15);
  const ribGeometry = new THREE.BoxGeometry(0.34, 7.4, 1.15);
  const ribs = new THREE.InstancedMesh(ribGeometry, materials.oak, 15);
  const dummy = new THREE.Object3D();
  for (let index = 0; index < 15; index += 1) {
    const angle = -1.15 + (index / 14) * 2.3;
    dummy.position.set(2.4 + Math.cos(angle) * 4.7, 1.9, Math.sin(angle) * 5.4);
    dummy.rotation.y = -angle;
    dummy.updateMatrix();
    ribs.setMatrixAt(index, dummy.matrix);
  }
  group.add(ribs);
  box(group, [7.4, 0.46, 2.2], [-2.6, -0.78, 2.8], materials.oak);
  box(group, [7.4, 1.4, 0.22], [-2.6, -0.05, 3.78], materials.plaster);
  cylinder(group, 0.04, 3.2, [-2.4, 3.4, 0], materials.ink);
  taperedCylinder(group, 0.18, 0.28, 0.52, [-2.4, 1.55, 0], materials.steel);
  sphere(group, 0.22, [-2.4, 1.2, 0], materials.ink, [1, 1.3, 1]);
  box(group, [2.8, 0.34, 1.6], [-2.4, -0.7, 0], materials.stone);
  const aperture = torus(group, 2.05, 0.24, [2.3, 1.1, 0], materials.steel, [0, 0, 0], 72);
  cylinder(group, 1.82, 0.14, [2.3, 1.1, 0.05], materials.glass, [Math.PI / 2, 0, 0]);
  const waveform = tube(
    group,
    [
      [-7, 0.9, 0],
      [-5.7, 1.6, 0],
      [-4.8, 0.35, 0],
      [-3.8, 1.8, 0],
      [-2.7, 0.6, 0],
      [-1.2, 1.2, 0],
      [2.3, 1.1, 0],
      [7.5, 0.2, 0],
    ],
    0.05,
    materials.thread,
  );
  group.userData.mechanisms = { ribs, aperture, waveform };
  return group;
}

function buildProofTable(materials) {
  const group = makeRoom(9, materials);
  addFloor(group, 22, 17);
  box(group, [0.42, 9, 17], [9.8, 2.6, 0], materials.plaster);
  box(group, [15.5, 0.58, 5.2], [0.6, -0.72, 0], materials.oak);
  [-4.8, -1.4, 2, 5.4].forEach((x, index) => {
    const material = [materials.product, materials.fact, materials.source, materials.time][index];
    box(group, [1.6, 0.08, 1.05], [x, -0.37, 0], material, [0, index % 2 ? -0.08 : 0.08, 0]);
  });
  box(group, [1.1, 2.2, 1.15], [-4.8, 0.75, -1.55], materials.oak);
  box(group, [3.1, 0.2, 2.4], [1.9, -0.28, 1.45], materials.plaster, [0, -0.08, 0]);
  cylinder(group, 1.2, 0.12, [0.1, -0.34, 0], materials.plaster);
  torus(group, 1.18, 0.07, [0.1, -0.27, 0], materials.steel, [Math.PI / 2, 0, 0], 64);
  taperedCylinder(group, 0.62, 0.42, 0.42, [0.1, -0.03, 0], materials.recipe);
  sphere(group, 0.22, [0.05, 0.26, 0], materials.fact);
  cylinder(group, 0.055, 1.9, [3.8, -0.15, 1.15], materials.steel, [0, 0, Math.PI / 2]);
  sphere(group, 0.28, [2.84, -0.15, 1.15], materials.steel, [1.3, 0.32, 0.78]);
  [-2.8, 3.1].forEach((x) => {
    box(group, [2.1, 0.36, 2.2], [x, -1.62, 0], materials.ink);
    box(group, [2.1, 2.3, 0.3], [x, -2.15, 1.05], materials.ink);
  });
  [0.8, 4.6].forEach((x) => addPendant(group, [x, 3.1, 0], materials));
  const distantObservatory = makeObservatory(group, materials, [7.7, 2.4, 0], 0.34);
  const validatedPath = tube(group, [[-7.2, -0.16, 0], [-4.8, -0.16, 0], [-1.4, -0.16, 0], [2, -0.16, 0], [5.4, -0.16, 0], [7.7, 2.4, 0]], 0.052, materials.thread);
  group.userData.mechanisms = { distantObservatory, validatedPath };
  return group;
}

export function createWorld(scene) {
  const materials = makeMaterials();
  const worldRoot = new THREE.Group();
  const rooms = [
    buildAtrium(materials),
    buildClaimShell(materials),
    buildEvidenceChamber(materials),
    buildPantry(materials),
    buildQueryPassage(materials),
    buildToolRoom(materials),
    buildRecipeStudio(materials),
    buildArchive(materials),
    buildListeningAlcove(materials),
    buildProofTable(materials),
  ];
  rooms.forEach((room) => worldRoot.add(room));

  const connectorPoints = ROOM_CENTERS.map((x, index) => [
    x,
    index === 2 || index === 8 ? 0.4 : -1.24,
    index % 2 === 0 ? 0 : 0.18,
  ]);
  const connector = tube(worldRoot, connectorPoints, 0.035, materials.mutedThread);
  scene.add(worldRoot);

  const semanticMaterials = {
    Product: materials.product,
    Fact: materials.fact,
    Source: materials.source,
    Time: materials.time,
  };

  const update = (journeyProgress, scenarioType = "Fact") => {
    const scenePosition = clamp01(journeyProgress) * (rooms.length - 1);
    const segment = Math.min(rooms.length - 1, Math.floor(scenePosition + 0.0001));
    materials.product.emissiveIntensity = 0.12;
    materials.fact.emissiveIntensity = 0.06;
    materials.source.emissiveIntensity = 0.05;
    materials.time.emissiveIntensity = 0.08;
    materials.validated.emissiveIntensity = 0.12;

    rooms.forEach((room, index) => {
      room.visible = Math.abs(index - scenePosition) < 1.35;
      const local = smooth(scenePosition - index + 0.72);
      const mechanism = room.userData.mechanisms;

      if (index === 0) {
        mechanism.root.rotation.z = local * 0.08;
        mechanism.rings.forEach((ring, ringIndex) => {
          ring.rotation.z = local * (ringIndex % 2 ? -0.12 : 0.12);
        });
      } else if (index === 1) {
        mechanism.fragments.forEach((fragment, fragmentIndex) => {
          fragment.position.y = 1.5 + fragmentIndex * 0.36 + local * (0.45 + fragmentIndex * 0.12);
          fragment.rotation.y = local * (fragmentIndex % 2 ? -0.42 : 0.42);
        });
        mechanism.claim.material.opacity = 0.34 - local * 0.12;
      } else if (index === 2) {
        mechanism.rings.forEach((ring, ringIndex) => {
          ring.position.x = (-3.6 + ringIndex * 2.4) * (0.55 + local * 0.45);
          ring.rotation.x = (1 - local) * 0.12 * (ringIndex - 1.5);
        });
      } else if (index === 3) {
        mechanism.selected.scale.setScalar(0.9 + local * 0.13);
        materials.product.emissiveIntensity = 0.12 + local * 0.18;
      } else if (index === 4) {
        mechanism.gates.forEach((gate, gateIndex) => {
          const gateLocal = smooth(local * 4 - gateIndex);
          gate.position.y = -0.18 * (1 - gateLocal);
          gate.rotation.x = (1 - gateLocal) * 0.035;
        });
      } else if (index === 5) {
        mechanism.presses.forEach(({ head }, pressIndex) => {
          const pressLocal = smooth(local * 3 - pressIndex);
          head.position.y = 2.5 - Math.sin(pressLocal * Math.PI) * 0.72;
        });
      } else if (index === 6) {
        mechanism.bowls.forEach((bowl, bowlIndex) => {
          const bowlLocal = smooth(local * 4 - bowlIndex);
          bowl.scale.setScalar(0.82 + bowlLocal * 0.18);
        });
        mechanism.leftPage.rotation.z = 0.03 - local * 0.03;
        mechanism.rightPage.rotation.z = -0.03 + local * 0.03;
      } else if (index === 7) {
        mechanism.remoteMaterial.opacity = 0.42 - local * 0.3;
        mechanism.seal.rotation.z = local * Math.PI * 0.5;
        materials.validated.emissiveIntensity = 0.12 + local * 0.18;
      } else if (index === 8) {
        mechanism.aperture.rotation.z = local * 0.18;
        mechanism.waveform.scale.x = 0.55 + local * 0.45;
      } else if (index === 9) {
        mechanism.distantObservatory.root.rotation.z = local * 0.12;
        materials.validated.emissiveIntensity = 0.12 + local * 0.26;
      }
    });

    Object.entries(semanticMaterials).forEach(([type, material]) => {
      const active = type === scenarioType;
      material.emissiveIntensity = Math.max(
        material.emissiveIntensity,
        active ? 0.22 : 0.06,
      );
    });
    connector.visible = segment < rooms.length;
  };

  const dispose = () => {
    const geometries = new Set();
    const disposableMaterials = new Set(Object.values(materials));
    worldRoot.traverse((object) => {
      if (object.geometry) geometries.add(object.geometry);
      if (Array.isArray(object.material)) {
        object.material.forEach((item) => disposableMaterials.add(item));
      } else if (object.material) {
        disposableMaterials.add(object.material);
      }
    });
    geometries.forEach((geometry) => geometry.dispose());
    disposableMaterials.forEach((material) => material.dispose());
    scene.remove(worldRoot);
  };

  return {
    root: worldRoot,
    rooms,
    materials,
    semanticMaterials,
    update,
    dispose,
  };
}
