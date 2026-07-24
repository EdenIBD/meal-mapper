import assert from "node:assert/strict";
import { readFile, stat } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const presentationDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repoDir = path.resolve(presentationDir, "..");

const readJson = async (file) => JSON.parse(await readFile(file, "utf8"));
const snapshotPath = path.join(presentationDir, "public/data/foodgraph-demo-snapshot.json");
const snapshot = await readJson(snapshotPath);
const manifest = await readJson(path.join(repoDir, "data/fixtures/manifest.json"));
const products = await readJson(path.join(repoDir, "data/fixtures/products.json"));
const index = await readFile(path.join(presentationDir, "src/index.html"), "utf8");
const styles = await readFile(path.join(presentationDir, "src/styles.css"), "utf8");
const controller = await readFile(path.join(presentationDir, "src/presentation-controller.js"), "utf8");
const sceneWorld = await readFile(path.join(presentationDir, "src/scene-world.js"), "utf8");
const graph2d = await readFile(path.join(presentationDir, "src/graph-2d.js"), "utf8");

assert.equal(snapshot.snapshot.id, manifest.snapshot_id, "Presentation snapshot ID must match the committed manifest");
assert.equal(snapshot.snapshot.capturedAt, manifest.captured_at, "Presentation capture time must match the committed manifest");
assert.equal(snapshot.snapshot.fixtureSha256, manifest.fixture.sha256, "Presentation fixture hash must match the committed manifest");
assert.equal(snapshot.snapshot.database, "foodgraph", "Database name must remain foodgraph");
assert.equal(snapshot.questions.length, 3, "Three deterministic scenarios are required");

const product = products.find((item) => item.code === snapshot.product.code);
assert(product, "Selected presentation product must exist in the committed fixture");
assert(product.allergens_tags.includes("en:milk"), "The milk declaration must be present in the committed structured field");
assert.equal(snapshot.product.name, product.product_name, "Product name must match the committed fixture");
assert.equal(snapshot.source.type, "crowdsourced_database", "Open Food Facts must be identified as crowdsourced");

const forbiddenCypher = /\b(?:CREATE|MERGE|DELETE|SET|REMOVE|DROP|LOAD\s+CSV|FOREACH|CALL)\b/i;
const allowedRelationships = new Set([
  "HAS_FACT",
  "VALUE_NODE",
  "OBSERVED_IN",
  "ATTRIBUTED_TO",
]);
for (const scenario of snapshot.questions) {
  assert(!forbiddenCypher.test(scenario.generatedCypher), `${scenario.id} query must remain read-only`);
  assert(/\bLIMIT\s+(?:[1-9]|[1-4]\d|50)\b/i.test(scenario.generatedCypher), `${scenario.id} query must have a literal LIMIT`);
  assert(scenario.generatedCypher.includes("$"), `${scenario.id} query must use parameters`);
  assert.equal(scenario.evidencePath.length, 4, `${scenario.id} must expose Product → Fact → Source → Time`);
  for (const [, relationship] of scenario.generatedCypher.matchAll(/\[:([A-Z_]+)\]/g)) {
    assert(allowedRelationships.has(relationship), `${scenario.id} uses unsupported relationship ${relationship}`);
  }
}

const milkScenario = snapshot.questions.find((scenario) => scenario.id === "milk");
const timeScenario = snapshot.questions.find((scenario) => scenario.id === "time");
assert(milkScenario, "Milk scenario is required");
assert(timeScenario, "Time scenario is required");
assert.match(
  milkScenario.generatedCypher,
  /HAS_FACT[\s\S]+VALUE_NODE[\s\S]+Allergen[\s\S]+OBSERVED_IN/,
  "Categorical allergen evidence must use HAS_FACT → VALUE_NODE → Allergen → OBSERVED_IN",
);
assert(!milkScenario.generatedCypher.includes("f.value_text"), "Categorical allergen facts do not use f.value_text");
assert(!timeScenario.generatedCypher.includes("s.snapshot_id"), "Source.snapshot_id is not in the approved query property allowlist");

assert.equal((index.match(/<section[^>]+class="chapter(?:\s|")/g) ?? []).length, 10, "Presentation must contain ten narrative chapters");
assert(index.includes("Product <i>→</i> Fact <i>→</i> Source <i>→</i> Time"), "Central evidence path must remain visible as HTML");
assert(index.includes("Open Food Facts · crowdsourced"), "Crowdsourced source label must remain visible");
assert(index.includes("prefers-reduced-motion") || styles.includes("prefers-reduced-motion"), "Reduced motion support is required");
assert(index.includes("voice-replay-button") && index.includes("voice-text-input"), "Voice chapter needs recorded and text fallback controls");
assert(index.includes("Runtime mode: validated snapshot"), "The compact runtime control must keep an accessible name");
assert(index.includes('id="chapter-query"'), "The visible chapter query must remain scenario-addressable");
for (let chapter = 0; chapter < 10; chapter += 1) {
  assert(
    new RegExp(`^\\s{2}${chapter}: \\{`, "m").test(controller),
    `Static fallback metadata must cover chapter ${chapter + 1}`,
  );
  const fallbackName = `chapter-${String(chapter + 1).padStart(2, "0")}.png`;
  assert(controller.includes(fallbackName), `${fallbackName} must be wired to its own chapter`);
  const publicFallbackPath = path.join(presentationDir, "public/fallback", fallbackName);
  const distFallbackPath = path.join(presentationDir, "dist/fallback", fallbackName);
  const fallbackStat = await stat(publicFallbackPath);
  assert(fallbackStat.size > 20_000, `${fallbackName} must contain a rendered room image`);
  const publicFallback = await readFile(publicFallbackPath);
  assert.deepEqual(
    [...publicFallback.subarray(0, 8)],
    [137, 80, 78, 71, 13, 10, 26, 10],
    `${fallbackName} must contain real PNG bytes`,
  );
  assert.deepEqual(
    await readFile(distFallbackPath),
    publicFallback,
    `${fallbackName} must be copied byte-for-byte into dist`,
  );
}
assert(
  /const chapterStates = \[[\s\S]+const state = chapterStates\[chapter\]/.test(graph2d),
  "The 2D fallback must define and select chapter-specific states",
);
const roomCenters = sceneWorld.match(/export const ROOM_CENTERS = Object\.freeze\(\[([\s\S]*?)\]\);/)?.[1]
  .split(",")
  .map((value) => value.trim())
  .filter(Boolean);
const cameraStops = sceneWorld.match(/export const CAMERA_STOPS = Object\.freeze\(\[([\s\S]*?)\]\);/)?.[1]
  .match(/\{ camera:/g);
const roomBuilders = sceneWorld.match(/const rooms = \[([\s\S]*?)\];/)?.[1]
  .match(/build[A-Z]\w+\(materials\)/g);
assert.equal(roomCenters?.length, 10, "The immersive world must expose ten room centers");
assert.equal(cameraStops?.length, 10, "The immersive journey must expose ten camera stops");
assert.equal(roomBuilders?.length, 10, "The immersive world must build ten distinct room groups");
assert(controller.includes('fetch("/api/meta"'), "Local live mode must probe the repository's metadata endpoint");
assert(controller.includes('payload.database !== "foodgraph"'), "Local live mode must require the foodgraph database");
assert(controller.includes("payload.fixture?.snapshot_id !== this.data.snapshot.id"), "Local live mode must require the active reviewed snapshot");
assert(controller.includes("payload.fixture?.sha256 !== this.data.snapshot.fixtureSha256"), "Local live mode must require the reviewed fixture hash");
assert(!index.includes("fonts.googleapis.com"), "Runtime Google Fonts are forbidden");
assert(!styles.includes("@import url("), "Runtime CSS imports are forbidden");

for (const file of [
  "public/fallback/evidence-constellation.svg",
  "public/fallback/product-discovery.svg",
  "public/fallback/recipe-evidence.svg",
  "foodgraph-live-presentation.backup.html",
  "README-DEMO.md",
  "ARCHITECTURE.md",
]) {
  const fileStat = await stat(path.join(presentationDir, file));
  assert(fileStat.size > 0, `${file} must exist and be non-empty`);
}

const distIndex = await readFile(path.join(presentationDir, "dist/index.html"), "utf8");
assert(!/https?:\/\/(?:fonts\.googleapis|cdn\.jsdelivr|unpkg)\./i.test(distIndex), "Built presentation must not use runtime CDNs");

console.log("Presentation validation passed");
console.log(`- snapshot: ${snapshot.snapshot.id}`);
console.log(`- product: ${snapshot.product.name} (${snapshot.product.code})`);
console.log(`- scenarios: ${snapshot.questions.length}`);
console.log("- chapters: 10");
console.log("- immersive spaces: 10");
console.log("- fallbacks: 10 chapter-specific rendered rooms + 2D + text");
