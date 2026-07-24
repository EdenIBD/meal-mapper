import type { QueryResponse } from "./types";

export function queryGeneratorUnavailable(query?: QueryResponse) {
  if (!query) return false;
  return !query.generated_cypher && Boolean(
    query.fallback_used ||
    query.error ||
    query.fallback_reason?.toLowerCase().includes("generation") ||
    query.rejection_reason?.toLowerCase().includes("generation"),
  );
}
