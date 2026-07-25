import type {
  ActivityItem,
  AgentResponse,
  AuditResponse,
  ConversationResponse,
  EvaluationResponse,
  ExternalRecipeCatalogResponse,
  ExplorerEntityType,
  ExplorerProductsResponse,
  MetaResponse,
  NeighborhoodResponse,
  QueryResponse,
  QuestionSet,
  RecipeCatalogResponse,
  RecipeComposeResponse,
  RecipeDiet,
  SavedConversation,
  SearchResponse,
  LocalUser,
  UserRecipe,
} from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as
      | { detail?: string | Array<{ msg?: string }> }
      | null;
    const detail = body?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((item) => item.msg).filter(Boolean).join("; ")
          : undefined;
    throw new Error(message || `Meal Mapper returned HTTP ${response.status}.`);
  }
  return (await response.json()) as T;
}

export const api = {
  me: () => request<{ user: LocalUser | null }>("/api/auth/me"),
  register: (body: { email: string; password: string; display_name: string; remember: boolean }) =>
    request<{ user: LocalUser }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  login: (body: { email: string; password: string; remember: boolean }) =>
    request<{ user: LocalUser }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  logout: () => request<{ cleared: boolean }>("/api/auth/logout", { method: "POST" }),
  updateSettings: (preferences: Record<string, unknown>) =>
    request<{ settings: Record<string, unknown> }>("/api/auth/settings", {
      method: "PUT",
      body: JSON.stringify({ preferences }),
    }),
  userRecipes: () => request<{ recipes: UserRecipe[] }>("/api/me/recipes"),
  createUserRecipe: (body: {
    title: string;
    summary: string;
    body: Record<string, unknown>;
    source?: Record<string, unknown>;
  }) => request<UserRecipe>("/api/me/recipes", { method: "POST", body: JSON.stringify(body) }),
  updateUserRecipe: (id: string, body: {
    title: string;
    summary: string;
    body: Record<string, unknown>;
    source?: Record<string, unknown>;
  }) => request<UserRecipe>(`/api/me/recipes/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(body) }),
  publishUserRecipe: (id: string) =>
    request<UserRecipe>(`/api/me/recipes/${encodeURIComponent(id)}/publish`, { method: "POST" }),
  activity: (limit = 50, offset = 0, query = "", kind = "all") =>
    request<{ items: ActivityItem[]; has_more: boolean }>(
      `/api/me/activity?limit=${limit}&offset=${offset}&q=${encodeURIComponent(query)}&kind=${encodeURIComponent(kind)}`,
    ),
  activityItem: (id: string) =>
    request<ActivityItem>(`/api/me/activity/${encodeURIComponent(id)}`),
  meta: async () => {
    const value = await request<{
      database: string;
      neo4j: { version: string };
      fixture: { snapshot_id: string; sha256: string; product_count: number };
      graph: {
        nodes?: number | Record<string, number>;
        relationships?: number | Record<string, number>;
        vector_index?: { state?: string } | null;
      };
      recipe_fixture?: { recipe_count?: number };
      external_recipe_fixture?: MetaResponse["external_recipe_fixture"];
      retrieval?: MetaResponse["retrieval"];
      models: { query: string; embedding: string; agent?: string | null };
      live_model_configured?: boolean;
      mode: string;
      voice?: MetaResponse["voice"];
    }>("/api/meta");
    return {
      database: value.database,
      neo4j_version: value.neo4j.version,
      snapshot_id: value.fixture.snapshot_id,
      fixture_sha256: value.fixture.sha256,
      product_count: value.fixture.product_count,
      vector_index: value.graph.vector_index?.state || "unavailable",
      query_model: value.models.query,
      embedding_model: value.models.embedding,
      agent_model: value.models.agent,
      live_model_configured:
        value.live_model_configured ?? value.mode !== "offline",
      runtime_mode: value.mode,
      recipe_count: value.recipe_fixture?.recipe_count,
      external_recipe_fixture: value.external_recipe_fixture,
      retrieval: value.retrieval,
      voice: value.voice,
      graph_node_count: typeof value.graph.nodes === "number"
        ? value.graph.nodes
        : Object.values(value.graph.nodes || {}).reduce((total, count) => total + count, 0),
      graph_relationship_count: typeof value.graph.relationships === "number"
        ? value.graph.relationships
        : Object.values(value.graph.relationships || {}).reduce((total, count) => total + count, 0),
    } satisfies MetaResponse;
  },
  questions: async () => {
    const value = await request<{
      search: string;
      text2cypher: string;
      audit: { question: string; code: string; allergen_tag: string };
      agent?: string;
    }>("/api/questions");
    return {
      ground: value.search,
      query: value.text2cypher,
      audit: value.audit.question,
      agent: value.agent || "Find a relevant chocolate spread and prove one of its allergen claims.",
      audit_code: value.audit.code,
      audit_allergen: value.audit.allergen_tag,
    } satisfies QuestionSet;
  },
  evaluation: () => request<EvaluationResponse>("/api/evaluation"),
  recipes: () => request<RecipeCatalogResponse>("/api/recipes"),
  externalRecipes: (query = "", limit = 24, offset = 0, diet = "") =>
    request<ExternalRecipeCatalogResponse>(
      `/api/external-recipes?q=${encodeURIComponent(query)}&diet=${encodeURIComponent(diet)}&limit=${limit}&offset=${offset}`,
    ),
  composeRecipe: (
    recipeId: string,
    body: {
      servings: number;
      selections: Record<string, string>;
      excluded_declared_allergens: string[];
    },
    signal?: AbortSignal,
    recordHistory = true,
  ) =>
    request<RecipeComposeResponse>(
      `/api/recipes/${encodeURIComponent(recipeId)}/compose?record_history=${recordHistory}`,
      {
        method: "POST",
        body: JSON.stringify(body),
        signal,
      },
    ),
  generateRecipe: (
    body: {
      prompt: string;
      diet: RecipeDiet;
      servings: number;
      excluded_declared_allergens: string[];
    },
    signal?: AbortSignal,
    recordHistory = true,
  ) =>
    request<RecipeComposeResponse>(`/api/recipes/generate?record_history=${recordHistory}`, {
      method: "POST",
      body: JSON.stringify(body),
      signal,
    }),
  search: async (question: string, recordHistory = true) => {
    const value = await request<SearchResponse & { mode?: string }>(
      `/api/search?record_history=${recordHistory}`,
      {
      method: "POST",
      body: JSON.stringify({ question }),
      },
    );
    return {
      ...value,
      fallback_used: value.fallback_used ?? value.mode === "reviewed-fallback",
    };
  },
  query: (question: string, recordHistory = true) =>
    request<QueryResponse>(`/api/text2cypher?record_history=${recordHistory}`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),
  audit: (code: string, allergenTag: string, recordHistory = true) =>
    request<AuditResponse>(`/api/audit?record_history=${recordHistory}`, {
      method: "POST",
      body: JSON.stringify({ code, allergen_tag: allergenTag }),
    }),
  neighborhood: (code: string) =>
    request<NeighborhoodResponse>(`/api/products/${encodeURIComponent(code)}/neighborhood`),
  explorerProducts: (
    query: string,
    entityType: ExplorerEntityType,
    limit = 12,
    offset = 0,
    recordHistory = false,
  ) =>
    request<ExplorerProductsResponse>(
      `/api/explorer/products?q=${encodeURIComponent(query)}&entity_type=${entityType}&limit=${limit}&offset=${offset}&record_history=${recordHistory}`,
    ),
  agent: (question: string, mode: "live" | "replay") =>
    request<AgentResponse>("/api/agent", {
      method: "POST",
      body: JSON.stringify({
        scenario: "search-audit",
        mode,
        ...(mode === "live" ? { question } : {}),
      }),
    }),
  conversationTurn: (
    question: string,
    mode: "live" | "replay",
    sessionId?: string,
    channel: "text" | "voice" = "text",
    privateCall = false,
  ) =>
    request<ConversationResponse>("/api/conversations/turn", {
      method: "POST",
      body: JSON.stringify({
        question,
        mode,
        channel,
        private_call: privateCall,
        language: navigator.language || "en",
        ...(sessionId ? { session_id: sessionId } : {}),
      }),
    }),
  clearConversation: (sessionId: string) =>
    request<{ cleared: boolean }>(
      `/api/conversations/${encodeURIComponent(sessionId)}`,
      { method: "DELETE" },
    ),
  conversation: (sessionId: string) =>
    request<ConversationResponse>(
      `/api/conversations/${encodeURIComponent(sessionId)}`,
    ),
  conversations: () =>
    request<{ conversations: SavedConversation[] }>(
      "/api/me/conversations",
    ),
  realtimeVoiceToken: () => request<{
    provider: "elevenlabs";
    token: string;
    model: string;
    language: string;
    max_session_seconds: number;
    vad_silence_threshold_secs: number;
  }>("/api/voice/realtime-token"),
  voiceConversationUrl: () => request<{
    provider: "elevenlabs";
    signed_url: string;
  }>("/api/voice/conversation-url"),
  voicePlaybackUrl: (sessionId: string, turnIndex: number) =>
    `/api/voice/speak/${encodeURIComponent(sessionId)}/${turnIndex}`,
  voiceGreetingUrl: () => "/api/voice/greeting",
  transcribe: async (audio: Blob) => {
    const body = new FormData(); body.append("file", audio, "voice.webm"); body.append("language", navigator.language.startsWith("ro") ? "ron" : "eng");
    const result = await fetch("/api/voice/transcribe", { method: "POST", credentials: "same-origin", body });
    if (!result.ok) { const value = await result.json().catch(() => null) as { detail?: string } | null; throw new Error(value?.detail || "Voice transcription failed. You can continue by typing."); }
    return result.json() as Promise<{ text: string; language: string }>;
  },
};
