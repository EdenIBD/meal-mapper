import {
  Bot,
  Box,
  Braces,
  Check,
  CircleMinus,
  CircleDot,
  Database,
  FileCheck2,
  LoaderCircle,
  Search,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import type { AuditResponse, MetaResponse, Scene, StageState } from "../types";

interface Step {
  label: string;
  detail: string;
  state: StageState;
  icon: typeof Search;
}

const stateLabel: Record<StageState, string> = {
  waiting: "Waiting",
  running: "Running",
  passed: "Completed",
  rejected: "Rejected",
  fallback: "Reviewed fallback",
  unavailable: "Unavailable",
  withheld: "Answer withheld",
  not_required: "Not required for this trace",
};

function StateIcon({ state }: { state: StageState }) {
  if (state === "running") return <LoaderCircle className="spin" aria-hidden />;
  if (state === "rejected" || state === "unavailable" || state === "withheld") {
    return <ShieldAlert aria-hidden />;
  }
  if (state === "not_required") return <CircleMinus aria-hidden />;
  if (state === "waiting") return <CircleDot aria-hidden />;
  return <Check aria-hidden />;
}

function stateForStep(
  step: Scene,
  scene: Scene,
  pending: boolean,
  hasResult: boolean,
  error: boolean,
  fallback: boolean,
  rejected: boolean,
  generatorUnavailable?: boolean,
): StageState {
  if (scene === "audit" && step === "agent") return "not_required";
  const order: Scene[] = ["ground", "query", "audit", "agent"];
  if (step === scene && (error || rejected)) return step === "query" ? "rejected" : "withheld";
  if (step === scene && generatorUnavailable) return "unavailable";
  if (pending) return step === scene ? "running" : "waiting";
  if (hasResult && order.indexOf(step) <= order.indexOf(scene)) {
    return step === scene && fallback ? "fallback" : "passed";
  }
  return "waiting";
}

export function ProofSpine({
  meta,
  scene,
  pending,
  hasResult,
  fallback,
  error,
  rejected,
  agentMode,
  retrievalMode,
  generatorUnavailable,
  audit,
}: {
  meta?: MetaResponse;
  scene: Scene;
  pending: boolean;
  hasResult: boolean;
  fallback: boolean;
  error: boolean;
  rejected: boolean;
  agentMode?: "live" | "replay";
  retrievalMode?: string;
  generatorUnavailable?: boolean;
  audit?: AuditResponse;
}) {
  const details = scene === "agent"
    ? ["Resolve agent intent", "Bind bounded tools", "Verify source path", agentMode === "replay" ? "Synthesize replay" : "Synthesize answer"]
    : scene === "audit"
      ? ["Resolve audited target", "Bind safe traversal", "Verify source path", "Not used for direct audit"]
      : [
          retrievalMode === "semantic-exploration" ? "Resolve semantic intent" : "Resolve entities & intent",
          "Build safe Cypher",
          "Run read-only query",
        "Synthesize answer",
      ];
  const labels = scene === "audit"
    ? ["Target", "Traversal", "Verification", "Agent"]
    : ["Ground", "Query", "Audit", "Agent"];
  const auditStates: StageState[] | undefined = scene !== "audit" ? undefined : (() => {
    if (pending) return ["running", "waiting", "waiting", "not_required"];
    if (!audit) return ["waiting", "waiting", "waiting", "not_required"];
    if (audit.status === "verified") return ["passed", "passed", "passed", "not_required"];
    if (audit.reason.code === "product_not_found") return ["withheld", "not_required", "not_required", "not_required"];
    if (audit.reason.code === "allergen_not_declared") return ["passed", "withheld", "not_required", "not_required"];
    return ["passed", "passed", "withheld", "not_required"];
  })();
  const steps: Step[] = [
    {
      label: labels[0],
      detail: details[0],
      state: auditStates?.[0] || stateForStep("ground", scene, pending, hasResult, error, fallback, rejected),
      icon: Search,
    },
    {
      label: labels[1],
      detail: details[1],
      state: auditStates?.[1] || stateForStep("query", scene, pending, hasResult, error, fallback, rejected, generatorUnavailable),
      icon: Box,
    },
    {
      label: labels[2],
      detail: details[2],
      state: auditStates?.[2] || stateForStep("audit", scene, pending, hasResult, error, fallback, rejected),
      icon: ShieldCheck,
    },
    {
      label: labels[3],
      detail: details[3],
      state: auditStates?.[3] || stateForStep("agent", scene, pending, hasResult, error, fallback, rejected),
      icon: Bot,
    },
  ];
  const activeState = steps[["ground", "query", "audit", "agent"].indexOf(scene)]?.state;
  const safe = activeState === "passed" || activeState === "fallback";

  return (
    <aside className="proof-spine" aria-labelledby="proof-title">
      <div className="region-heading">
        <p id="proof-title">Proof pipeline</p>
      </div>
      <ol>
        {steps.map((step, index) => {
          const Icon = step.icon;
          const visibleState =
            scene === "audit" && step.state === "waiting"
              ? pending
                ? "Queued"
                : "Ready"
              : stateLabel[step.state];
          return (
            <li key={step.label} data-state={step.state}>
              <span className="proof-index" aria-hidden>{index + 1}</span>
              <div className="proof-marker"><Icon aria-hidden /></div>
              <div className="proof-copy">
                <strong>{step.label}</strong>
                <p>{step.detail}</p>
                <span className="proof-state"><StateIcon state={step.state} />{visibleState}</span>
              </div>
            </li>
          );
        })}
      </ol>

      <section className="schema-plan" aria-label="Validated schema plan">
        <p>Schema plan · validated · read-only</p>
        <dl>
          <div><Braces aria-hidden /><dt>Schema</dt><dd>Meal Mapper fixture</dd></div>
          <div><FileCheck2 aria-hidden /><dt>Security</dt><dd>Read-only</dd></div>
          <div><Database aria-hidden /><dt>Database</dt><dd>{meta ? `Neo4j ${meta.neo4j_version}` : "Connecting"}</dd></div>
        </dl>
        <span data-safe={safe || undefined}><Check aria-hidden />{safe ? "Active safety gates passed" : "Safety gates are enforced"}</span>
      </section>
    </aside>
  );
}
