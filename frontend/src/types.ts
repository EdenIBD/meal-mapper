export type Scene = "ground" | "query" | "audit" | "agent";

export type PageId =
  | "ask"
  | "recipes"
  | "library"
  | "conversations"
  | "graph"
  | "query"
  | "audit"
  | "evaluation"
  | "data"
  | "system";

export type StageState =
  | "waiting"
  | "running"
  | "passed"
  | "rejected"
  | "fallback"
  | "unavailable"
  | "withheld"
  | "not_required";

export interface MetaResponse {
  database: string;
  neo4j_version: string;
  snapshot_id: string;
  fixture_sha256: string;
  product_count: number;
  vector_index: string;
  query_model: string;
  embedding_model: string;
  agent_model?: string | null;
  live_model_configured: boolean;
  runtime_mode: string;
  recipe_count?: number;
  graph_node_count?: number;
  graph_relationship_count?: number;
  external_recipe_fixture?: {
    sha256: string;
    recipe_count: number;
    source?: {
      name?: string;
      url?: string;
      license?: string;
      retrieved_at?: string;
    };
    coverage?: {
      recipes?: number;
      recipes_with_match?: number;
      ingredient_occurrences?: number;
      matched_ingredient_occurrences?: number;
      matched_concepts?: number;
      recipes_with_product_link?: number;
      product_linked_occurrences?: number;
      product_linked_concepts?: number;
      recipes_with_taxonomy_extension?: number;
      taxonomy_extension_occurrences?: number;
      taxonomy_extension_concepts?: number;
      recipes_with_vocabulary_resolution?: number;
      vocabulary_resolved_occurrences?: number;
      vocabulary_resolved_concepts?: number;
      unresolved_occurrences?: number;
      unresolved_concepts?: number;
    };
    taxonomy_extension?: {
      explicit_extension?: boolean;
      product_observed?: boolean;
      sha256?: string;
      taxon_count?: number;
      relationship?: string;
      source?: {
        provider?: string;
        source_url?: string;
        source_commit?: string;
        license?: string;
        attribution?: string;
        retrieved_at?: string;
      };
      binding?: {
        recipe_snapshot_sha256?: string;
        product_fixture_sha256?: string;
        matcher_version?: string;
      };
    };
    bridge?: {
      mode?: string;
      lexical_links?: number;
      semantic_links?: number;
      reviewed_links?: number;
    };
  };
  retrieval?: {
    mode?: string;
    lexical_index?: string;
    semantic_index?: string;
    lexical_weight?: number;
    semantic_weight?: number;
  };
  voice?: {
    provider: string;
    agent_configured: boolean;
    realtime_stt_configured: boolean;
    tts_configured: boolean;
    language: string;
    max_session_seconds: number;
    vad_silence_threshold_secs: number;
  };
}

export interface QuestionSet {
  ground: string;
  query: string;
  audit: string;
  agent: string;
  audit_code: string;
  audit_allergen: string;
}

export interface EvidenceItem {
  fact_id: string;
  predicate: string;
  value?: string | number | null;
  source_id: string;
  source_field?: string | null;
  source_url: string;
  captured_at: string;
  source_agent?: string | null;
  confidence?: number | null;
  confidence_kind?: string | null;
}

export interface Candidate {
  code: string;
  product: string;
  nutriscore?: string | null;
  image_url?: string | null;
  score?: number | null;
  brands: string[];
  declared_allergens: string[];
  evidence: EvidenceItem[];
}

export interface SearchResponse {
  question: string;
  answer: string;
  candidates: Candidate[];
  fallback_used: boolean;
  retrieval_mode?: string;
  applied_filters?: Record<string, unknown>;
  disclaimer: string;
}

export interface NeighborhoodNode {
  id: string;
  label: string;
  value: string;
  predicate?: string;
  source_field?: string | null;
}

export interface NeighborhoodEdge {
  source: string;
  target: string;
  type: string;
}

export interface NeighborhoodResponse {
  code: string;
  nodes: NeighborhoodNode[];
  edges: NeighborhoodEdge[];
}

export type ExplorerEntityType = "product" | "brand" | "ingredient" | "allergen";

export interface ExplorerProduct {
  code: string;
  product: string;
  brands: string[];
  declared_allergens: string[];
  nutriscore?: string | null;
  image_url?: string | null;
  entity_label?: string;
  product_count?: number;
}

export interface ExplorerProductsResponse {
  query: string;
  entity_type: ExplorerEntityType;
  results: ExplorerProduct[];
  total: number;
  offset: number;
  has_more: boolean;
}

export interface QueryValidation {
  valid: boolean;
  error?: string | null;
  cypher?: string | null;
}

export interface QueryResponse {
  question: string;
  input_mode?: "natural_language";
  generation_mode?: string;
  generated_cypher?: string | null;
  executed_cypher?: string | null;
  cypher?: string | null;
  validation: QueryValidation;
  explain?: { ok?: boolean; operator_type?: string | null } | null;
  rows: Record<string, unknown>[];
  error?: string | null;
  fallback_used: boolean;
  fallback_reason?: string | null;
  rejection_reason?: string | null;
}

export interface AuditTraversal {
  cypher: string;
  read_only: true;
  executed: boolean;
}

export interface VerifiedAuditResponse {
  status: "verified";
  target: { code: string; allergen_tag: string };
  answer: string;
  candidate?: Candidate;
  evidence: {
    code: string;
    fact_id: string;
    declared_allergen: string;
    source_field: string;
    source_url: string;
    captured_at: string;
    source_modified_at?: number;
    source_agent: string;
    confidence: number;
    confidence_kind: string;
  };
  traversal: AuditTraversal;
}

export type AuditWithheldReason = "product_not_found" | "allergen_not_declared" | "provenance_missing";

export interface WithheldAuditResponse {
  status: "withheld";
  target: { code: string; allergen_tag: string };
  reason: { code: AuditWithheldReason; message: string };
  traversal: AuditTraversal;
}

export type AuditResponse = VerifiedAuditResponse | WithheldAuditResponse;

export interface AgentTraceItem {
  step: number;
  tool: string;
  duration_ms?: number;
  result: Record<string, unknown>;
}

export interface AgentResponse {
  mode?: "live" | "replay";
  question?: string;
  context_resolution?:
    | "new-search-audit"
    | "bounded-live-history"
    | "certificate-reuse"
    | "previous-set-allergen-filter"
    | "previous-set-comparison"
    | "live-clarification";
  content: string;
  trace: AgentTraceItem[];
  steps: number;
  certificate: {
    grounding_check: string;
    answer_mode?: string;
    audited_claims?: Array<Record<string, string>>;
    tools_used: string[];
    product_ids: string[];
    fact_ids: string[];
    sources: string[];
    fallback_used: boolean;
    steps: number;
    cypher?: string | null;
  };
}

export interface ConversationTurn {
  index: number;
  question: string;
  response: AgentResponse;
}

export interface ConversationResponse {
  session_id: string;
  mode: "live" | "replay";
  turn_count: number;
  max_turns: number;
  can_continue: boolean;
  turns: ConversationTurn[];
  latest: AgentResponse;
}

export interface SavedConversation {
  id: string;
  title: string;
  mode: "live" | "replay";
  language: string;
  created_at: string;
  updated_at: string;
  turns: ConversationTurn[];
}

export interface EvaluationKindResult {
  cases: number;
  passed: number;
  pass_rate: number;
}

export interface EvaluationFailure {
  id: string;
  kind: string;
  question: string;
  anchor_code?: string | null;
  category_tag?: string | null;
  vector_constraint_precision?: number | null;
  graph_constraint_precision?: number | null;
  graph_source_coverage?: number | null;
  anchor_in_vector?: boolean | null;
  anchor_in_graph?: boolean | null;
  vector_result_count?: number | null;
  graph_result_count?: number | null;
  failure_reasons: string[];
}

export interface EvaluationResponse {
  benchmark_version: number;
  fixture_sha256: string;
  generated_at: string;
  query_model: string;
  embedding_model: string;
  execution_mode: string;
  benchmark_sha256: string;
  evaluator_sha256: string;
  evaluator_version: number;
  summary: {
    case_count: number;
    passed: number;
    failed: number;
    pass_rate: number;
    by_kind: Record<string, EvaluationKindResult>;
    retrieval: {
      mean_vector_constraint_precision: number;
      mean_graph_constraint_precision: number;
      mean_graph_source_coverage: number;
    };
  };
  retrieval_diagnostics: Array<{
    id: string;
    anchor_code: string;
    anchor_in_vector: boolean | null;
    anchor_vector_rank: number | null;
    anchor_vector_score: number | null;
    anchor_hybrid_rank: number | null;
    anchor_semantic_score: number | null;
    anchor_lexical_score: number | null;
    anchor_combined_score: number | null;
  }>;
  failed_cases: EvaluationFailure[];
}

export interface RecipeCatalogItem {
  id: string;
  name: string;
  description: string;
  base_servings: number;
  total_time_minutes: number;
  ingredient_count: number;
  step_count: number;
  image_url?: string | null;
}

export interface RecipeCatalogResponse {
  recipes: RecipeCatalogItem[];
  recipe_fixture_sha256: string;
  product_fixture_sha256: string;
}

export interface ExternalRecipeItem {
  id: string;
  title: string;
  summary: string;
  url: string;
  revision_url: string;
  revision_id: number;
  revision_timestamp: string;
  ingredients: string[];
  ingredient_lines: string[];
  steps: string[];
  servings: string;
  time: string;
  image?: {
    path: string;
    file_name: string;
    source_url: string;
    author: string;
    license: string;
  } | null;
  ingredient_count: number;
  matched_ingredient_count: number;
  reviewed_ingredient_count: number;
  suggested_ingredient_count: number;
  candidate_product_count: number;
  usda_ingredient_count: number;
  unresolved_ingredients: string[];
  usda_ingredients: Array<{
    id: string;
    ingredient: string;
    name: string;
    source_url: string;
    nutriments: {
      energy_kcal_100g?: number | null;
      proteins_g?: number | null;
      carbohydrates_g?: number | null;
      fat_g?: number | null;
    };
  }>;
  matched_concepts: Array<{
    ingredient: string;
    ingredient_tag: string;
    method: string;
    channel: "lexical" | "semantic";
    score: number;
    reviewed: boolean;
  }>;
  candidate_products: Array<{
    code: string;
    name: string;
    matched_ingredient_tags: string[];
  }>;
  lexical_score: number;
  graph_score: number;
  semantic_bridge_score: number;
  hybrid_score: number;
  matched_terms: string[];
  retrieval_mode: string;
  diet_tags: string[];
  source: { name: string; license: string };
  composable: boolean;
}

export interface ExternalRecipeCatalogResponse {
  recipes: ExternalRecipeItem[];
  total: number;
  corpus_total: number;
  offset: number;
  limit: number;
  has_more: boolean;
  query: string;
  diet: string;
  snapshot_sha256: string;
  source: {
    name: string;
    url: string;
    license: string;
    retrieved_at: string;
  };
  coverage: {
    recipes: number;
    recipes_with_match: number;
    ingredient_occurrences: number;
    matched_ingredient_occurrences: number;
    matched_concepts: number;
  };
  retrieval: {
    mode: string;
    matcher_version: string;
  };
}

export interface LocalUser {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
  settings: Record<string, unknown>;
}

export interface UserRecipeVersion {
  id: string;
  number: number;
  status: "draft" | "published";
  title: string;
  summary: string;
  body: Record<string, unknown>;
  source: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface UserRecipe {
  id: string;
  created_at: string;
  updated_at: string;
  latest: UserRecipeVersion | null;
}

export interface ActivityItem {
  id: string;
  kind: "ground" | "explorer" | "query" | "audit" | "agent" | "recipe" | "voice";
  prompt: string;
  summary: string;
  context: Record<string, unknown>;
  created_at: string;
  has_snapshot?: boolean;
  snapshot_origin?: "captured" | "legacy_reconstruction" | "";
  snapshot?: {
    version: 1;
    kind: ActivityItem["kind"];
    status: "completed" | "failed";
    origin?: "legacy_reconstruction";
    reconstructed_at?: string;
    result: unknown;
  } | null;
}

export interface RecipeProduct {
  code: string;
  name: string;
  brand: string;
  image_url?: string | null;
  source_url: string;
  nutriscore?: string | null;
  declared_allergens: string[];
}

export interface RecipeProductOption extends RecipeProduct {
  matches_exclusions: boolean;
}

export interface RecipeNutritionValues {
  energy_kcal: number | null;
  fat_g: number | null;
  saturated_fat_g: number | null;
  carbohydrates_g: number | null;
  sugars_g: number | null;
  fiber_g: number | null;
  proteins_g: number | null;
  salt_g: number | null;
}

export interface RecipeIngredient {
  slot_id: string;
  name: string;
  grams: number;
  base_grams: number;
  automatically_substituted: boolean;
  product: RecipeProduct;
  candidates: RecipeProductOption[];
  nutrition_contribution: RecipeNutritionValues;
  declared_allergens: string[];
}

export interface RecipeStep {
  id: string;
  position: number;
  instruction: string;
  duration_minutes: number;
  ingredients: Array<{
    slot_id: string;
    name: string;
    grams: number;
    product_code: string;
  }>;
  tools: Array<{ id: string; name: string }>;
  next_step_id?: string | null;
}

export interface RecipeGraphNode {
  id: string;
  kind: "Recipe" | "RecipeStep" | "IngredientSlot" | "Product" | "Allergen";
  label: string;
  meta?: string;
  image_url?: string | null;
}

export interface RecipeGraphEdge {
  source: string;
  target: string;
  type: string;
}

export interface RecipeComposeResponse {
  recipe: {
    id: string;
    name: string;
    description: string;
    base_servings: number;
    requested_servings: number;
    total_time_minutes: number;
  };
  feasible: boolean;
  excluded_declared_allergens: string[];
  declared_allergens: string[];
  conflicts: Array<{
    slot_id: string;
    product_code: string;
    declared_allergens: string[];
    message: string;
  }>;
  ingredients: RecipeIngredient[];
  steps: RecipeStep[];
  nutrition: {
    total: RecipeNutritionValues;
    per_serving: RecipeNutritionValues;
    coverage: Record<
      keyof RecipeNutritionValues,
      { present: number; required: number; complete: boolean }
    >;
    complete_metrics: number;
    metric_count: number;
    method: string;
  };
  graph: {
    nodes: RecipeGraphNode[];
    edges: RecipeGraphEdge[];
  };
  evidence: Array<{
    kind: "recipe" | "product";
    id: string;
    label: string;
    source: string;
    captured_at: string;
    fixture_sha256?: string;
    product_code?: string;
  }>;
  gates: Array<{
    id: string;
    label: string;
    state: "passed" | "partial" | "rejected";
  }>;
  warnings: string[];
  snapshot_id: string;
  recipe_fixture_sha256: string;
  product_fixture_sha256: string;
  generation?: {
    mode: "local-model" | "reviewed-fallback";
    model?: string | null;
    diet: RecipeDiet;
    prompt: string;
  };
}

export type RecipeDiet =
  | "balanced"
  | "high-protein"
  | "high-fibre"
  | "low-sugar"
  | "plant-based"
  | "vegetarian"
  | "quick";

export interface UiError {
  title: string;
  message: string;
}
