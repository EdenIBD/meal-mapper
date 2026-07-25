import { Check, Clipboard, Download, FileClock, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { queryGeneratorUnavailable } from "../queryState";
import type { AgentResponse, AuditResponse, Candidate, QueryResponse, Scene } from "../types";

const cypherTokenPattern = /(\/\/[^\n]*|'(?:\\'|[^'])*'|\$[A-Za-z_]\w*|\b\d+(?:\.\d+)?\b|\b(?:MATCH|OPTIONAL|WHERE|WITH|UNWIND|RETURN|ORDER|BY|LIMIT|AS|AND|OR|NOT|EXISTS|DISTINCT|IN|ASC|DESC|IS|NULL|TRUE|FALSE)\b)/gim;
const cypherKeywords = new Set([
  "MATCH", "OPTIONAL", "WHERE", "WITH", "UNWIND", "RETURN", "ORDER", "BY",
  "LIMIT", "AS", "AND", "OR", "NOT", "EXISTS", "DISTINCT", "IN", "ASC",
  "DESC", "IS", "NULL", "TRUE", "FALSE",
]);

function CypherCode({ value }: { value: string }) {
  let offset = 0;
  return (
    <code>
      {value.split(cypherTokenPattern).map((token) => {
        const key = `${offset}-${token}`;
        offset += token.length;
        let kind = "";
        if (token.startsWith("//")) kind = "syntax-comment";
        else if (token.startsWith("'")) kind = "syntax-string";
        else if (token.startsWith("$")) kind = "syntax-parameter";
        else if (/^\d/.test(token)) kind = "syntax-number";
        else if (cypherKeywords.has(token.toUpperCase())) kind = "syntax-keyword";
        return kind ? <span className={kind} key={key}>{token}</span> : token;
      })}
    </code>
  );
}

export function CodeInspector({
  query,
  agent,
  candidate,
  audit,
  scene,
  initialTab = "cypher",
}: {
  query?: QueryResponse;
  agent?: AgentResponse;
  candidate?: Candidate;
  audit?: AuditResponse;
  scene?: Scene;
  initialTab?: "cypher" | "audit";
}) {
  const [tab, setTab] = useState<"cypher" | "audit">(initialTab);
  const generated = query?.generated_cypher || "";
  const generatorUnavailable = queryGeneratorUnavailable(query);
  const executed = query?.executed_cypher || query?.cypher || query?.validation?.cypher || "";
  const evidenceTraversal = candidate ? `MATCH (p:Product {code: $code})
OPTIONAL MATCH (p)-[:MADE_BY]->(b:Brand)
OPTIONAL MATCH (p)-[:DECLARES_ALLERGEN]->(a:Allergen)
OPTIONAL MATCH (p)-[:HAS_FACT]->(f:Fact)
OPTIONAL MATCH (f)-[:OBSERVED_IN]->(s:Source)
RETURN p, b, a, f, s
LIMIT $limit` : "";
  const code =
    query?.fallback_used && generated && executed
      ? `${generated}\n\n// REVIEWED FALLBACK EXECUTED\n${executed}`
      : generated || executed || evidenceTraversal;
  const lineNumbers = (code || "// Choose Query, enter a question, then generate safely.")
    .split("\n")
    .map((_line, lineNumber) => lineNumber + 1);

  async function copyCode() {
    if (code) await navigator.clipboard.writeText(code);
  }

  function downloadCode() {
    if (!code) return;
    const url = URL.createObjectURL(new Blob([code], { type: "text/plain" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `meal-mapper-${scene || "query"}.cypher`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  if (scene === "audit" && audit) {
    const traversal = audit.traversal;
    const withheld = audit.status === "withheld";
    return (
      <section className="code-inspector audit-traversal" aria-label="Audit traversal">
        <div className="code-tabs">
          <strong>Audit traversal</strong>
          <span className={`query-status ${withheld ? "is-error" : ""}`}>
            {withheld ? <ShieldAlert aria-hidden /> : <Check aria-hidden />}
            {withheld ? "Traversal withheld" : "Reviewed traversal · read-only"}
          </span>
          <button className="copy-button" type="button" onClick={() => void navigator.clipboard.writeText(traversal.cypher)} aria-label="Copy traversal"><Clipboard aria-hidden /></button>
          <button className="download-button" type="button" onClick={() => {
            const url = URL.createObjectURL(new Blob([traversal.cypher], { type: "text/plain" }));
            const anchor = document.createElement("a");
            anchor.href = url;
            anchor.download = "meal-mapper-audit-traversal.cypher";
            anchor.click();
            URL.revokeObjectURL(url);
          }} aria-label="Download audit traversal"><Download aria-hidden />Download</button>
        </div>
        <div className="code-body code-body--with-meta">
          <div className="line-numbers" aria-hidden>{traversal.cypher.split("\n").map((_line, lineNumber) => <span key={lineNumber}>{lineNumber + 1}</span>)}</div>
          <pre aria-label="Reviewed audit traversal"><CypherCode value={traversal.cypher} /></pre>
          <dl className="code-meta">
            <div><dt>Kind</dt><dd>Parameterized audit</dd></div>
            <div><dt>Execution</dt><dd>{traversal.executed ? "Read traversal returned evidence" : "No complete provenance returned"}</dd></div>
            <div><dt>Safety</dt><dd>Read-only</dd></div>
          </dl>
        </div>
      </section>
    );
  }

  return (
    <section className="code-inspector" aria-label="Cypher and audit inspector">
      <div className="code-tabs" role="tablist" aria-label="Query inspector view">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "cypher"}
          onClick={() => setTab("cypher")}
        >
          Generated Cypher
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "audit"}
          onClick={() => setTab("audit")}
        >
          Audit trail
        </button>
        <button className="copy-button" type="button" onClick={copyCode} disabled={!code} aria-label="Copy Cypher">
          <Clipboard aria-hidden />
        </button>
        <button className="download-button" type="button" onClick={downloadCode} disabled={!code} aria-label="Download Cypher">
          <Download aria-hidden />
        </button>
      </div>

      {tab === "cypher" ? (
        <div className="code-body" role="tabpanel">
          <div className="line-numbers" aria-hidden>
            {lineNumbers.map((lineNumber) => <span key={`line-${lineNumber}`}>{lineNumber}</span>)}
          </div>
          <pre aria-label="Generated Cypher query">
            <CypherCode value={code || "// Choose Query, enter a question, then generate safely."} />
          </pre>
        </div>
      ) : (
        <div className="audit-trail" role="tabpanel">
          {query?.fallback_reason || query?.rejection_reason ? (
            <article data-kind="rejected">
              <ShieldAlert aria-hidden />
              <div>
                <strong>{generatorUnavailable ? "Generator unavailable" : "Candidate rejected"}{query.fallback_used ? " — reviewed fallback executed" : " — nothing executed"}</strong>
                <p>{query.rejection_reason || query.fallback_reason}</p>
              </div>
            </article>
          ) : null}
          {query?.explain?.ok ? (
            <article data-kind="passed">
              <Check aria-hidden />
              <div><strong>Neo4j EXPLAIN passed</strong><p>{query.explain.operator_type || "Read plan returned"}</p></div>
            </article>
          ) : null}
          {agent?.trace.map((event) => (
            <article key={`${event.step}-${event.tool}`}>
              <FileClock aria-hidden />
              <div><strong>Step {event.step}: {event.tool}</strong><p>{event.duration_ms != null ? `${event.duration_ms} ms` : "Tool result recorded"}</p></div>
            </article>
          ))}
          {!query && !agent ? <p className="audit-empty">{scene === "audit" && candidate ? "Direct audit completed; no generated Cypher was required." : "Run Query or Agent to inspect every gate."}</p> : null}
        </div>
      )}
    </section>
  );
}
