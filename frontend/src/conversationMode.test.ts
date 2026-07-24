import assert from "node:assert/strict";
import test from "node:test";
// @ts-expect-error Node strip-types requires the explicit TypeScript extension.
import { compatibleConversationSession, effectiveAgentMode } from "./conversationMode.ts";

test("saved live chats fall back without reusing their incompatible session", () => {
  const mode = effectiveAgentMode("live", false);
  assert.equal(mode, "replay");
  assert.equal(
    compatibleConversationSession(
      { session_id: "saved-live-session", mode: "live" },
      mode,
    ),
    undefined,
  );
});

test("compatible sessions are reused when their runtime mode is available", () => {
  const mode = effectiveAgentMode("live", true);
  assert.equal(mode, "live");
  assert.equal(
    compatibleConversationSession(
      { session_id: "saved-live-session", mode: "live" },
      mode,
    ),
    "saved-live-session",
  );
});
