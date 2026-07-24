import assert from "node:assert/strict";
import test from "node:test";
// @ts-expect-error Node strip-types requires the explicit TypeScript extension.
import { parseVoiceCommand } from "./voiceCommands.ts";

test("parses explicit Romanian and English navigation commands", () => {
  assert.deepEqual(parseVoiceCommand("Deschide Recipe Studio"), {
    kind: "navigate",
    page: "recipes",
    label: "Recipe Studio",
  });
  assert.deepEqual(parseVoiceCommand("go to Graph Explorer"), {
    kind: "navigate",
    page: "graph",
    label: "Graph Explorer",
  });
});

test("does not treat ordinary food questions as navigation", () => {
  assert.equal(parseVoiceCommand("Which recipes contain milk?"), undefined);
  assert.equal(parseVoiceCommand("Ce produse au lapte?"), undefined);
});

test("keeps recipe intent and parses private call controls", () => {
  const intent = "Pregătește o rețetă pentru două porții fără lapte";
  assert.deepEqual(parseVoiceCommand(intent), { kind: "recipe", intent });
  assert.deepEqual(parseVoiceCommand("Încheie apelul"), { kind: "end" });
  assert.deepEqual(parseVoiceCommand("oprește microfonul"), { kind: "mute" });
});

test("rejects destructive or arbitrary browser commands", () => {
  assert.equal(parseVoiceCommand("șterge conversația"), undefined);
  assert.equal(parseVoiceCommand("deschide https://example.com"), undefined);
  assert.equal(parseVoiceCommand("rulează MATCH n DELETE n"), undefined);
});
