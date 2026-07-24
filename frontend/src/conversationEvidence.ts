import type { AgentResponse, AuditResponse, ConversationResponse } from "./types";

export function certifiedAuditTarget(response?: AgentResponse) {
  const certifiedClaim = response?.certificate.audited_claims?.find((claim) => {
    const code = claim.product_id?.trim();
    const allergenTag = claim.allergen_tag?.trim();
    return (
      code &&
      allergenTag &&
      claim.fact_id?.trim() &&
      claim.source_url?.trim() &&
      claim.captured_at?.trim() &&
      /^[0-9]{8,14}$/.test(code) &&
      /^en:.{1,97}$/.test(allergenTag)
    );
  });
  if (certifiedClaim) {
    return {
      code: certifiedClaim.product_id.trim(),
      allergenTag: certifiedClaim.allergen_tag.trim(),
      factId: certifiedClaim.fact_id.trim(),
      sourceUrl: certifiedClaim.source_url.trim(),
      capturedAt: certifiedClaim.captured_at.trim(),
      exactProvenance: true as const,
    };
  }

  const auditEvent = [...(response?.trace || [])]
    .reverse()
    .find((event) => event.tool.includes("audit") && event.result.evidence);
  const rawEvidence = auditEvent?.result.evidence;
  if (!rawEvidence || typeof rawEvidence !== "object") {
    return legacyCertifiedAuditTarget(response);
  }
  const evidence = rawEvidence as Record<string, unknown>;
  const code = typeof evidence.code === "string" ? evidence.code.trim() : "";
  const allergenTag =
    typeof evidence.declared_allergen === "string"
      ? evidence.declared_allergen.trim()
      : "";
  const factId = typeof evidence.fact_id === "string" ? evidence.fact_id.trim() : "";
  const sourceUrl = typeof evidence.source_url === "string" ? evidence.source_url.trim() : "";
  const capturedAt = typeof evidence.captured_at === "string" ? evidence.captured_at.trim() : "";
  return (
    /^[0-9]{8,14}$/.test(code) &&
    /^en:.{1,97}$/.test(allergenTag) &&
    factId &&
    sourceUrl &&
    capturedAt
  )
    ? {
        code,
        allergenTag,
        factId,
        sourceUrl,
        capturedAt,
        exactProvenance: true as const,
      }
    : legacyCertifiedAuditTarget(response);
}

function legacyCertifiedAuditTarget(response?: AgentResponse) {
  const claim = response?.certificate.audited_claims?.find(
    (item) => item.product_id?.trim() && item.allergen_tag?.trim() && item.fact_id?.trim(),
  );
  const contentFactId = response?.content.match(/\bfact\s+([0-9a-f]{32,})\b/i)?.[1];
  const code = claim?.product_id?.trim() || response?.certificate.product_ids?.[0]?.trim() || "";
  const factId =
    claim?.fact_id?.trim() ||
    contentFactId ||
    response?.certificate.fact_ids?.[0]?.trim() ||
    "";
  const allergenTag =
    claim?.allergen_tag?.trim() ||
    response?.content.match(/\ben:[a-z0-9-]+\b/i)?.[0]?.toLowerCase() ||
    "";
  return /^[0-9]{8,14}$/.test(code) && /^en:.{1,97}$/.test(allergenTag) && factId
    ? {
        code,
        allergenTag,
        factId,
        exactProvenance: false as const,
      }
    : undefined;
}

export function auditMatchesCertifiedTarget(
  audit: AuditResponse,
  target: NonNullable<ReturnType<typeof certifiedAuditTarget>>,
): audit is Extract<AuditResponse, { status: "verified" }> {
  return (
    audit.status === "verified" &&
    audit.evidence.code === target.code &&
    audit.evidence.declared_allergen === target.allergenTag &&
    audit.evidence.fact_id === target.factId &&
    (!target.exactProvenance ||
      (audit.evidence.source_url === target.sourceUrl &&
        audit.evidence.captured_at === target.capturedAt)) &&
    audit.candidate?.code === target.code
  );
}

function humanizeLegacyCertifiedResponse(
  response: AgentResponse,
  audit: Extract<AuditResponse, { status: "verified" }>,
) {
  const isLegacyTechnicalAnswer =
    /\bProduct [0-9]{8,14}\b/i.test(response.content) ||
    /\bfact [0-9a-f]{16,}\b/i.test(response.content);
  if (!isLegacyTechnicalAnswer || !audit.candidate) return response;
  const allergen = audit.evidence.declared_allergen
    .replace(/^en:/, "")
    .replaceAll("-", " ");
  return {
    ...response,
    content:
      `**${audit.candidate.product}** lists **${allergen}** among the allergens declared on its label.\n\n` +
      "I verified this against the captured product record. This confirms the label declaration, not medical safety or physical absence.",
    certificate: {
      ...response.certificate,
      audited_claims: [
        {
          product_id: audit.evidence.code,
          allergen_tag: audit.evidence.declared_allergen,
          fact_id: audit.evidence.fact_id,
          source_url: audit.evidence.source_url,
          captured_at: audit.evidence.captured_at,
        },
      ],
    },
  };
}

export function hydrateRestoredConversation(
  conversation: ConversationResponse,
  audit: Extract<AuditResponse, { status: "verified" }>,
) {
  const latest = humanizeLegacyCertifiedResponse(conversation.latest, audit);
  return {
    ...conversation,
    latest,
    turns: conversation.turns.map((turn, index) =>
      index === conversation.turns.length - 1
        ? { ...turn, response: latest }
        : turn,
    ),
  };
}
