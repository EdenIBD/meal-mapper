import {
  ArrowRight,
  Braces,
  Database,
  LoaderCircle,
  Menu,
  RotateCcw,
  Search,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { AppSidebar } from "./components/AppSidebar";
import { AuditGuide, AuditVerified, AuditWithheld } from "./components/AuditState";
import { BrandMark } from "./components/BrandMark";
import { CodeInspector } from "./components/CodeInspector";
import { EvidenceLedger } from "./components/EvidenceLedger";
import { GraphCanvas } from "./components/GraphCanvas";
import { GraphExplorerPage } from "./components/GraphExplorerPage";
import { ProofSpine } from "./components/ProofSpine";
import { QueryResults, QuerySafetyLedger } from "./components/QueryResults";
import { RecipeStudioPage } from "./components/RecipeStudio";
import type { RecipeSection } from "./components/RecipeStudio";
import { LocalWorkspace } from "./components/LocalWorkspace";
import { SafeMarkdown } from "./components/SafeMarkdown";
import {
  useVoiceSession,
  VoiceSessionBar,
} from "./components/VoiceConversation";
import type { VoiceChatMessage } from "./components/VoiceConversation";
import {
  ConversationWorkspace,
  DataSourcesPage,
  EvaluationPage,
  SystemPage,
  TrustStrip,
} from "./components/WorkspacePages";
import { WorkspaceHistory } from "./components/WorkspaceHistory";
import {
  auditMatchesCertifiedTarget,
  certifiedAuditTarget,
  hydrateRestoredConversation,
} from "./conversationEvidence";
import {
  compatibleConversationSession,
  effectiveAgentMode,
} from "./conversationMode";
import { queryGeneratorUnavailable } from "./queryState";
import { parseVoiceCommand } from "./voiceCommands";
import {
  isRecipeRequest,
  searchFoodGraphRecipes,
  toRecipeSuggestionResult,
} from "./recipeAssistant";
import type {
  RecipeSuggestion,
  RecipeSuggestionResult,
} from "./recipeAssistant";
import type {
  ActivityItem,
  AgentResponse,
  AuditResponse,
  Candidate,
  ConversationResponse,
  EvaluationResponse,
  EvidenceItem,
  ExplorerEntityType,
  ExplorerProductsResponse,
  MetaResponse,
  NeighborhoodResponse,
  PageId,
  QueryResponse,
  QuestionSet,
  Scene,
  SearchResponse,
  SavedConversation,
  UiError,
  LocalUser,
  ExternalRecipeItem,
} from "./types";

const fallbackQuestions: QuestionSet = {
  ground:
    "Find breakfast products similar to a chocolate-hazelnut spread with no declared palm-oil marker in this snapshot, then show allergens, brand, Nutri-Score, and evidence.",
  query:
    "Which brands have at least two products with Nutri-Score A or B and no declared palm-oil marker in this snapshot?",
  audit: "How do we know that product 16256163 declares en:milk in this snapshot?",
  agent: "Find a relevant chocolate spread and prove one declared-allergen claim.",
  audit_code: "16256163",
  audit_allergen: "en:milk",
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function isSearchSnapshot(value: unknown): value is SearchResponse {
  return isRecord(value) && typeof value.answer === "string" && Array.isArray(value.candidates);
}

function isExplorerSnapshot(value: unknown): value is ExplorerProductsResponse {
  return isRecord(value) && Array.isArray(value.results) &&
    typeof value.total === "number" &&
    ["product", "brand", "ingredient", "allergen"].includes(String(value.entity_type));
}

function isQuerySnapshot(value: unknown): value is QueryResponse {
  return isRecord(value) && isRecord(value.validation) && Array.isArray(value.rows);
}

function isAuditSnapshot(value: unknown): value is AuditResponse {
  return isRecord(value) && (value.status === "verified" || value.status === "withheld") &&
    isRecord(value.target);
}

function isAgentSnapshot(value: unknown): value is AgentResponse {
  return isRecord(value) && typeof value.content === "string";
}

const interactivePages: PageId[] = ["ask", "query", "audit"];

function pageFromLocation(): PageId {
  const value = window.location.hash.replace(/^#\/?/, "") as PageId;
  return [
    "ask",
    "recipes",
    "library",
    "conversations",
    "graph",
    "query",
    "audit",
    "evaluation",
    "data",
    "system",
  ].includes(value)
    ? value
    : "ask";
}

function sceneForPage(page: PageId): Scene | undefined {
  if (page === "ask" || page === "graph") return "ground";
  if (page === "conversations") return "agent";
  if (page === "query") return "query";
  if (page === "audit") return "audit";
  return undefined;
}

async function withStartupRetry<T>(work: () => Promise<T>, attempts = 8): Promise<T> {
  let lastError: unknown;
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    try {
      return await work();
    } catch (error) {
      lastError = error;
      if (attempt < attempts - 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 350 * (attempt + 1)));
      }
    }
  }
  throw lastError;
}

function primaryEvidence(candidate?: Candidate) {
  return (
    candidate?.evidence.find((item) => item.predicate === "declares_allergen") ||
    candidate?.evidence[0]
  );
}

function groundedSearchSummary(search?: SearchResponse, candidate?: Candidate) {
  if (!search || !candidate) return search?.answer;
  const filters = search.applied_filters || {};
  const caveat = "palm_oil_semantics" in filters
    ? "No palm-oil declaration was found; this does not prove physical absence."
    : Array.isArray(filters.exact_allergen_tags) && filters.exact_allergen_tags.length
      ? "Only reviewed declared-allergen facts were used."
      : Array.isArray(filters.excluded_allergen_tags) && filters.excluded_allergen_tags.length
        ? "Missing declarations do not prove physical absence."
        : search.retrieval_mode?.includes("offline")
          ? "Results are ranked by the local lexical index with graph-backed evidence."
          : "Results combine lexical and semantic similarity with graph-backed evidence.";
  const brands = candidate.brands.join(", ") || "brand not returned";
  const allergens = candidate.declared_allergens.length
    ? candidate.declared_allergens.map((value) => value.replace(/^en:/, "")).join(", ")
    : "no declared-allergen fact returned";
  const count = search.candidates.length;
  return `${count} grounded match${count === 1 ? "" : "es"}. Selected: ${candidate.product} (${candidate.code}) · ${brands} · Nutri-Score ${candidate.nutriscore?.toUpperCase() || "not returned"} · allergens: ${allergens}. ${caveat}`;
}

function sceneVerb(scene: Scene) {
  if (scene === "ground") return "Search graph";
  if (scene === "query") return "Run query";
  if (scene === "audit") return "Trace evidence";
  if (scene === "agent") return "Run evidence agent";
  return "Generate safely";
}

function sceneContract(
  scene: Scene,
  agentMode: "live" | "replay",
) {
  if (scene === "audit") return "Explicit target · product code + declared-allergen tag";
  if (scene === "agent") {
    return agentMode === "live"
      ? "Live model · ephemeral 8-turn session · each run bounded to 6 model/tool steps"
      : "Deterministic replay · certified contextual follow-ups · 8-turn session";
  }
  if (scene === "query") return "Natural language → validated Cypher → Neo4j results";
  return "Natural language → Safe Cypher → Grounded answers";
}

function ResultRail({
  candidates,
  selectedCode,
  onSelect,
  retrievalMode,
  appliedFilters,
}: {
  candidates: Candidate[];
  selectedCode?: string;
  onSelect: (candidate: Candidate) => void;
  retrievalMode?: SearchResponse["retrieval_mode"];
  appliedFilters?: SearchResponse["applied_filters"];
}) {
  if (!candidates.length) return null;
  const exactAllergenTags = appliedFilters?.exact_allergen_tags;
  const excludedAllergenTags = appliedFilters?.excluded_allergen_tags;
  const rankingLabel = Array.isArray(exactAllergenTags) && exactAllergenTags.length
    ? "required declared-allergen filter + hybrid order"
    : Array.isArray(excludedAllergenTags) && excludedAllergenTags.length
      ? "excluded declared-allergen filter + hybrid order"
    : retrievalMode?.includes("offline")
      ? "local lexical index + graph evidence"
      : "lexical + vector similarity + graph evidence";
  return (
    <section className="result-rail" aria-labelledby="results-title">
      <div className="result-rail-heading">
        <p id="results-title">Grounded results</p>
        <span>{candidates.length} products · {rankingLabel}</span>
      </div>
      <div className="result-list">
        {candidates.map((candidate, index) => (
          <button
            type="button"
            className="result-row"
            data-selected={candidate.code === selectedCode || undefined}
            onClick={() => onSelect(candidate)}
            key={candidate.code}
          >
            <span className="result-rank">{String(index + 1).padStart(2, "0")}</span>
            <span className="result-name">
              <strong>{candidate.product}</strong>
              <small>{candidate.brands.join(", ") || "Brand not returned"}</small>
            </span>
            <code>{candidate.code}</code>
            <span className="result-allergens">
              {candidate.declared_allergens.length
                ? candidate.declared_allergens.join(", ")
                : "No declared-allergen fact returned"}
            </span>
            <span className="nutriscore">{candidate.nutriscore?.toUpperCase() || "—"}</span>
            <ArrowRight aria-hidden />
          </button>
        ))}
      </div>
    </section>
  );
}

function AnswerPanel({
  scene,
  search,
  selectedCandidate,
  query,
  audit,
  agent,
}: {
  scene: Scene;
  search?: SearchResponse;
  selectedCandidate?: Candidate;
  query?: QueryResponse;
  audit?: AuditResponse;
  agent?: AgentResponse;
}) {
  const generatorUnavailable = queryGeneratorUnavailable(query);
  const content =
    scene === "ground"
      ? groundedSearchSummary(search, selectedCandidate)
      : scene === "audit"
        ? audit?.status === "verified"
          ? audit.answer
          : audit?.reason.message
        : scene === "agent"
          ? agent?.content
          : query
            ? query.error
              ? generatorUnavailable
                ? `No query was executed because the model generator was unavailable. ${query.rejection_reason || query.error}`
                : `No query was executed. ${query.rejection_reason || query.error}`
              : query.fallback_used
              ? generatorUnavailable
                ? "The model generator was unavailable. Meal Mapper executed the fixture-bound reviewed query after validation and EXPLAIN."
                : "The model candidate was rejected. Meal Mapper executed the fixture-bound reviewed query after validation and EXPLAIN."
              : "The generated query passed the read-only guard and Neo4j EXPLAIN."
            : undefined;
  if (!content) return null;
  const answerRejected = scene === "query" && Boolean(query?.error);
  const label = scene === "query"
    ? answerRejected ? "Answer withheld" : query?.fallback_used ? "Reviewed fallback result" : "Validated result"
    : scene === "agent" ? "Certified answer" : "Grounded answer";
  return (
    <section className="answer-panel" data-kind={answerRejected ? "rejected" : undefined} aria-live="polite">
      <div>
        {answerRejected ? <TriangleAlert aria-hidden /> : <ShieldCheck aria-hidden />}
        <p>{label}</p>
      </div>
      {scene === "agent" ? <SafeMarkdown value={content} /> : <p>{content}</p>}
    </section>
  );
}

export function App() {
  const initialPage = useRef(pageFromLocation()).current;
  const initialScene = useRef(sceneForPage(initialPage) || "ground").current;
  const booted = useRef(false);
  const activeRequest = useRef(0);
  const pendingRef = useRef(false);
  const pendingKind = useRef<"bootstrap" | "scene" | null>(null);
  const questionRevision = useRef(0);
  const sceneRef = useRef<Scene>(initialScene);
  const conversationEvidenceTriggerRef = useRef<HTMLElement | null>(null);
  const [meta, setMeta] = useState<MetaResponse>();
  const [localUser, setLocalUser] = useState<LocalUser | null>();
  const [questions, setQuestions] = useState<QuestionSet>(fallbackQuestions);
  const [page, setPage] = useState<PageId>(initialPage);
  const [scene, setScene] = useState<Scene>(initialScene);
  const [question, setQuestion] = useState("");
  const [sidebarCompact, setSidebarCompact] = useState(false);
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false);
  const [conversationEvidenceOpen, setConversationEvidenceOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyRevision, setHistoryRevision] = useState(0);
  const [explorerHistoryRequest, setExplorerHistoryRequest] = useState<{
    id: string;
    query: string;
    entityType: ExplorerEntityType;
    snapshot?: ExplorerProductsResponse;
    failure?: string;
  }>();
  const [recipeHistoryItem, setRecipeHistoryItem] = useState<ActivityItem>();
  const [recipeSection, setRecipeSection] = useState<RecipeSection>("create");
  const [search, setSearch] = useState<SearchResponse>();
  const [query, setQuery] = useState<QueryResponse>();
  const [audit, setAudit] = useState<AuditResponse>();
  const [agent, setAgent] = useState<AgentResponse>();
  const [conversation, setConversation] = useState<ConversationResponse>();
  const [savedConversations, setSavedConversations] = useState<SavedConversation[]>([]);
  const [conversationHistoryFocus, setConversationHistoryFocus] = useState<number>();
  const [voiceMessages, setVoiceMessages] = useState<VoiceChatMessage[]>([]);
  const [voiceRecipeIntent, setVoiceRecipeIntent] = useState("");
  const [recipeSuggestions, setRecipeSuggestions] =
    useState<RecipeSuggestionResult>();
  const [recipeStudioSelection, setRecipeStudioSelection] =
    useState<ExternalRecipeItem>();
  const [evaluation, setEvaluation] = useState<EvaluationResponse>();
  const [evaluationState, setEvaluationState] = useState<"loading" | "ready" | "unavailable">("loading");
  const [neighborhood, setNeighborhood] = useState<NeighborhoodResponse>();
  const [selectedCode, setSelectedCode] = useState<string>();
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceItem>();
  const [auditCode, setAuditCode] = useState("");
  const [auditAllergen, setAuditAllergen] = useState("");
  const [agentMode, setAgentMode] = useState<"live" | "replay">("live");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError>();
  const verifiedAudit = audit?.status === "verified" ? audit : undefined;

  const selectedCandidate = useMemo(
    () => search?.candidates.find((candidate) => candidate.code === selectedCode) || search?.candidates[0],
    [search, selectedCode],
  );
  const certifiedTarget = certifiedAuditTarget(agent);
  const visibleCandidate =
    scene === "audit"
      ? verifiedAudit?.candidate
      : scene === "agent"
        ? verifiedAudit?.candidate
        : selectedCandidate;
  const conversationEvidenceReady = Boolean(
    scene === "agent" &&
    certifiedTarget &&
    audit &&
    auditMatchesCertifiedTarget(audit, certifiedTarget),
  );
  const visibleEvidence =
    verifiedAudit?.candidate &&
    (scene === "audit" || (scene === "agent" && Boolean(agent)))
      ? verifiedAudit.candidate.evidence.find(
          (item) => item.fact_id === verifiedAudit.evidence.fact_id,
        ) || verifiedAudit.candidate.evidence[0]
      : visibleCandidate ? selectedEvidence : undefined;
  const hasResult = Boolean(
    scene === "ground" ? search : scene === "query" ? query : scene === "audit" ? audit : agent,
  );
  const fallback = Boolean(
    scene === "ground" ? search?.fallback_used : scene === "query" ? query?.fallback_used : false,
  );
  const auditCodeInvalid = auditCode.trim().length > 0 && !/^[0-9]{8,14}$/.test(auditCode.trim());
  const auditAllergenInvalid = auditAllergen.trim().length > 0 && !/^en:.{1,97}$/.test(auditAllergen.trim());
  const canRun =
    (scene === "audit"
      ? Boolean(auditCode.trim() && auditAllergen.trim() && !auditCodeInvalid && !auditAllergenInvalid)
      : Boolean(question.trim())) &&
    (scene !== "agent" || conversation?.can_continue !== false);
  const showComposer = interactivePages.includes(page);
  const voice = useVoiceSession({
    configured: Boolean(meta?.voice?.realtime_stt_configured),
    ttsConfigured: Boolean(meta?.voice?.tts_configured),
    disabled: !localUser,
    onSubmit: runPrivateVoiceTurn,
    onCommand: handleVoiceCommand,
    onMessage: (message) => {
      if (message.role === "user") setRecipeSuggestions(undefined);
      setVoiceMessages((current) => {
        if (current.some((item) => item.id === message.id)) return current;
        return [...current, message];
      });
    },
  });

  useEffect(() => {
    const code = visibleCandidate?.code;
    if (!code) {
      setNeighborhood(undefined);
      return;
    }
    let current = true;
    void api.neighborhood(code)
      .then((value) => {
        if (current) setNeighborhood(value);
      })
      .catch(() => {
        if (current) setNeighborhood(undefined);
      });
    return () => {
      current = false;
    };
  }, [visibleCandidate?.code]);

  useEffect(() => {
    if (!conversationEvidenceOpen) return;
    const frame = window.requestAnimationFrame(() => {
      document.querySelector<HTMLButtonElement>(".ledger-close")?.focus();
    });
    return () => window.cancelAnimationFrame(frame);
  }, [conversationEvidenceOpen]);

  useEffect(() => {
    if (booted.current) return;
    booted.current = true;
    const bootstrap = async () => {
      const requestId = ++activeRequest.current;
      const initialQuestionRevision = questionRevision.current;
      pendingRef.current = true;
      pendingKind.current = "bootstrap";
      setPending(true);
      try {
        const [nextMeta, nextQuestions, session] = await withStartupRetry(
          () => Promise.all([api.meta(), api.questions(), api.me()]),
        );
        if (requestId !== activeRequest.current) return;
        setMeta(nextMeta);
        setLocalUser(session.user);
        setQuestions(nextQuestions);
        void api.evaluation()
          .then((report) => {
            if (requestId === activeRequest.current) {
              setEvaluation(report);
              setEvaluationState("ready");
            }
          })
          .catch(() => {
            if (requestId === activeRequest.current) {
              setEvaluation(undefined);
              setEvaluationState("unavailable");
            }
          });
        setAgentMode(nextMeta.live_model_configured ? "live" : "replay");
        if (questionRevision.current !== initialQuestionRevision) return;
      } catch (cause) {
        if (requestId !== activeRequest.current) return;
        setError({
          title: "Evidence workbench unavailable",
          message: cause instanceof Error ? cause.message : "Check the local API and Neo4j runtime.",
        });
      } finally {
        if (requestId === activeRequest.current) {
          pendingRef.current = false;
          pendingKind.current = null;
          setPending(false);
        }
      }
    };
    void bootstrap();
  }, []);

  useEffect(() => {
    if (!localUser) {
      setSavedConversations([]);
      return;
    }
    let current = true;
    void api.conversations()
      .then((value) => {
        if (current) setSavedConversations(value.conversations);
      })
      .catch(() => {
        if (current) setSavedConversations([]);
      });
    return () => {
      current = false;
    };
  }, [localUser, historyRevision]);

  useEffect(() => {
    const handlePopState = () => {
      if (pendingRef.current) return;
      navigateToPage(pageFromLocation(), false);
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileNavigationOpen(false);
        closeConversationEvidence();
      }
    };
    window.addEventListener("popstate", handlePopState);
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("popstate", handlePopState);
      window.removeEventListener("keydown", handleKeyDown);
    };
  });

  function chooseScene(nextScene: Scene) {
    if (pendingRef.current) return;
    sceneRef.current = nextScene;
    setScene(nextScene);
    const retainedQuestion =
      nextScene === "ground"
        ? search?.question
        : nextScene === "query"
          ? query?.question
          : nextScene === "agent"
            ? conversation?.turns.length
              ? ""
              : agentMode === "replay"
                ? agent?.question || questions.agent
                : ""
            : undefined;
    setQuestion(
      nextScene === "agent"
        ? retainedQuestion || ""
        : retainedQuestion || questions[nextScene],
    );
    if (nextScene === "audit") {
      setAudit(undefined);
      if (selectedCandidate) {
        setAuditCode(selectedCandidate.code);
        setAuditAllergen(selectedCandidate.declared_allergens[0] || questions.audit_allergen);
      }
    }
    setError(undefined);
  }

  function navigateToPage(nextPage: PageId, writeHistory = true) {
    if (pendingRef.current) return;
    const nextScene = sceneForPage(nextPage);
    if (nextScene && nextScene !== sceneRef.current) chooseScene(nextScene);
    setPage(nextPage);
    setMobileNavigationOpen(false);
    if (writeHistory && page !== nextPage) {
      window.history.pushState(null, "", `#/${nextPage}`);
    }
  }

  function openHistory() {
    setMobileNavigationOpen(false);
    setHistoryOpen(true);
  }

  function closeHistory() {
    setHistoryOpen(false);
    window.requestAnimationFrame(() => {
      document.getElementById("workspace-history-trigger")?.focus();
    });
  }

  async function useHistoryItem(item: ActivityItem) {
    if (pendingRef.current) return;
    closeHistory();
    let restoredItem = item;
    if (item.has_snapshot) {
      const requestId = ++activeRequest.current;
      pendingRef.current = true;
      setPending(true);
      try {
        restoredItem = await api.activityItem(item.id);
        if (requestId !== activeRequest.current) return;
      } catch (cause) {
        if (requestId !== activeRequest.current) return;
        setError({
          title: "History item unavailable",
          message: cause instanceof Error
            ? cause.message
            : "Meal Mapper could not load this saved result.",
        });
        return;
      } finally {
        if (requestId === activeRequest.current) {
          pendingRef.current = false;
          setPending(false);
        }
      }
    }
    const snapshot = restoredItem.snapshot?.version === 1 &&
      restoredItem.snapshot.kind === restoredItem.kind
      ? restoredItem.snapshot
      : undefined;
    const invalidSnapshot = Boolean(restoredItem.has_snapshot && !snapshot);
    const snapshotResult = snapshot?.status === "completed" &&
      snapshot.result &&
      typeof snapshot.result === "object"
      ? snapshot.result
      : undefined;
    const legacyFailure = !restoredItem.has_snapshot &&
      restoredItem.context.status === "failed"
      ? restoredItem.summary
      : undefined;
    const snapshotError = snapshot?.status === "failed"
      ? String(
          isRecord(snapshot.result) && snapshot.result.error
            ? snapshot.result.error
            : restoredItem.summary,
        )
      : invalidSnapshot
        ? "This saved result has an unsupported or invalid format."
        : legacyFailure;
    if (restoredItem.kind === "explorer") {
      const entityType = restoredItem.context.entity_type;
      const explorerSnapshot = isExplorerSnapshot(snapshotResult)
        ? snapshotResult
        : undefined;
      setExplorerHistoryRequest({
        id: restoredItem.id,
        query: restoredItem.prompt.startsWith("Browse ") ? "" : restoredItem.prompt,
        entityType:
          entityType === "brand" ||
          entityType === "ingredient" ||
          entityType === "allergen"
            ? entityType
            : "product",
        snapshot: explorerSnapshot,
        failure:
          snapshotError ||
          (!restoredItem.has_snapshot
            ? `Exact result unavailable for this legacy item. ${restoredItem.summary}`
            : undefined) ||
          (restoredItem.has_snapshot && !explorerSnapshot
            ? "This saved Explorer result could not be read."
            : undefined),
      });
      navigateToPage("graph");
      return;
    }
    if (restoredItem.kind === "agent" || restoredItem.kind === "voice") {
      navigateToPage("conversations");
      const sessionId = restoredItem.context.session_id;
      const turnIndex = Number(restoredItem.context.turn_index);
      setConversationHistoryFocus(
        Number.isInteger(turnIndex) && turnIndex > 0 ? turnIndex : undefined,
      );
      if (!snapshotError && typeof sessionId === "string" && sessionId) {
        const opened = await loadConversation(sessionId, {
          question: restoredItem.prompt,
          turnIndex:
            Number.isInteger(turnIndex) && turnIndex > 0 ? turnIndex : undefined,
        });
        if (opened) return;
      }
      const savedContent = restoredItem.kind === "agent" && isAgentSnapshot(snapshotResult)
        ? snapshotResult.content
        : isRecord(snapshotResult) && typeof snapshotResult.content === "string"
          ? snapshotResult.content
          : "";
      if (restoredItem.kind === "voice") {
        setConversation(undefined);
        setAgent(undefined);
        setAudit(undefined);
        setSelectedEvidence(undefined);
        setQuestion("");
        setError(undefined);
        setVoiceMessages([{
          id: `history-${restoredItem.id}`,
          role: "agent",
          message: snapshotError || savedContent || restoredItem.summary,
          channel: "voice",
        }]);
      } else {
        setConversation(undefined);
        setAgent(undefined);
        setAudit(undefined);
        setQuestion("");
        setError(undefined);
        setVoiceMessages([
          {
            id: `history-user-${restoredItem.id}`,
            role: "user",
            message: restoredItem.prompt,
            channel: "text",
          },
          {
            id: `history-agent-${restoredItem.id}`,
            role: "agent",
            message: snapshotError || savedContent || restoredItem.summary,
            channel: "text",
          },
        ]);
      }
      return;
    }
    if (restoredItem.kind === "recipe") {
      setRecipeHistoryItem(restoredItem);
      navigateToPage("recipes");
      return;
    }
    const auditCode = String(restoredItem.context.code || restoredItem.prompt.split(" · ")[0] || "");
    const auditAllergen = String(restoredItem.context.allergen || restoredItem.prompt.split(" · ")[1] || "");
    navigateToPage(restoredItem.kind === "query" ? "query" : restoredItem.kind === "audit" ? "audit" : "ask");
    setQuestion(restoredItem.prompt);
    setError(undefined);
    if (snapshotError) {
      setError({
        title: "Saved request failed",
        message: snapshotError,
      });
      return;
    }
    if (!restoredItem.has_snapshot) {
      setError({
        title: "Legacy history item",
        message: `Its exact result predates immutable snapshots and cannot be reconstructed safely. ${restoredItem.summary}`,
      });
      return;
    }
    if (snapshotResult) {
      if (restoredItem.kind === "query" && isQuerySnapshot(snapshotResult)) {
        setQuery(snapshotResult);
      } else if (restoredItem.kind === "audit" && isAuditSnapshot(snapshotResult)) {
        const restored = snapshotResult;
        setAuditCode(auditCode);
        setAuditAllergen(auditAllergen);
        setAudit(restored);
        if (restored.status === "verified") {
          setSelectedCode(restored.target.code);
          setSelectedEvidence(primaryEvidence(restored.candidate));
        }
      } else if (restoredItem.kind === "ground" && isSearchSnapshot(snapshotResult)) {
        const restored = snapshotResult;
        setSearch(restored);
        setSelectedCode(restored.candidates[0]?.code);
        setSelectedEvidence(primaryEvidence(restored.candidates[0]));
      } else {
        setError({
          title: "History item unavailable",
          message: "This saved result could not be read safely.",
        });
      }
      return;
    }
  }

  function resetScene() {
    if (pendingRef.current) return;
    setQuestion(questions[scene]);
    if (scene === "ground") {
      setSearch(undefined);
      setAudit(undefined);
      setSelectedCode(undefined);
      setSelectedEvidence(undefined);
    } else if (scene === "query") {
      setQuery(undefined);
    } else if (scene === "agent") {
      clearConversation();
      return;
    }
    if (scene === "audit") {
      setAudit(undefined);
      setAuditCode(selectedCandidate?.code || questions.audit_code);
      setAuditAllergen(selectedCandidate?.declared_allergens[0] || questions.audit_allergen);
    }
    setError(undefined);
  }

  function updateQuestion(value: string) {
    questionRevision.current += 1;
    if (pendingKind.current === "scene") {
      activeRequest.current += 1;
      pendingRef.current = false;
      pendingKind.current = null;
      setPending(false);
    }
    setQuestion(value);
    if (scene === "ground") {
      setSearch(undefined);
      setAudit(undefined);
      setSelectedCode(undefined);
      setSelectedEvidence(undefined);
    } else if (scene === "query") {
      setQuery(undefined);
    } else if (scene === "agent") {
      // Preserve the thread and its latest certificate while a follow-up is
      // composed. It is replaced only after the next evidence gate passes.
    }
    setError(undefined);
  }

  function updateAgentMode(mode: "live" | "replay") {
    if (pendingRef.current) return;
    setAgentMode(mode);
    if (mode === "replay") setQuestion(questions.agent);
    else setQuestion("");
    setAgent(undefined);
    setConversation(undefined);
    setAudit(undefined);
    setConversationEvidenceOpen(false);
    setError(undefined);
  }

  function openConversationEvidence() {
    if (!conversationEvidenceReady) return;
    conversationEvidenceTriggerRef.current =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    setConversationEvidenceOpen(true);
  }

  function closeConversationEvidence() {
    setConversationEvidenceOpen(false);
    const trigger = conversationEvidenceTriggerRef.current;
    conversationEvidenceTriggerRef.current = null;
    window.requestAnimationFrame(() => trigger?.focus());
  }

  function clearConversation() {
    if (pendingRef.current) return;
    setConversation(undefined);
    setConversationHistoryFocus(undefined);
    setVoiceMessages([]);
    setRecipeSuggestions(undefined);
    setAgent(undefined);
    setAudit(undefined);
    setSelectedEvidence(undefined);
    setConversationEvidenceOpen(false);
    setQuestion(agentMode === "replay" ? questions.agent : "");
    setError(undefined);
  }

  async function loadConversation(
    sessionId: string,
    historyTarget?: { question: string; turnIndex?: number },
  ): Promise<boolean> {
    if (pendingRef.current) return false;
    if (!historyTarget) setConversationHistoryFocus(undefined);
    pendingRef.current = true;
    setPending(true);
    setError(undefined);
    let conversationOpened = false;
    try {
      const restored = await api.conversation(sessionId);
      if (historyTarget) {
        const matchedTurn = [...restored.turns]
          .reverse()
          .find((turn) => turn.question === historyTarget.question);
        setConversationHistoryFocus(
          historyTarget.turnIndex || matchedTurn?.index,
        );
      }
      setVoiceMessages([]);
      setConversation(restored);
      setAgent(restored.latest);
      const restoredMode = effectiveAgentMode(
        restored.mode,
        Boolean(meta?.live_model_configured),
      );
      setAgentMode(restoredMode);
      setAudit(undefined);
      setSelectedEvidence(undefined);
      setConversationEvidenceOpen(false);
      setQuestion("");
      conversationOpened = true;
      if (restoredMode !== restored.mode) {
        setError({
          title: "Saved live chat is read-only",
          message:
            "No live model is configured. The saved answers remain visible; your next message starts a new reviewed replay.",
        });
      }

      const target = certifiedAuditTarget(restored.latest);
      if (!target) {
        if (restored.latest.certificate.answer_mode === "clarification") {
          return conversationOpened;
        }
        throw new Error(
          "This older conversation could not be matched to the reviewed snapshot. Ask the question again to verify the product.",
        );
      }
      const nextAudit = await api.audit(target.code, target.allergenTag, false);
      if (!auditMatchesCertifiedTarget(nextAudit, target)) {
        throw new Error(
          nextAudit.status === "withheld"
            ? nextAudit.reason.message
            : "This saved product no longer matches its reviewed evidence. Ask the question again to verify it.",
        );
      }
      const hydrated = hydrateRestoredConversation(restored, nextAudit);
      setConversation(hydrated);
      setAgent(hydrated.latest);
      setAudit(nextAudit);
      setSelectedCode(target.code);
      setSelectedEvidence(primaryEvidence(nextAudit.candidate));
    } catch (cause) {
      setError({
        title: conversationOpened ? "Conversation evidence unavailable" : "Conversation unavailable",
        message: cause instanceof Error
          ? cause.message
          : conversationOpened
            ? "The saved answer is visible, but its matching evidence could not be restored."
            : "The saved conversation could not be opened.",
      });
    } finally {
      pendingRef.current = false;
      setPending(false);
    }
    return conversationOpened;
  }

  async function deleteConversation(sessionId: string) {
    await api.clearConversation(sessionId);
    setSavedConversations((current) => current.filter((item) => item.id !== sessionId));
    if (conversation?.session_id === sessionId) clearConversation();
  }

  async function runConversationText(value: string) {
    setRecipeSuggestions(undefined);
    if (!isRecipeRequest(value)) return runCurrentScene(value, "text");
    const requestId = Date.now();
    setPending(true);
    setError(undefined);
    try {
      const result = await searchFoodGraphRecipes({ query: value });
      const suggestions = toRecipeSuggestionResult(result, value);
      setVoiceMessages((current) => [
        ...current,
        {
          id: `typed-recipe-user-${requestId}`,
          role: "user",
          message: value,
          channel: "text",
        },
        {
          id: `typed-recipe-agent-${requestId}`,
          role: "agent",
          message: suggestions.suggestions.length
            ? `Am găsit ${suggestions.suggestions.length} opțiuni. Alege rețeta care îți place și o deschid complet în Recipe Studio.`
            : "Nu am găsit încă o rețetă potrivită. Încearcă un ingredient mai scurt sau un alt stil.",
          channel: "text",
        },
      ]);
      setRecipeSuggestions(suggestions);
      setQuestion("");
    } catch (cause) {
      setError({
        title: "Recipe search unavailable",
        message:
          cause instanceof Error
            ? cause.message
            : "Meal Mapper could not search the reviewed recipe catalog.",
      });
    } finally {
      setPending(false);
    }
    return undefined;
  }

  function openRecipeSuggestion(suggestion: RecipeSuggestion) {
    setVoiceRecipeIntent(suggestion.studioIntent || suggestion.title);
    setRecipeStudioSelection(suggestion.externalRecipe);
    navigateToPage("recipes");
  }

  async function runCurrentScene(
    questionOverride?: string,
    channel: "text" | "voice" = "text",
  ): Promise<ConversationResponse | undefined> {
    const activeQuestion = questionOverride ?? question;
    if (pendingRef.current || !activeQuestion.trim() || (scene === "agent" && conversation?.can_continue === false)) return undefined;
    if (scene === "audit" && (auditCodeInvalid || auditAllergenInvalid)) {
      setAudit(undefined);
      setError({
        title: "Check the target",
        message: "Use an 8–14 digit product code and an allergen tag beginning with en:.",
      });
      return undefined;
    }
    const runningScene = sceneRef.current;
    const runningQuestionRevision = questionRevision.current;
    const requestId = ++activeRequest.current;
    const isCurrent = () =>
      requestId === activeRequest.current &&
      sceneRef.current === runningScene &&
      questionRevision.current === runningQuestionRevision;
    pendingRef.current = true;
    pendingKind.current = "scene";
    setPending(true);
    setError(undefined);
    if (runningScene === "ground") {
      setSearch(undefined);
      setSelectedCode(undefined);
      setSelectedEvidence(undefined);
      setAudit(undefined);
    } else if (runningScene === "query") {
      setQuery(undefined);
    } else if (runningScene === "audit") {
      setAudit(undefined);
    } else {
      // Keep the existing thread visible while the next bounded turn runs.
    }
    try {
      if (runningScene === "ground") {
        const result = await api.search(activeQuestion);
        if (!isCurrent()) return undefined;
        setSearch(result);
        setSelectedCode(result.candidates[0]?.code);
        setSelectedEvidence(primaryEvidence(result.candidates[0]));
        setHistoryRevision((value) => value + 1);
      } else if (runningScene === "query") {
        const result = await api.query(activeQuestion);
        if (!isCurrent()) return undefined;
        setQuery(result);
        setHistoryRevision((value) => value + 1);
      } else if (runningScene === "audit") {
        const result = await api.audit(auditCode.trim(), auditAllergen.trim());
        if (!isCurrent()) return undefined;
        setAudit(result);
        setHistoryRevision((value) => value + 1);
      } else {
        const effectiveMode = effectiveAgentMode(
          agentMode,
          Boolean(meta?.live_model_configured),
        );
        const compatibleSessionId = compatibleConversationSession(
          conversation,
          effectiveMode,
        );
        const thread = await api.conversationTurn(
          activeQuestion,
          effectiveMode,
          compatibleSessionId,
          channel,
        );
        if (!isCurrent()) return undefined;
        const result = thread.latest;
        const target = certifiedAuditTarget(result);
        if (!target) {
          if (result.certificate.answer_mode === "clarification") {
            setAudit(undefined);
            setSelectedCode(undefined);
            setSelectedEvidence(undefined);
            setAgent(result);
            setAgentMode(effectiveMode);
            setConversation(thread);
            setQuestion("");
            setHistoryRevision((value) => value + 1);
            return thread;
          }
          throw new Error("The answer certificate did not include a complete audited product claim.");
        }
        const nextAudit = await api.audit(target.code, target.allergenTag);
        if (!isCurrent()) return undefined;
        if (!auditMatchesCertifiedTarget(nextAudit, target)) {
          throw new Error(
            nextAudit.status === "withheld"
              ? nextAudit.reason.message
              : "The evidence provenance did not match the answer certificate.",
          );
        }
        setAudit(nextAudit);
        setSelectedCode(target.code);
        setSelectedEvidence(primaryEvidence(nextAudit.candidate));
        setAgent(result);
        setAgentMode(effectiveMode);
        setConversation(thread);
        setQuestion("");
        setHistoryRevision((value) => value + 1);
        return thread;
      }
    } catch (cause) {
      if (!isCurrent()) return undefined;
      setError({
        title: "Answer withheld",
        message: cause instanceof Error ? cause.message : "The evidence contract did not pass.",
      });
    } finally {
      if (isCurrent()) {
        pendingRef.current = false;
        pendingKind.current = null;
        setPending(false);
      }
    }
    return undefined;
  }

  function handleVoiceCommand(transcript: string): {
    handled: boolean;
    message?: string;
    action?: "end" | "mute" | "unmute" | "interrupt";
  } {
    const command = parseVoiceCommand(transcript);
    if (!command) return { handled: false };
    if (command.kind === "end" || command.kind === "mute" || command.kind === "unmute" || command.kind === "interrupt") {
      return {
        handled: true,
        action: command.kind,
        message:
          command.kind === "end"
            ? "Call ended."
            : command.kind === "mute"
              ? "Microphone muted."
              : command.kind === "unmute"
                ? "Listening again."
                : "Speaking interrupted.",
      };
    }
    if (command.kind === "navigate") {
      navigateToPage(command.page);
      return { handled: true, message: `Opened ${command.label}.` };
    }
    if (command.kind === "recipe") {
      setVoiceRecipeIntent(command.intent);
      navigateToPage("recipes");
      return { handled: true, message: "Opened Recipe Studio with your request." };
    }
    if (command.kind === "new-conversation") {
      clearConversation();
      navigateToPage("conversations");
      return { handled: true, message: "Started a new text conversation." };
    }
    if (command.kind === "show-evidence") {
      if (!conversationEvidenceReady) {
        return { handled: true, message: "There is no certified product evidence to show yet." };
      }
      navigateToPage("conversations");
      openConversationEvidence();
      return { handled: true, message: "Opened the certified evidence." };
    }
    closeConversationEvidence();
    return { handled: true, message: "Closed the evidence panel." };
  }

  async function runPrivateVoiceTurn(
    transcript: string,
    sessionId?: string,
  ): Promise<ConversationResponse | undefined> {
    if (isRecipeRequest(transcript)) {
      const recipes = await searchFoodGraphRecipes({ query: transcript });
      setRecipeSuggestions(toRecipeSuggestionResult(recipes, transcript));
    }
    const effectiveMode = meta?.live_model_configured ? "live" : "replay";
    const thread = await api.conversationTurn(
      transcript,
      effectiveMode,
      sessionId,
      "voice",
      true,
    );
    const target = certifiedAuditTarget(thread.latest);
    setAgent(thread.latest);
    if (!target) return thread;
    const nextAudit = await api.audit(target.code, target.allergenTag);
    if (!auditMatchesCertifiedTarget(nextAudit, target)) {
      throw new Error(
        nextAudit.status === "withheld"
          ? nextAudit.reason.message
          : "I withheld that answer because its source trail no longer matched.",
      );
    }
    setAudit(nextAudit);
    setSelectedCode(target.code);
    setSelectedEvidence(primaryEvidence(nextAudit.candidate));
    return thread;
  }

  function selectCandidate(candidate: Candidate) {
    setAudit(undefined);
    setSelectedCode(candidate.code);
    setSelectedEvidence(primaryEvidence(candidate));
    setAuditCode(candidate.code);
    setAuditAllergen(candidate.declared_allergens[0] || questions.audit_allergen);
  }

  if (localUser === undefined) {
    return (
      <main className="auth-gate-loading" aria-live="polite">
        <BrandMark />
        <p>Opening your local workspace…</p>
      </main>
    );
  }

  if (localUser === null) {
    return (
      <main className="auth-gate" aria-label="Meal Mapper local account access">
        <div className="auth-gate-brand"><BrandMark /></div>
        <LocalWorkspace
          user={null}
          authOnly
          onAuthenticated={(user) => {
            setLocalUser(user);
            setPage("ask");
            window.history.replaceState(null, "", "#/ask");
          }}
          onSignOut={async () => undefined}
        />
      </main>
    );
  }

  return (
    <div className="app-shell" data-sidebar-compact={sidebarCompact || undefined}>
      <button
        type="button"
        className="skip-link"
        onClick={() => {
          document.getElementById("main-content")?.focus();
        }}
      >
        Skip to main content
      </button>
      <header className="topbar">
        <h1 className="sr-only">Meal Mapper</h1>
        <div className="topbar-brand">
          <button
            className="mobile-nav-trigger"
            type="button"
            aria-label="Open navigation"
            aria-expanded={mobileNavigationOpen}
            onClick={() => setMobileNavigationOpen(true)}
          >
            <Menu aria-hidden />
          </button>
          <BrandMark />
        </div>
      </header>

      <div className="product-layout">
        <AppSidebar
          page={page}
          compact={sidebarCompact}
          mobileOpen={mobileNavigationOpen}
          disabled={pending}
          onNavigate={navigateToPage}
          onToggleCompact={() => setSidebarCompact((value) => !value)}
          onCloseMobile={() => setMobileNavigationOpen(false)}
          user={localUser}
          onOpenWorkspace={() => navigateToPage("library")}
          historyOpen={historyOpen}
          onOpenHistory={openHistory}
          recipeSection={recipeSection}
          onRecipeSectionChange={setRecipeSection}
          conversations={savedConversations}
          activeConversationId={conversation?.session_id}
          onNewConversation={clearConversation}
          onOpenConversation={loadConversation}
          onDeleteConversation={deleteConversation}
        />

        <main className="app-main" id="main-content" tabIndex={-1}>
          {showComposer ? (
            <section
              className="composer"
              data-prompt-surface
              data-scene={scene}
              data-pending={pending || undefined}
              aria-labelledby="ask-title"
              aria-busy={pending}
            >
              <div className="composer-topline">
                <p className="prompt-surface-title" id="ask-title">
                  {page === "conversations"
                    ? "Ask the evidence agent"
                    : page === "audit"
                      ? "Trace a product claim"
                      : page === "query"
                        ? "Build and inspect a query"
                        : "Ask the graph"}
                </p>
              </div>
              <div className="question-row" data-scene={scene}>
                {scene === "audit" ? (
                  <div className="audit-targets">
                    <label>
                      <span>Product code</span>
                      <input
                        value={auditCode}
                        onChange={(event) => {
                          setAuditCode(event.target.value);
                          setAudit(undefined);
                          setError(undefined);
                        }}
                        inputMode="numeric"
                        disabled={pending}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" && canRun && !pendingRef.current) {
                            event.preventDefault();
                            void runCurrentScene();
                          }
                        }}
                        aria-invalid={auditCodeInvalid}
                        aria-describedby={auditCodeInvalid ? "audit-code-error" : undefined}
                      />
                      {auditCodeInvalid ? <small id="audit-code-error">Use 8–14 digits.</small> : null}
                    </label>
                    <label>
                      <span>Allergen tag</span>
                      <input
                        value={auditAllergen}
                        onChange={(event) => {
                          setAuditAllergen(event.target.value);
                          setAudit(undefined);
                          setError(undefined);
                        }}
                        placeholder="en:milk"
                        disabled={pending}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" && canRun && !pendingRef.current) {
                            event.preventDefault();
                            void runCurrentScene();
                          }
                        }}
                        aria-invalid={auditAllergenInvalid}
                        aria-describedby={auditAllergenInvalid ? "audit-allergen-error" : undefined}
                      />
                      {auditAllergenInvalid ? <small id="audit-allergen-error">Start with <code>en:</code>.</small> : null}
                    </label>
                  </div>
                ) : (
                  <>
                    <label className="sr-only" htmlFor="question">Meal Mapper question</label>
                    <textarea
                      id="question"
                      value={question}
                      onChange={(event) => updateQuestion(event.target.value)}
                      onKeyDown={(event) => {
                        if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
                          event.preventDefault();
                          if (!pendingRef.current && canRun) void runCurrentScene();
                        }
                      }}
                      rows={1}
                      maxLength={1_000}
                      placeholder={
                        scene === "query"
                          ? "Ask a structured question, for example: Which products declare milk?"
                          : scene === "agent"
                            ? "Ask the evidence agent to find and prove a product claim."
                            : "Describe the products and evidence you want to retrieve."
                      }
                      spellCheck
                      aria-describedby={error ? "composer-error" : undefined}
                      aria-invalid={Boolean(error)}
                    />
                  </>
                )}
                <button className="primary-action prompt-action" type="button" disabled={pending || !canRun} onClick={() => void runCurrentScene()}>
                  {pending ? <LoaderCircle className="spin" aria-hidden /> : scene === "query" ? <Braces aria-hidden /> : <Search aria-hidden />}
                  <span>{pending ? "Checking evidence" : sceneVerb(scene)}</span>
                  {!pending ? <ArrowRight aria-hidden /> : null}
                </button>
              </div>
              <div className="composer-foot">
                <div className="composer-foot-left">
                  <div className="composer-contracts">
                    {scene === "agent" ? (
                      <span className="scenario-contract">{sceneContract(scene, agentMode)}</span>
                    ) : null}
                    {scene === "agent" ? (
                      <div className="agent-mode-switch" aria-label="Agent execution mode">
                        <button
                          type="button"
                          aria-pressed={agentMode === "live"}
                          disabled={pending || !meta?.live_model_configured}
                          title={meta?.live_model_configured ? "Run the configured agent model" : "No live model is configured"}
                          onClick={() => updateAgentMode("live")}
                        >Live model</button>
                        <button type="button" aria-pressed={agentMode === "replay"} disabled={pending} onClick={() => updateAgentMode("replay")}>Replay</button>
                      </div>
                    ) : null}
                  </div>
                </div>
                <div className="composer-shortcuts">
                  <button className="preset-button" type="button" disabled={pending} onClick={resetScene}><RotateCcw aria-hidden />Reset question</button>
                  {scene !== "audit" ? (
                    <>
                      <span className="question-length">{question.length}/1000</span>
                      <kbd title="Run with Command or Control + Enter">⌘/Ctrl ↵</kbd>
                    </>
                  ) : null}
                </div>
              </div>
              {error ? (
                <div className="inline-error" id="composer-error" role="alert">
                  <TriangleAlert aria-hidden />
                  <div><strong>{error.title}</strong><p>{error.message}</p></div>
                </div>
              ) : null}
            </section>
          ) : null}

          {page === "ask" ? (
            <>
              <TrustStrip scene={scene} pending={pending} hasResult={hasResult} error={Boolean(error)} onInspect={() => navigateToPage("audit")} />
              <div className="page-layout ask-page-layout">
                <div className="page-primary ask-primary">
                  <AnswerPanel scene="ground" search={search} selectedCandidate={selectedCandidate} />
                  <GraphCanvas
                    candidate={selectedCandidate}
                    neighborhood={neighborhood}
                    selectedFactId={visibleEvidence?.fact_id}
                    onSelectEvidence={(evidence) => evidence && setSelectedEvidence(evidence)}
                    retrievalMode={search?.retrieval_mode}
                    scene="ground"
                  />
                  <ResultRail
                    candidates={search?.candidates || []}
                    selectedCode={selectedCandidate?.code}
                    onSelect={selectCandidate}
                    retrievalMode={search?.retrieval_mode}
                    appliedFilters={search?.applied_filters}
                  />
                </div>
                <EvidenceLedger scene="ground" candidate={selectedCandidate} selectedEvidence={visibleEvidence} fallback={fallback} />
              </div>
            </>
          ) : null}

          {page === "recipes" ? (
            <RecipeStudioPage
              section={recipeSection}
              onSectionChange={setRecipeSection}
              voiceIntent={voiceRecipeIntent}
              initialExternalRecipe={recipeStudioSelection}
              historyItem={recipeHistoryItem}
              onHistoryItemConsumed={() => setRecipeHistoryItem(undefined)}
              onVoiceIntentConsumed={() => {
                setVoiceRecipeIntent("");
                setRecipeStudioSelection(undefined);
              }}
            />
          ) : null}
          {page === "library" ? (
            <LocalWorkspace
              user={localUser}
              onAuthenticated={setLocalUser}
              onSignOut={async () => {
                await api.logout();
                setLocalUser(null);
                setPage("library");
                window.history.replaceState(null, "", "#/library");
              }}
            />
          ) : null}

          {page === "conversations" ? (
            <div className="page-layout conversation-page-layout" data-evidence-open={conversationEvidenceOpen || undefined}>
                <ConversationWorkspace
                  question={question}
                  turns={conversation?.turns || []}
                  pending={pending}
                  liveConfigured={Boolean(meta?.live_model_configured)}
                  voiceConfigured={Boolean(meta?.voice?.realtime_stt_configured)}
                  ttsConfigured={Boolean(meta?.voice?.tts_configured)}
                  mode={agentMode}
                  canContinue={conversation?.can_continue ?? true}
                  sessionId={conversation?.session_id || ""}
                  modelLabel={meta?.agent_model || "Local model"}
                  error={error?.message}
                  evidenceReady={conversationEvidenceReady}
                  voice={voice}
                  voiceMessages={voiceMessages}
                  historyFocusTurn={conversationHistoryFocus}
                  recipeSuggestions={recipeSuggestions}
                  onSelectRecipe={openRecipeSuggestion}
                  onQuestionChange={updateQuestion}
                  onTextSubmit={runConversationText}
                  onShowEvidence={openConversationEvidence}
                />
                {conversationEvidenceOpen && agent && conversationEvidenceReady ? (
                  <>
                    <button
                      type="button"
                      className="conversation-evidence-scrim"
                      aria-label="Close evidence panel"
                      onClick={closeConversationEvidence}
                    />
                    <EvidenceLedger
                      scene="agent"
                      candidate={visibleCandidate}
                      selectedEvidence={visibleEvidence}
                      audit={audit}
                      fallback={false}
                      certificate={agent.certificate}
                      onClose={closeConversationEvidence}
                    />
                  </>
                ) : null}
              </div>
          ) : null}

          {page === "graph" ? (
            <GraphExplorerPage
              historyRequest={explorerHistoryRequest}
              onHistoryChange={() => setHistoryRevision((value) => value + 1)}
              onUseInAsk={(product) => {
                setQuestion(`Show the evidence path for product ${product.code}: ${product.product}.`);
                navigateToPage("ask");
              }}
            />
          ) : null}

          {page === "query" ? (
            <div className="page-layout query-page-layout">
              <div className="page-primary query-primary">
                <QueryResults query={query} />
                <CodeInspector key="query" query={query} scene="query" initialTab="cypher" />
              </div>
              <QuerySafetyLedger query={query} />
            </div>
          ) : null}

          {page === "audit" ? (
            <div className="audit-page-layout" data-audit-state={pending ? "running" : audit?.status || "idle"}>
              {audit || pending ? (
                <ProofSpine
                  meta={meta}
                  scene="audit"
                  pending={pending}
                  hasResult={Boolean(audit)}
                  fallback={false}
                  error={Boolean(error)}
                  rejected={false}
                  agentMode={agentMode}
                  audit={audit}
                />
              ) : null}
              {!audit ? <AuditGuide /> : null}
              {audit?.status === "withheld" ? (
                <>
                  <div className="page-primary audit-primary audit-withheld-primary">
                    <AuditWithheld audit={audit} />
                    <CodeInspector key="audit" audit={audit} scene="audit" />
                  </div>
                  <EvidenceLedger scene="audit" audit={audit} fallback={false} />
                </>
              ) : null}
              {verifiedAudit ? (
                <>
                  <div className="page-primary audit-primary">
                    <AuditVerified answer={verifiedAudit.answer} />
                    <GraphCanvas
                      candidate={verifiedAudit.candidate}
                      neighborhood={neighborhood}
                      selectedFactId={visibleEvidence?.fact_id}
                      onSelectEvidence={(evidence) => evidence && setSelectedEvidence(evidence)}
                      scene="audit"
                    />
                    <CodeInspector key="audit" audit={verifiedAudit} scene="audit" />
                  </div>
                  <EvidenceLedger scene="audit" candidate={verifiedAudit.candidate} selectedEvidence={visibleEvidence} audit={verifiedAudit} fallback={false} />
                </>
              ) : null}
            </div>
          ) : null}

          {page === "evaluation" ? (
            <EvaluationPage
              meta={meta}
              evaluation={evaluation}
              status={evaluationState}
            />
          ) : null}
          {page === "data" ? <DataSourcesPage meta={meta} /> : null}
          {page === "system" ? <SystemPage meta={meta} /> : null}

          {page !== "conversations" && voice.active ? (
            <div className="global-call-dock">
              <VoiceSessionBar
                voice={voice}
                configured={Boolean(meta?.voice?.realtime_stt_configured)}
                disabled={false}
                onTypeInstead={() => navigateToPage("conversations")}
              />
            </div>
          ) : null}

          <footer className="boundary-note">
            <Database aria-hidden />
            <p>Meal Mapper explores a captured Open Food Facts snapshot. It does not certify composition, allergen safety or medical suitability.</p>
            <span>query {meta?.query_model || "loading"} · agent {meta?.agent_model || "replay"} · embed {meta?.embedding_model || "loading"}</span>
          </footer>
        </main>
      </div>
      <WorkspaceHistory
        open={historyOpen}
        refreshKey={historyRevision}
        onClose={closeHistory}
        onUse={useHistoryItem}
      />
    </div>
  );
}
