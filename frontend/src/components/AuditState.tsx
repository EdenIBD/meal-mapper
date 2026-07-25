import { BotOff, FileCheck2, FileSearch, Route, ScanSearch, ShieldAlert, ShieldCheck } from "lucide-react";
import type { AuditResponse } from "../types";

export function AuditGuide() {
  return (
    <section className="audit-state audit-guide" aria-labelledby="audit-guide-title">
      <FileSearch aria-hidden />
      <div>
        <p>Direct provenance check</p>
        <h2 id="audit-guide-title">Trace one declared product claim.</h2>
        <div className="audit-guide-steps">
          <article>
            <span><ScanSearch aria-hidden /></span>
            <div><strong>1 · Enter target</strong><small>Product code + declared <code>en:*</code> allergen tag</small></div>
          </article>
          <article>
            <span><Route aria-hidden /></span>
            <div><strong>2 · Trace claim</strong><small>Run the reviewed, parameterized read-only traversal</small></div>
          </article>
          <article>
            <span><FileCheck2 aria-hidden /></span>
            <div><strong>3 · Inspect source</strong><small>Review the fact, source field and capture time</small></div>
          </article>
        </div>
        <span className="audit-guide-boundary"><BotOff aria-hidden />Direct audits do not use an agent or generated Cypher.</span>
      </div>
    </section>
  );
}

export function AuditWithheld({ audit }: { audit: Extract<AuditResponse, { status: "withheld" }> }) {
  return (
    <section className="audit-state audit-withheld" aria-live="polite" aria-labelledby="audit-withheld-title">
      <ShieldAlert aria-hidden />
      <div>
        <p>Answer withheld</p>
        <h2 id="audit-withheld-title">Meal Mapper could not confirm this claim.</h2>
        <p>{audit.reason.message}</p>
        <small>Target: {audit.target.code} · {audit.target.allergen_tag}</small>
      </div>
    </section>
  );
}

export function AuditVerified({ answer }: { answer: string }) {
  return (
    <section className="audit-verified" aria-live="polite">
      <ShieldCheck aria-hidden />
      <div><p>Grounded answer</p><p>{answer}</p></div>
    </section>
  );
}
