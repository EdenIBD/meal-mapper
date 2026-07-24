import {
  ArrowRight,
  Bot,
  Braces,
  Check,
  ChefHat,
  CircleDot,
  Clock3,
  Database,
  Download,
  FileCheck2,
  Gauge,
  GitBranch,
  Layers3,
  Network,
  Plus,
  ShieldCheck,
  Sparkles,
  Trash2,
  TriangleAlert,
  Terminal,
  UsersRound,
  Volume2,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Send } from "lucide-react";
import { api } from "../api";
import { SafeMarkdown } from "./SafeMarkdown";
import { VoiceSessionBar } from "./VoiceConversation";
import type {
  VoiceChatMessage,
  VoiceSessionController,
} from "./VoiceConversation";
import type {
  RecipeSuggestion,
  RecipeSuggestionResult,
} from "../recipeAssistant";
import type {
  ConversationResponse,
  ConversationTurn,
  EvaluationResponse,
  MetaResponse,
  PageId,
  SavedConversation,
  Scene,
} from "../types";

const pageCopy: Record<PageId, { eyebrow: string; title: string; description: string }> = {
  ask: {
    eyebrow: "Workspace",
    title: "Ask FoodGraph",
    description: "Grounded product discovery with graph evidence attached to every answer.",
  },
  recipes: {
    eyebrow: "Workspace",
    title: "Recipe Studio",
    description: "Build a recipe from snapshot products, then inspect its quantities, nutrition and proof path.",
  },
  library: {
    eyebrow: "Workspace",
    title: "My workspace",
    description: "Keep private recipe drafts, local preferences and a concise history of evidence work.",
  },
  conversations: {
    eyebrow: "Workspace",
    title: "Conversations",
    description: "Natural text and hands-free voice over the same bounded, evidence-backed agent.",
  },
  graph: {
    eyebrow: "Workspace",
    title: "Graph Explorer",
    description: "Inspect the entities, facts and source paths behind a selected product.",
  },
  query: {
    eyebrow: "Workspace",
    title: "Query Lab",
    description: "Turn natural language into reviewed, read-only Cypher and inspect every safety gate.",
  },
  audit: {
    eyebrow: "Trust",
    title: "Evidence & Audit",
    description: "Trace a claim from product to fact, source, capture time and execution decision.",
  },
  evaluation: {
    eyebrow: "Trust",
    title: "Quality checks",
    description: "See what has been verified, what needs review, and why it matters.",
  },
  data: {
    eyebrow: "Data",
    title: "Data & Sources",
    description: "Inspect both captured knowledge graphs, their provenance and the reviewed bridge between them.",
  },
  system: {
    eyebrow: "Data",
    title: "System",
    description: "Inspect both subgraph schemas, hybrid retrieval, bridge relationships and safety policy.",
  },
};

const conversationDateFormatter = new Intl.DateTimeFormat(undefined, {
  month: "short",
  day: "numeric",
});

export function PageHeading({ page, meta }: { page: PageId; meta?: MetaResponse }) {
  const copy = pageCopy[page];
  return (
    <header className="page-heading">
      <div>
        <span>{copy.eyebrow}</span>
        <h2>{copy.title}</h2>
        <p>{copy.description}</p>
      </div>
      {page === "system" ? <div className="page-heading-context">
        <span>Snapshot</span>
        <code>{meta?.snapshot_id || "Connecting"}</code>
        <small>{meta ? `${meta.product_count} products` : "Local fixture"}</small>
      </div> : null}
    </header>
  );
}

function trustState(
  scene: Scene,
  pending: boolean,
  hasResult: boolean,
  error: boolean,
  index: number,
) {
  if (error && index >= 1) return "rejected";
  if (pending) return index === 0 ? "passed" : index === 1 ? "running" : "waiting";
  if (!hasResult) return "waiting";
  const completed = scene === "query" ? 2 : 4;
  return index < completed ? "passed" : "waiting";
}

export function TrustStrip({
  scene,
  pending,
  hasResult,
  error,
  onInspect,
}: {
  scene: Scene;
  pending: boolean;
  hasResult: boolean;
  error: boolean;
  onInspect: () => void;
}) {
  const stages = [
    { label: "Intent grounded", icon: CircleDot },
    { label: "Query validated", icon: Braces },
    { label: "Evidence attached", icon: FileCheck2 },
    { label: "Answer ready", icon: ShieldCheck },
  ];
  return (
    <section className="trust-strip" aria-label="Answer trust status">
      <ol>
        {stages.map((stage, index) => {
          const Icon = stage.icon;
          const state = trustState(scene, pending, hasResult, error, index);
          return (
            <li key={stage.label} data-state={state}>
              <Icon aria-hidden />
              <span>{stage.label}</span>
              <small>{state === "passed" ? "Passed" : state === "running" ? "Checking" : state === "rejected" ? "Stopped" : "Waiting"}</small>
            </li>
          );
        })}
      </ol>
      <button type="button" onClick={onInspect}>
        View proof trace <ArrowRight aria-hidden />
      </button>
    </section>
  );
}

export function ConversationWorkspace({
  question,
  turns,
  pending,
  liveConfigured,
  voiceConfigured,
  ttsConfigured,
  mode,
  canContinue,
  sessionId,
  modelLabel,
  error,
  evidenceReady,
  voice,
  voiceMessages,
  historyFocusTurn,
  recipeSuggestions,
  onSelectRecipe,
  onReset,
  onQuestionChange,
  onTextSubmit,
  onShowEvidence,
  onLoadConversation,
  onDeleteConversation,
}: {
  question: string;
  turns: ConversationTurn[];
  pending: boolean;
  liveConfigured: boolean;
  voiceConfigured: boolean;
  ttsConfigured: boolean;
  mode: "live" | "replay";
  canContinue: boolean;
  sessionId: string;
  modelLabel: string;
  error?: string;
  evidenceReady: boolean;
  voice: VoiceSessionController;
  voiceMessages: VoiceChatMessage[];
  historyFocusTurn?: number;
  recipeSuggestions?: RecipeSuggestionResult;
  onSelectRecipe: (suggestion: RecipeSuggestion) => void;
  onReset: () => void;
  onQuestionChange: (value: string) => void;
  onTextSubmit: (value: string) => Promise<ConversationResponse | undefined>;
  onShowEvidence: () => void;
  onLoadConversation: (id: string) => Promise<unknown>;
  onDeleteConversation: (id: string) => Promise<void>;
}) {
  const threadRef = useRef<HTMLDivElement>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const [history, setHistory] = useState<SavedConversation[]>([]);
  const [openingId, setOpeningId] = useState<string>();
  useEffect(() => {
    const thread = threadRef.current;
    if (!thread) return;
    const focused = historyFocusTurn
      ? thread.querySelector<HTMLElement>(`[data-turn-index="${historyFocusTurn}"]`)
      : null;
    if (focused) {
      focused.scrollIntoView({ block: "center" });
      focused.focus({ preventScroll: true });
    }
    else thread.scrollTop = thread.scrollHeight;
  }, [historyFocusTurn, turns.length, voiceMessages.length, recipeSuggestions, pending]);
  useEffect(() => {
    void api.conversations()
      .then((value) => setHistory(value.conversations))
      .catch(() => setHistory([]));
  }, [turns.length, sessionId]);

  async function submitText() {
    const value = question.trim();
    if (!value || pending || !canContinue) return;
    if (voice.active && voice.sendMessage(value)) {
      onQuestionChange("");
      return;
    }
    await onTextSubmit(value);
  }

  const replayQuestion =
    "Find a relevant chocolate spread and prove one declared-allergen claim.";
  const starterPrompts = mode === "replay"
    ? [replayQuestion]
    : [
        "Find a chocolate spread and prove one allergen claim.",
        "Which oat cereals declare milk?",
        "Show the source for the selected product.",
      ];

  return (
    <div className="conversation-hub">
      <aside className="conversation-history-panel" aria-label="Saved conversations">
        <header>
          <div>
            <span>Your chats</span>
            <strong>{history.length} saved</strong>
          </div>
          <button type="button" onClick={onReset} aria-label="Start a new conversation">
            <Plus aria-hidden />
          </button>
        </header>
        <nav aria-label="Conversation history">
          {history.length ? (
            <ul>
              {history.map((item) => (
                <li key={item.id} data-active={item.id === sessionId || undefined}>
                  <button
                    type="button"
                    className="conversation-history-open"
                    aria-current={item.id === sessionId ? "page" : undefined}
                    disabled={pending || openingId === item.id}
                    onClick={async () => {
                      setOpeningId(item.id);
                      try {
                        await onLoadConversation(item.id);
                      } finally {
                        setOpeningId(undefined);
                      }
                    }}
                  >
                    <span>{item.title}</span>
                    <time dateTime={item.updated_at}>
                      {openingId === item.id
                        ? "Opening…"
                        : conversationDateFormatter.format(new Date(item.updated_at))}
                    </time>
                  </button>
                  <button
                    type="button"
                    className="conversation-history-delete"
                    aria-label={`Delete conversation: ${item.title}`}
                    disabled={pending}
                    onClick={async () => {
                      await onDeleteConversation(item.id);
                      setHistory((current) => current.filter((entry) => entry.id !== item.id));
                    }}
                  >
                    <Trash2 aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p>Your conversations will appear here after the first answer.</p>
          )}
        </nav>
      </aside>
      <section className="conversation-workspace" aria-labelledby="conversation-thread-title">
      <header className="conversation-header">
        <div className="conversation-title">
          <p id="conversation-thread-title">Conversations</p>
          <span className="conversation-model-status" data-mode={mode}>
            <i aria-hidden />
            {mode === "replay"
              ? "Reviewed offline demo"
              : liveConfigured
                ? `${modelLabel} · Neo4j grounded`
                : "Live model unavailable"}
          </span>
        </div>
      </header>
      <div className="conversation-thread" ref={threadRef}>
        {turns.length === 0 && voiceMessages.length === 0 && !pending ? (
          <div className="conversation-empty">
            <div className="conversation-empty-mark"><Sparkles aria-hidden /></div>
            <h3>{mode === "replay" ? "Run the reviewed evidence demo." : "Talk to your FoodGraph."}</h3>
            <p>
              {mode === "replay"
                ? "The local conversational model is not running. This reviewed question still works offline and keeps its evidence attached."
                : "Ask naturally by voice or text. The local agent searches your reviewed graph and keeps the evidence attached to every answer."}
            </p>
            <div className="conversation-prompts">
              {starterPrompts.map((prompt) => (
                <button
                  type="button"
                  key={prompt}
                  onClick={() => {
                    onQuestionChange(prompt);
                    composerRef.current?.focus();
                  }}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : null}
        {turns.map((turn) => (
          <div
            className="conversation-exchange"
            aria-label={
              turn.index === historyFocusTurn
                ? `Opened from History: conversation turn ${turn.index}`
                : undefined
            }
            data-history-focus={turn.index === historyFocusTurn || undefined}
            data-turn-index={turn.index}
            key={turn.index}
            tabIndex={turn.index === historyFocusTurn ? -1 : undefined}
          >
            <article
              className="chat-message chat-message-user"
              data-history-focus={turn.index === historyFocusTurn || undefined}
            >
              <div><strong>You</strong><p>{turn.question}</p></div>
            </article>
            <article
              className="chat-message chat-message-agent"
              data-history-focus={turn.index === historyFocusTurn || undefined}
            >
              <span><Bot aria-hidden /></span>
              <div>
                <strong>FoodGraph agent</strong>
                <SafeMarkdown value={turn.response.content} />
                <footer className="conversation-answer-actions">
                  <span><ShieldCheck aria-hidden /> Verified</span>
                  <span>
                    {turn.response.certificate.sources.length}{" "}
                    {turn.response.certificate.sources.length === 1 ? "source" : "sources"}
                  </span>
                  {ttsConfigured ? (
                    <button
                      type="button"
                      onClick={() => void voice.playTurn(sessionId, turn.index)}
                      disabled={voice.speakingTurn === turn.index}
                    >
                      <Volume2 aria-hidden />
                      {voice.speakingTurn === turn.index ? "Speaking" : "Play answer"}
                    </button>
                  ) : null}
                  {turn.index === turns.length && evidenceReady ? (
                    <button type="button" onClick={onShowEvidence}>View product</button>
                  ) : null}
                </footer>
              </div>
            </article>
          </div>
        ))}
        {voiceMessages.map((message) => (
          <article
            className={`chat-message ${
              message.role === "user"
                ? "chat-message-user"
                : "chat-message-agent"
            }`}
            key={message.id}
          >
            {message.role === "agent" ? <span><Bot aria-hidden /></span> : null}
            <div>
              <strong>
                {message.role === "user" ? "You" : "FoodGraph agent"}
                {message.channel === "voice" ? " · voice" : ""}
              </strong>
              {message.role === "agent"
                ? <SafeMarkdown value={message.message} />
                : <p>{message.message}</p>}
            </div>
          </article>
        ))}
        {recipeSuggestions?.suggestions.length ? (
          <section
            className="conversation-recipe-picker"
            aria-labelledby="conversation-recipe-picker-title"
          >
            <header>
              <div>
                <span><ChefHat aria-hidden /> Recipe choices</span>
                <h3 id="conversation-recipe-picker-title">
                  Alege ce vrei să gătești
                </h3>
                <p>
                  Vezi opțiunile pe scurt, apoi deschide rețeta completă în
                  Recipe Studio.
                </p>
              </div>
              <strong>{recipeSuggestions.suggestions.length} opțiuni</strong>
            </header>
            {recipeSuggestions.requestedDiet ? (
              <p className="conversation-recipe-preference">
                Preferință pentru Recipe Studio:{" "}
                <strong>
                  {recipeSuggestions.requestedDiet.replaceAll("-", " ")}
                </strong>
              </p>
            ) : null}
            <div className="conversation-recipe-grid">
              {recipeSuggestions.suggestions.map((recipe) => (
                <article className="conversation-recipe-card" key={recipe.id}>
                  <div className="conversation-recipe-image">
                    {recipe.image?.path ? (
                      <img
                        src={recipe.image.path}
                        alt=""
                        width="640"
                        height="360"
                        loading="lazy"
                      />
                    ) : (
                      <span aria-hidden><ChefHat /></span>
                    )}
                  </div>
                  <div className="conversation-recipe-card-body">
                    <div>
                      <span>{recipe.sourceLabel}</span>
                      <h4>{recipe.title}</h4>
                    </div>
                    <p>
                      {recipe.summary ||
                        recipe.ingredients.slice(0, 4).join(", ")}
                    </p>
                    <dl>
                      {recipe.time ? (
                        <div>
                          <dt><Clock3 aria-hidden /><span className="sr-only">Time</span></dt>
                          <dd>{recipe.time}</dd>
                        </div>
                      ) : null}
                      {recipe.servings ? (
                        <div>
                          <dt><UsersRound aria-hidden /><span className="sr-only">Servings</span></dt>
                          <dd>{recipe.servings}</dd>
                        </div>
                      ) : null}
                      <div>
                        <dt><Database aria-hidden /><span className="sr-only">FoodGraph matches</span></dt>
                        <dd>{recipe.productMatches} product matches</dd>
                      </div>
                    </dl>
                    <div className="conversation-recipe-ingredients">
                      {recipe.ingredients.slice(0, 3).map((ingredient) => (
                        <span key={ingredient}>{ingredient}</span>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => onSelectRecipe(recipe)}
                    >
                      Open in Recipe Studio <ArrowRight aria-hidden />
                    </button>
                  </div>
                </article>
              ))}
            </div>
            <footer>
              Source recipes are inspiration references. FoodGraph applies the
              requested nutrition style when you continue in Recipe Studio.
            </footer>
          </section>
        ) : null}
        {pending && question.trim() ? (
          <>
            <article className="chat-message chat-message-user">
              <div><strong>You</strong><p>{question}</p></div>
            </article>
            <article className="chat-message chat-message-agent" data-loading>
              <span><Bot aria-hidden /></span>
              <div className="conversation-thinking">
                <div className="conversation-thinking-heading">
                  <strong>FoodGraph is working on it</strong>
                  <span aria-hidden><i /><i /><i /></span>
                </div>
                <p>I’m following the evidence before I answer.</p>
                <ol aria-hidden>
                  <li><Sparkles /> Understanding your question</li>
                  <li><Network /> Searching the reviewed graph</li>
                  <li><ShieldCheck /> Verifying the source trail</li>
                </ol>
                <span className="sr-only" role="status" aria-live="polite">
                  FoodGraph is understanding your question, searching the graph and verifying its sources.
                </span>
              </div>
            </article>
          </>
        ) : null}
      </div>
      <div className="conversation-composer">
        <VoiceSessionBar
          voice={voice}
          configured={voiceConfigured}
          disabled={pending || !canContinue}
          onTypeInstead={() => composerRef.current?.focus()}
        />
        <div className="conversation-text-composer">
          <textarea
            ref={composerRef}
            value={question}
            onChange={(event) => onQuestionChange(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void submitText();
              }
            }}
            placeholder={canContinue ? "Ask FoodGraph anything about the reviewed data…" : "Turn limit reached. Start a new conversation."}
            disabled={pending || !canContinue}
            aria-label="Message FoodGraph"
          />
          <button
            type="button"
            className="conversation-send"
            onClick={() => void submitText()}
            disabled={pending || !canContinue || !question.trim()}
            aria-label="Send message"
          >
            <Send aria-hidden />
          </button>
        </div>
        {error ? <p className="conversation-error" role="alert">{error}</p> : null}
      </div>
      </section>
    </div>
  );
}

function MetricCard({
  icon: Icon,
  label,
  value,
  detail,
  status = "neutral",
}: {
  icon: typeof Gauge;
  label: string;
  value: string;
  detail: string;
  status?: "neutral" | "passed";
}) {
  return (
    <article className="metric-card" data-status={status}>
      <div><Icon aria-hidden /></div>
      <span>{label}</span>
      <strong>{value}</strong>
      <p>{detail}</p>
    </article>
  );
}

function percentage(value: number) {
  return `${(value * 100).toFixed(value === 1 ? 0 : 1)}%`;
}

const evaluationLabels: Record<string, string> = {
  structured: "Structured queries",
  unsafe: "Unsafe-query rejection",
  audit: "Evidence audit",
  agent: "Bounded agent",
  retrieval: "Retrieval",
};

function retrievalLabel(meta?: MetaResponse, fallback = "Retrieval") {
  const mode = meta?.retrieval?.mode?.trim();
  if (!mode) return fallback;
  const normalized = mode.toLowerCase();
  if (normalized.includes("hybrid") || (normalized.includes("lexical") && normalized.includes("semantic"))) {
    return "Hybrid lexical + semantic retrieval";
  }
  if (normalized.includes("lexical")) return "Lexical retrieval";
  if (normalized.includes("semantic") || normalized.includes("vector")) return "Semantic retrieval";
  return mode;
}

const evaluationFailureLabels: Record<string, string> = {
  embedding_generation_failed: "The question embedding could not be generated.",
  no_graph_results: "No candidate survived the reviewed graph constraint.",
  graph_precision_regressed: "The graph-constrained set was less precise than the vector entry set.",
  source_coverage_incomplete: "At least one graph-constrained result had no traceable source.",
  anchor_missing_vector: "The reviewed anchor was absent from the vector candidate set.",
  anchor_missing_graph: "The reviewed anchor was absent after graph constraints were applied.",
  anchor_requirement_not_met: "The reviewed anchor requirement was not met by this recorded run.",
};

function evaluationBoolean(value?: boolean | null) {
  return value == null ? "Not evaluated" : value ? "Yes" : "No";
}

function evaluationHash(value: string) {
  return value ? `${value.slice(0, 12)}…` : "Not recorded";
}

function downloadEvaluationReport(evaluation: EvaluationResponse) {
  const url = URL.createObjectURL(
    new Blob([`${JSON.stringify(evaluation, null, 2)}\n`], {
      type: "application/json",
    }),
  );
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `foodgraph-quality-checks-v${evaluation.benchmark_version}.json`;
  anchor.click();
  URL.revokeObjectURL(url);
}

export function EvaluationPage({
  meta,
  evaluation,
  status,
}: {
  meta?: MetaResponse;
  evaluation?: EvaluationResponse;
  status: "loading" | "ready" | "unavailable";
}) {
  if (!evaluation) {
    return (
      <div className="overview-page evaluation-page">
        <section
          className="surface-section evaluation-unavailable"
          aria-live="polite"
          data-status={status}
        >
          <Gauge aria-hidden />
          <div>
            <span>Versioned benchmark</span>
            <h3>{status === "loading" ? "Loading measured report" : "Measured report unavailable"}</h3>
            <p>
              {status === "loading"
                ? "Checking the committed report against the active fixture."
                : "The Workbench remains usable, but no score is shown until a report matching the active fixture can be loaded."}
            </p>
          </div>
        </section>
      </div>
    );
  }

  const { summary } = evaluation;
  const reportPredatesHybrid =
    meta?.retrieval?.mode?.toLowerCase().includes("hybrid") === true
    && evaluation.evaluator_version < 2;
  const labels: Record<string, string> = {
    ...evaluationLabels,
    retrieval: reportPredatesHybrid ? "Recorded vector baseline" : retrievalLabel(meta),
  };
  const orderedKinds = ["structured", "unsafe", "audit", "agent", "retrieval"]
    .map((kind) => [kind, summary.by_kind[kind]] as const)
    .filter((entry) => Boolean(entry[1]));
  const generatedAt = evaluation.generated_at
    ? new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date(evaluation.generated_at))
    : "Unknown";

  return (
    <div className="overview-page evaluation-page">
      <section className="evaluation-score surface-section">
        <div className="evaluation-score-main">
          <span>Quality checks</span>
          <div>
            <strong>{summary.passed}/{summary.case_count}</strong>
            <small>{percentage(summary.pass_rate)} of unweighted cases passed</small>
          </div>
          <p>
            A fixture-bound release gate for retrieval, query safety, provenance and bounded agent control.
          </p>
        </div>
        <dl>
          <div><dt>Failed cases</dt><dd>{summary.failed}</dd></div>
          <div><dt>Check set</dt><dd>v{evaluation.benchmark_version}</dd></div>
          <div><dt>Last evaluated</dt><dd>{generatedAt}</dd></div>
          <div><dt>Active fixture</dt><dd className="evaluation-verified"><Check aria-hidden /> Verified</dd></div>
        </dl>
      </section>
      <section className="metric-grid" aria-label="Evaluation overview">
        <MetricCard icon={Gauge} label="Vector category precision" value={percentage(summary.retrieval.mean_vector_constraint_precision)} detail="Mean share of vector-only candidates carrying the required category across 5 retrieval cases." />
        <MetricCard icon={Network} label="Graph-constrained category precision" value={percentage(summary.retrieval.mean_graph_constraint_precision)} detail="Mean category precision after reviewed graph constraints across the same 5 cases." status="passed" />
        <MetricCard icon={FileCheck2} label="Retrieval source coverage" value={percentage(summary.retrieval.mean_graph_source_coverage)} detail="Mean share of graph-constrained retrieval results with a traceable source path." status="passed" />
        <MetricCard icon={Layers3} label="Snapshot tested" value={meta ? `${meta.product_count} products` : "Checking"} detail={`Fixture ${evaluation.fixture_sha256.slice(0, 12)}…`} status={meta ? "passed" : "neutral"} />
      </section>
      <section className="evaluation-method surface-section" aria-labelledby="evaluation-method-title">
        <div className="section-heading">
          <div>
            <span>Method & reproducibility</span>
            <h3 id="evaluation-method-title">Know what ran live and what was replayed</h3>
          </div>
          <button type="button" className="secondary-action" onClick={() => downloadEvaluationReport(evaluation)}>
            <Download aria-hidden />
            Download public report
          </button>
        </div>
        <dl className="evaluation-method-grid">
          <div><dt>Structured planner</dt><dd><strong>Live</strong><span>{evaluation.query_model}</span></dd></div>
          <div><dt>Retrieval embeddings</dt><dd><strong>Live</strong><span>{evaluation.embedding_model}</span></dd></div>
          <div><dt>Bounded agent</dt><dd><strong>Replay</strong><span>Committed traces</span></dd></div>
          <div><dt>Evaluator</dt><dd><strong>v{evaluation.evaluator_version}</strong><code>{evaluationHash(evaluation.evaluator_sha256)}</code></dd></div>
        </dl>
        <details className="evaluation-reproduce">
          <summary><Terminal aria-hidden /> Reproduce this benchmark locally</summary>
          <p>Requires the local Neo4j snapshot and configured model endpoint.</p>
          <code>PYTHONPATH=src python scripts/run_competition_evaluation.py</code>
          <small>Benchmark <code>{evaluationHash(evaluation.benchmark_sha256)}</code> · {evaluation.execution_mode}</small>
        </details>
      </section>
      {reportPredatesHybrid ? (
        <aside className="overview-note">
          <TriangleAlert aria-hidden />
          <div>
            <strong>The recorded retrieval score predates hybrid fusion.</strong>
            <p>
              The active runtime now combines lexical, semantic and graph evidence. The 3/5
              retrieval result below remains the reproducible vector-era baseline until the
              benchmark is rerun with the configured embedding model.
            </p>
          </div>
        </aside>
      ) : null}
      <section className="evaluation-matrix surface-section">
        <div className="section-heading">
          <div><span>What was checked</span><h3>Results by check type</h3></div>
          <span className="evaluation-run-state" data-complete={summary.failed === 0}>
            {summary.failed === 0 ? <Check aria-hidden /> : <TriangleAlert aria-hidden />}
            {summary.failed === 0 ? "All gates passed" : `${summary.failed} misses retained`}
          </span>
        </div>
        <div className="evaluation-rows">
          {orderedKinds.map(([kind, result]) => (
            <article key={kind}>
              <div>
                <strong>{labels[kind] || kind}</strong>
                <p>{result.passed} of {result.cases} cases passed</p>
              </div>
              <div
                className="evaluation-progress"
                role="progressbar"
                aria-label={`${labels[kind] || kind}: ${percentage(result.pass_rate)} passed`}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(result.pass_rate * 100)}
              >
                <span style={{ width: percentage(result.pass_rate) }} />
              </div>
              <small data-passed={result.pass_rate === 1}>
                {result.pass_rate === 1 ? <Check aria-hidden /> : <TriangleAlert aria-hidden />}
                {percentage(result.pass_rate)}
              </small>
            </article>
          ))}
        </div>
      </section>
      {evaluation.retrieval_diagnostics.length ? (
        <section className="evaluation-diagnostics surface-section" aria-labelledby="retrieval-diagnostics-title">
          <div className="section-heading">
            <div>
              <span>Retrieval transparency</span>
              <h3 id="retrieval-diagnostics-title">Vector and hybrid anchor ranks</h3>
            </div>
          </div>
          <div className="evaluation-table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Vector rank</th>
                  <th>Vector score</th>
                  <th>Hybrid rank</th>
                  <th>Semantic</th>
                  <th>Lexical</th>
                  <th>Combined</th>
                </tr>
              </thead>
              <tbody>
                {evaluation.retrieval_diagnostics.map((item) => (
                  <tr key={item.id}>
                    <th scope="row">{item.id}</th>
                    <td>{item.anchor_vector_rank ?? "Outside depth"}</td>
                    <td>{item.anchor_vector_score?.toFixed(3) ?? "—"}</td>
                    <td>{item.anchor_hybrid_rank ?? "Outside depth"}</td>
                    <td>{item.anchor_semantic_score?.toFixed(3) ?? "—"}</td>
                    <td>{item.anchor_lexical_score?.toFixed(3) ?? "—"}</td>
                    <td>{item.anchor_combined_score?.toFixed(3) ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="evaluation-diagnostics-note">
            A hybrid pass does not imply vector-only recall. Ranks outside the
            diagnostic depth remain visible instead of being reported as vector success.
          </p>
        </section>
      ) : null}
      {evaluation.failed_cases.length ? (
        <section className="evaluation-failures surface-section">
          <div className="section-heading">
            <div><span>Open findings</span><h3>Failures remain visible</h3></div>
            <TriangleAlert aria-hidden />
          </div>
          <div className="evaluation-failure-grid">
            {evaluation.failed_cases.map((failure) => (
              <article key={failure.id}>
                <header>
                  <span>{failure.id} · {failure.kind}</span>
                  <strong>{failure.anchor_code || "No anchor"}</strong>
                </header>
                <p>{failure.question}</p>
                <div className="evaluation-failure-reason">
                  <TriangleAlert aria-hidden />
                  <div>
                    <strong>Why it failed</strong>
                    <ul>
                      {failure.failure_reasons.map((reason) => (
                        <li key={reason}>{evaluationFailureLabels[reason] || "A reviewed evaluation condition was not met."}</li>
                      ))}
                    </ul>
                  </div>
                </div>
                <dl>
                  <div><dt>Category</dt><dd><code>{failure.category_tag || "—"}</code></dd></div>
                  <div><dt>Vector candidates</dt><dd>{failure.vector_result_count ?? "—"}</dd></div>
                  <div><dt>Graph candidates</dt><dd>{failure.graph_result_count ?? "—"}</dd></div>
                  <div><dt>Anchor in vector</dt><dd data-failed={failure.anchor_in_vector === false}>{evaluationBoolean(failure.anchor_in_vector)}</dd></div>
                  <div><dt>Anchor after graph</dt><dd data-failed={failure.anchor_in_graph === false}>{evaluationBoolean(failure.anchor_in_graph)}</dd></div>
                  <div><dt>Vector category precision</dt><dd>{failure.vector_constraint_precision == null ? "—" : percentage(failure.vector_constraint_precision)}</dd></div>
                  <div><dt>Graph category precision</dt><dd>{failure.graph_constraint_precision == null ? "—" : percentage(failure.graph_constraint_precision)}</dd></div>
                  <div><dt>Retrieval source coverage</dt><dd>{failure.graph_source_coverage == null ? "—" : percentage(failure.graph_source_coverage)}</dd></div>
                </dl>
              </article>
            ))}
          </div>
        </section>
      ) : null}
      <aside className="overview-note">
        <FileCheck2 aria-hidden />
        <div>
          <strong>How to read this.</strong>
          <p>
            The headline is an unweighted pass count across 32 fixture-bound cases, not a general accuracy estimate.
            Retrieval passes when the reviewed anchor survives the hybrid graph-constrained result set and every returned path has a source; vector-only recall is reported separately.
            The fixture is curated for this demo and does not establish product, allergy or medical safety.
          </p>
        </div>
      </aside>
    </div>
  );
}

export function DataSourcesPage({ meta }: { meta?: MetaResponse }) {
  const cookbook = meta?.external_recipe_fixture;
  const taxonomy = cookbook?.taxonomy_extension;
  const coverage = cookbook?.coverage;
  const bridgeMode = cookbook?.bridge?.mode;
  const hybridReported = meta?.retrieval?.mode
    ?.toLowerCase()
    .includes("hybrid");
  const matchedRecipes = coverage?.recipes_with_product_link ?? coverage?.recipes_with_match;
  const totalRecipes = coverage?.recipes ?? cookbook?.recipe_count;
  const matchedOccurrences = coverage?.product_linked_occurrences ?? coverage?.matched_ingredient_occurrences;
  const totalOccurrences = coverage?.ingredient_occurrences;
  const extensionOccurrences = coverage?.taxonomy_extension_occurrences;
  const resolvedOccurrences = coverage?.vocabulary_resolved_occurrences;
  const unresolvedOccurrences = coverage?.unresolved_occurrences;
  return (
    <div className="overview-page data-page">
      <section className="source-hero surface-section">
        <div className="source-mark"><Database aria-hidden /></div>
        <div>
          <span>Primary captured source</span>
          <h3>Open Food Facts snapshot</h3>
          <p>Community-maintained product label data captured into a reproducible local fixture.</p>
        </div>
        <dl>
          <div><dt>Products</dt><dd>{meta?.product_count ?? "—"}</dd></div>
          <div><dt>Recipe templates</dt><dd>{meta?.recipe_count ?? "—"}</dd></div>
          <div><dt>Graph records</dt><dd>{meta?.graph_node_count ?? "—"}</dd></div>
          <div><dt>Snapshot</dt><dd><code>{meta?.snapshot_id || "Connecting"}</code></dd></div>
          <div><dt>Fixture SHA</dt><dd><code>{meta?.fixture_sha256?.slice(0, 16) || "Checking"}…</code></dd></div>
        </dl>
      </section>
      <section className="source-hero surface-section">
        <div className="source-mark"><GitBranch aria-hidden /></div>
        <div>
          <span>Explicit vocabulary extension · not product evidence</span>
          <h3>Open Food Facts ingredient taxonomy</h3>
          <p>Recipe-only vocabulary extension pinned to an official source commit and kept outside product claims.</p>
        </div>
        <dl>
          <div><dt>Extension taxons</dt><dd>{taxonomy?.taxon_count ?? "—"}</dd></div>
          <div><dt>Relationship</dt><dd><code>{taxonomy?.relationship || "MATCHES_OFF_TAXON"}</code></dd></div>
          <div><dt>License</dt><dd>{taxonomy?.source?.license || "ODbL-1.0"}</dd></div>
          <div><dt>Source commit</dt><dd><code>{taxonomy?.source?.source_commit?.slice(0, 12) || "Checking"}…</code></dd></div>
          <div><dt>Extension SHA</dt><dd><code>{taxonomy?.sha256?.slice(0, 16) || "Checking"}…</code></dd></div>
        </dl>
      </section>
      <section className="source-hero surface-section">
        <div className="source-mark"><Layers3 aria-hidden /></div>
        <div>
          <span>Captured recipe knowledge graph</span>
          <h3>Wikibooks Cookbook snapshot</h3>
          <p>Revision-pinned recipes and ingredient evidence captured for reproducible offline search and graph traversal.</p>
        </div>
        <dl>
          <div><dt>Recipes</dt><dd>{cookbook?.recipe_count ?? "—"}</dd></div>
          <div><dt>Source</dt><dd>{cookbook?.source?.name || "English Wikibooks Cookbook"}</dd></div>
          <div><dt>License</dt><dd>{cookbook?.source?.license || "CC BY-SA 4.0"}</dd></div>
          <div><dt>Capture</dt><dd>{cookbook?.source?.retrieved_at || "Pinned revisions"}</dd></div>
          <div><dt>Fixture SHA</dt><dd><code>{cookbook?.sha256?.slice(0, 16) || "Checking"}…</code></dd></div>
        </dl>
      </section>
      <section className="surface-section" aria-labelledby="cross-graph-coverage-title">
        <div className="section-heading">
          <div>
            <span>Cross-graph bridge coverage</span>
            <h3 id="cross-graph-coverage-title">Product links and vocabulary extensions stay separate</h3>
          </div>
          <Network aria-hidden />
        </div>
        <div className="evaluation-method-grid">
          <div><dt>Bridge strategy</dt><dd><strong>{bridgeMode || "Audited lexical identity"}</strong><span>Method, score and review state retained</span></dd></div>
          <div><dt>Product-backed recipes</dt><dd><strong>{matchedRecipes ?? "—"}{matchedRecipes != null && totalRecipes != null ? ` / ${totalRecipes}` : ""}</strong><span>At least one link to an observed product ingredient</span></dd></div>
          <div><dt>Product-backed mentions</dt><dd><strong>{matchedOccurrences ?? "—"}{matchedOccurrences != null && totalOccurrences != null ? ` / ${totalOccurrences}` : ""}</strong><span>{coverage?.product_linked_concepts ?? coverage?.matched_concepts ?? "—"} concepts backed by the product fixture</span></dd></div>
          <div><dt>Taxonomy extensions</dt><dd><strong>{extensionOccurrences ?? "—"}{extensionOccurrences != null && totalOccurrences != null ? ` / ${totalOccurrences}` : ""}</strong><span>{coverage?.taxonomy_extension_concepts ?? "—"} concepts resolved only as explicit extensions</span></dd></div>
          <div><dt>Total vocabulary resolved</dt><dd><strong>{resolvedOccurrences ?? "—"}{resolvedOccurrences != null && totalOccurrences != null ? ` / ${totalOccurrences}` : ""}</strong><span>{unresolvedOccurrences ?? "—"} mentions remain unresolved</span></dd></div>
        </div>
        <p>
          <strong>Extensions are not product evidence.</strong>{" "}
          The Open Food Facts taxonomy extension resolves recipe vocabulary through{" "}
          <code>MATCHES_OFF_TAXON</code>, but creates no Product→IngredientTaxon or{" "}
          Product→CONTAINS claim. {hybridReported
            ? "Product candidates still use only the separately audited product-backed bridge."
            : "Unmatched concepts remain visible instead of being silently guessed."}
        </p>
      </section>
      <section className="data-contract-grid">
        <article className="surface-section">
          <span>Provenance</span><h3>Every material claim keeps its path.</h3>
          <ul><li>Stable product code</li><li>Fact identifier and predicate</li><li>Source URL and field</li><li>Capture timestamp and source agent</li></ul>
        </article>
        <article className="surface-section">
          <span>Boundaries</span><h3>Missing declarations are not physical absence.</h3>
          <ul><li>Crowdsourced label data may be incomplete</li><li>Snapshot results can become stale</li><li>No medical or allergen-safety certification</li><li>Package labels remain authoritative</li></ul>
        </article>
      </section>
      <aside className="overview-note">
        <ShieldCheck aria-hidden />
        <div><strong>Snapshot status</strong><p>This workspace is running from the committed local snapshot. Product browsing, recipes and evidence paths use the same versioned data.</p></div>
      </aside>
    </div>
  );
}

export function SystemPage({ meta }: { meta?: MetaResponse }) {
  const productSchema = [
    ["Product", "MADE_BY", "Brand"],
    ["Product", "IN_CATEGORY", "Category"],
    ["Product", "CONTAINS", "Ingredient"],
    ["Product", "DECLARES_ALLERGEN", "Allergen"],
    ["Product", "HAS_FACT", "Fact"],
    ["Fact", "OBSERVED_IN", "Source"],
  ];
  const cookbookSchema = [
    ["ExternalRecipe", "HAS_VERSION", "ExternalRecipeVersion"],
    ["ExternalRecipeVersion", "SOURCED_FROM", "RecipeNetworkSource"],
    ["ExternalRecipeVersion", "USES", "IngredientConcept"],
  ];
  const bridgeSchema = [
    ["IngredientConcept", "MATCHES_FOODGRAPH_INGREDIENT", "Ingredient"],
    ["IngredientConcept", "MATCHES_OFF_TAXON (extension)", "IngredientTaxon"],
    ["Product", "CONTAINS", "Ingredient"],
  ];
  const retrievalMode = retrievalLabel(meta, "Vector + reviewed graph");
  const retrievalDetail = meta?.retrieval
    ? [
        meta.retrieval.lexical_index || "lexical channel",
        meta.retrieval.semantic_index || meta.embedding_model || "semantic channel",
      ].join(" + ")
    : `${meta?.embedding_model || "Embedding model"} + graph constraints`;
  return (
    <div className="overview-page system-page">
      <section className="runtime-grid">
        <MetricCard icon={Database} label="Database" value={meta?.database || "Connecting"} detail={`Neo4j ${meta?.neo4j_version || "runtime check"}`} status={meta ? "passed" : "neutral"} />
        <MetricCard icon={Network} label="Retrieval" value={retrievalMode} detail={retrievalDetail} status={meta?.vector_index?.toLowerCase() === "online" ? "passed" : "neutral"} />
        <MetricCard icon={Braces} label="Query model" value={meta?.query_model || "Loading"} detail="Natural language to validated Cypher" />
        <MetricCard icon={Bot} label="Agent model" value={meta?.agent_model || "Replay"} detail={meta?.live_model_configured ? "Live bounded agent configured" : "Committed deterministic replay"} />
        <MetricCard icon={Layers3} label="Loaded graph" value={meta ? `${meta.graph_node_count ?? "—"} nodes` : "Checking"} detail={meta ? `${meta.graph_relationship_count ?? "—"} relationships · ${meta.recipe_count ?? "—"} recipes` : "Live local runtime"} status={meta ? "passed" : "neutral"} />
      </section>
      <section className="schema-surface surface-section">
        <div className="section-heading">
          <div><span>Product knowledge graph</span><h3>Open Food Facts evidence schema</h3></div>
          <Network aria-hidden />
        </div>
        <div className="schema-rows">
          {productSchema.map(([from, relation, to]) => (
            <article key={`${from}-${relation}-${to}`}>
              <strong>{from}</strong><span>{relation}</span><strong>{to}</strong>
            </article>
          ))}
        </div>
      </section>
      <section className="schema-surface surface-section">
        <div className="section-heading">
          <div><span>Recipe knowledge graph</span><h3>Wikibooks Cookbook revision schema</h3></div>
          <Layers3 aria-hidden />
        </div>
        <div className="schema-rows">
          {cookbookSchema.map(([from, relation, to]) => (
            <article key={`${from}-${relation}-${to}`}>
              <strong>{from}</strong><span>{relation}</span><strong>{to}</strong>
            </article>
          ))}
        </div>
      </section>
      <section className="schema-surface surface-section">
        <div className="section-heading">
          <div><span>Cross-graph bridge</span><h3>Reviewed ingredient identity connects both graphs</h3></div>
          <Network aria-hidden />
        </div>
        <div className="schema-rows">
          {bridgeSchema.map(([from, relation, to]) => (
            <article key={`${from}-${relation}-${to}`}>
              <strong>{from}</strong><span>{relation}</span><strong>{to}</strong>
            </article>
          ))}
        </div>
      </section>
      <section className="safety-policy surface-section">
        <div><ShieldCheck aria-hidden /><span>Execution policy</span></div>
        <h3>Generated graph queries are guarded.</h3>
        <p>FoodGraph validates the schema surface, rejects mutation keywords and requires Neo4j EXPLAIN before execution. Credentials never enter the browser response.</p>
      </section>
    </div>
  );
}
