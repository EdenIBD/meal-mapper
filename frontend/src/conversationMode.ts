export function effectiveAgentMode(
  requested: "live" | "replay",
  liveConfigured: boolean,
): "live" | "replay" {
  return requested === "live" && !liveConfigured ? "replay" : requested;
}

export function compatibleConversationSession(
  session: { session_id: string; mode: "live" | "replay" } | undefined,
  mode: "live" | "replay",
): string | undefined {
  return session?.mode === mode ? session.session_id : undefined;
}
