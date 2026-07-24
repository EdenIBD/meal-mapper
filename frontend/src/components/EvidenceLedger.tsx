import { Box, Check, Download, ExternalLink, FileKey2, Link2, ShieldCheck, X } from "lucide-react";
import { useEffect, useRef } from "react";
import type { AgentResponse, AuditResponse, Candidate, EvidenceItem, Scene } from "../types";

function formatTime(value?: string) {
  if (!value) return "Not returned";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : date.toLocaleString("en-GB", { timeZone: "UTC" }) + " UTC";
}

function shortId(value?: string) {
  if (!value) return "Not returned";
  return value.length > 18 ? `${value.slice(0, 8)}…${value.slice(-6)}` : value;
}

function cleanValue(value?: string | number | null) {
  return String(value ?? "Not returned").replace(/^en:/, "").replaceAll("_", " ");
}

function evidenceLabel(evidence: EvidenceItem) {
  if (evidence.predicate === "brand") return "Brand";
  if (evidence.predicate === "declares_allergen") return "Allergen";
  if (evidence.predicate === "nutriscore_grade") return "Nutrition grade";
  return "Fact";
}

function humanToolName(tool: string) {
  if (tool.includes("search")) return "Product search";
  if (tool.includes("audit")) return "Claim verification";
  return "Evidence check";
}

export function EvidenceLedger({
  candidate,
  selectedEvidence,
  audit,
  fallback,
  certificate,
  scene,
  onClose,
}: {
  candidate?: Candidate;
  selectedEvidence?: EvidenceItem;
  audit?: AuditResponse;
  fallback: boolean;
  certificate?: AgentResponse["certificate"];
  scene: Scene;
  onClose?: () => void;
}) {
  const asideRef = useRef<HTMLElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const audited = audit?.status === "verified" ? audit.evidence : undefined;
  const candidateMatchesAudit = !audited || !candidate || candidate.code === audited.code;
  const visibleCandidate = candidateMatchesAudit ? candidate : undefined;
  const evidence =
    selectedEvidence &&
    visibleCandidate?.evidence.some((item) => item.fact_id === selectedEvidence.fact_id)
      ? selectedEvidence
      : visibleCandidate?.evidence[0];
  const sourceEvidence = evidence || visibleCandidate?.evidence[0];
  const entries = audited ? [] : visibleCandidate ? visibleCandidate.evidence.slice(0, 4) : [];
  const count = audited ? 4 : visibleCandidate ? entries.length + 2 : 0;
  const countLabel = onClose ? `${count} verified items` : `${count} evidences`;

  useEffect(() => {
    contentRef.current?.scrollTo({ top: 0 });
  }, [scene, visibleCandidate?.code, audited?.fact_id, certificate?.steps]);

  useEffect(() => {
    const aside = asideRef.current;
    if (!aside || !onClose) return;
    const trapFocus = (event: KeyboardEvent) => {
      if (
        event.key !== "Tab" ||
        !onClose
      ) return;
      const focusable = Array.from(
        aside.querySelectorAll<HTMLElement>(
          'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      );
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    aside.addEventListener("keydown", trapFocus);
    return () => aside.removeEventListener("keydown", trapFocus);
  }, [onClose]);

  function downloadEvidence() {
    const payload = { candidate: visibleCandidate, audit, certificate, fallback };
    const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `foodgraph-evidence-${visibleCandidate?.code || audited?.code || "record"}.json`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <aside
      ref={asideRef}
      className={`evidence-ledger${onClose ? " conversation-product-modal" : ""}`}
      aria-labelledby="ledger-title"
      role={onClose ? "dialog" : undefined}
      aria-modal={onClose ? true : undefined}
    >
      <div className="panel-title-row ledger-title">
        <div>
          <p id="ledger-title">{onClose ? "Product details" : "Structured answer"}</p>
          <span>{onClose ? "Verified from the reviewed snapshot" : count ? `${countLabel}${certificate ? " · certificate" : ""}` : "Awaiting evidence"}</span>
        </div>
        {onClose ? (
          <button type="button" className="ledger-close" onClick={onClose} aria-label="Close product details">
            <X aria-hidden />
          </button>
        ) : <ShieldCheck aria-hidden />}
      </div>

      {!visibleCandidate && !audit ? (
        <div className="ledger-empty"><FileKey2 aria-hidden /><strong>No unsupported answer is shown.</strong><p>Run a scene to attach source and capture time to the claim.</p></div>
      ) : audit?.status === "withheld" ? (
        <div className="ledger-empty ledger-withheld"><ShieldCheck aria-hidden /><strong>No claim was confirmed.</strong><p>{audit.reason.message}</p></div>
      ) : (
        <div className="ledger-content" ref={contentRef}>
          <section className="structured-card" data-kind="product">
            <span className="ledger-index">1</span>
            <div className="structured-card-heading"><p>Product code</p><code>{visibleCandidate?.code || audited?.code}</code></div>
            <div className="structured-product">
              {visibleCandidate?.image_url ? (
                <img src={visibleCandidate.image_url} alt={`Package of ${visibleCandidate.product}`} loading="lazy" />
              ) : (
                <span className="product-image-fallback" aria-hidden><Box /></span>
              )}
              <div className="structured-product-copy">
                <h2>{visibleCandidate?.product || `Product ${audited?.code}`}</h2>
                <dl>
                  {visibleCandidate?.brands.length ? <div><dt>Brand</dt><dd>{visibleCandidate.brands.join(", ")}</dd></div> : null}
                  {visibleCandidate?.nutriscore ? <div><dt>Nutri-Score</dt><dd className="nutri-scale" data-score={visibleCandidate.nutriscore.toLowerCase()}><span>A</span><span>B</span><span>C</span><span>D</span><span>E</span></dd></div> : null}
                  {visibleCandidate?.declared_allergens.length ? <div><dt>Decl. allergens</dt><dd>{visibleCandidate.declared_allergens.map(cleanValue).join(", ")}</dd></div> : null}
                </dl>
                {sourceEvidence?.source_url ? <a href={sourceEvidence.source_url} target="_blank" rel="noreferrer">Open product source <ExternalLink aria-hidden /></a> : null}
              </div>
            </div>
          </section>

          {audited ? (
            <>
              <section className="structured-card" data-kind="allergen">
                <span className="ledger-index">2</span>
                <div className="structured-card-heading"><p>Declared allergen</p><code>{audited.declared_allergen}</code></div>
                <h3>{cleanValue(audited.declared_allergen)}</h3>
                <dl>
                  <div><dt>Claim</dt><dd>Product declares allergen</dd></div>
                  <div><dt>Snapshot</dt><dd>Confirmed</dd></div>
                </dl>
              </section>
              <section className="structured-card" data-kind="fact" data-selected>
                <span className="ledger-index">3</span>
                <div className="structured-card-heading"><p>Fact</p><code>{shortId(audited.fact_id)}</code></div>
                <h3>declares allergen</h3>
                <dl>
                  <div><dt>Source field</dt><dd><code>{audited.source_field}</code></dd></div>
                  <div><dt>Attributed to</dt><dd>{audited.source_agent}</dd></div>
                  <div><dt>Confidence</dt><dd><span className="status-inline"><Check aria-hidden />{Math.round(audited.confidence * 100)}%</span></dd></div>
                </dl>
              </section>
            </>
          ) : entries.map((item, itemIndex) => {
            const selected = item.fact_id === evidence?.fact_id;
            return (
              <section className="structured-card" data-kind={evidenceLabel(item).toLowerCase().replace(" ", "-")} data-selected={selected || undefined} key={item.fact_id}>
                <span className="ledger-index">{itemIndex + 2}</span>
                <div className="structured-card-heading"><p>{evidenceLabel(item)}</p><code>{shortId(item.fact_id)}</code></div>
                <h3>{item.predicate === "declares_allergen" ? cleanValue(item.value) : cleanValue(item.value || item.predicate)}</h3>
                <dl>
                  <div><dt>Evidence</dt><dd>{item.predicate.replaceAll("_", " ")}</dd></div>
                  <div><dt>Source</dt><dd>Open Food Facts (product)</dd></div>
                </dl>
              </section>
            );
          })}

          {sourceEvidence || audited ? (
            <section className="structured-card" data-kind="source">
              <span className="ledger-index">{audited ? 4 : entries.length + 2}</span>
              <div className="structured-card-heading"><p>Source</p><code>{shortId(sourceEvidence?.source_id)}</code></div>
              <h3>Open Food Facts (product)</h3>
              <dl>
                <div><dt>Captured</dt><dd>{formatTime(audited?.captured_at || sourceEvidence?.captured_at)}</dd></div>
                <div><dt>Fallback</dt><dd>{fallback ? "Reviewed fallback" : "Not used"}</dd></div>
              </dl>
              <a href={audited?.source_url || sourceEvidence?.source_url} target="_blank" rel="noreferrer"><Link2 aria-hidden />Open source <ExternalLink aria-hidden /></a>
            </section>
          ) : null}

          {certificate ? (
            <section className="structured-card" data-kind="certificate">
              <span className="ledger-index">{count + 1}</span>
              <div className="structured-card-heading">
                <p>Agent certificate</p>
                <code>{Number.isFinite(certificate.steps) ? `${certificate.steps}/6` : "Certified"}</code>
              </div>
              <h3>{certificate.grounding_check === "passed" ? "Evidence verified" : "Answer withheld"}</h3>
              <dl>
                <div>
                  <dt>Checks</dt>
                  <dd>{onClose ? certificate.tools_used.map(humanToolName).join(" → ") : certificate.tools_used.join(" → ")}</dd>
                </div>
                <div>
                  <dt>Answer</dt>
                  <dd>{onClose && certificate.answer_mode ? "Evidence-backed response" : certificate.answer_mode || "Withheld"}</dd>
                </div>
              </dl>
            </section>
          ) : null}
        </div>
      )}

      <div className="ledger-footer"><span><FileKey2 aria-hidden />{countLabel}</span><button type="button" onClick={downloadEvidence} disabled={!count}><Download aria-hidden />Download</button></div>
    </aside>
  );
}
