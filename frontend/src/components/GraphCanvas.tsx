import {
  AlertTriangle,
  Box,
  Building2,
  FileText,
  Focus,
  Globe2,
  Leaf,
  Maximize2,
  Minus,
  Plus,
  Search,
  SlidersHorizontal,
  Tags,
} from "lucide-react";
import { useRef, useState } from "react";
import type { Candidate, EvidenceItem, NeighborhoodResponse, Scene } from "../types";

type NodeKind = "product" | "ingredient" | "allergen" | "category" | "brand" | "fact" | "source";

interface GraphNode {
  id: string;
  kind: NodeKind;
  label: string;
  meta: string;
  x: number;
  y: number;
  icon: typeof Box;
  evidence?: EvidenceItem;
}

function shortId(value: string) {
  return value.length > 15 ? `${value.slice(0, 8)}…${value.slice(-4)}` : value;
}

function cleanTag(value?: string) {
  return value?.replace(/^en:/, "").replaceAll("-", " ") || "Not returned";
}

export function GraphCanvas({
  candidate,
  neighborhood,
  selectedFactId,
  onSelectEvidence,
  scene,
}: {
  candidate?: Candidate;
  neighborhood?: NeighborhoodResponse;
  selectedFactId?: string;
  onSelectEvidence: (evidence?: EvidenceItem) => void;
  retrievalMode?: string;
  scene: Scene;
}) {
  const panelRef = useRef<HTMLElement>(null);
  const [zoom, setZoom] = useState(100);
  const [showLabels, setShowLabels] = useState(true);
  const [hoveredNodeId, setHoveredNodeId] = useState<string>();

  if (!candidate) {
    return (
      <section className="graph-panel graph-empty" aria-labelledby="graph-title">
        <div className="panel-title-row"><p id="graph-title">Knowledge graph</p></div>
        <div className="graph-empty-copy">
          <Focus aria-hidden />
          <h2>Ask a question to reveal its proof path.</h2>
          <span>The graph stays empty until Neo4j returns grounded entities.</span>
        </div>
      </section>
    );
  }

  const evidence = candidate.evidence.filter((item) => item.fact_id && item.source_url);
  const selected =
    evidence.find((item) => item.fact_id === selectedFactId) ||
    evidence.find((item) => item.predicate === "declares_allergen") ||
    evidence[0];
  const brandEvidence = evidence.find((item) => item.predicate === "brand");
  const nutritionEvidence = evidence.find((item) => item.predicate === "nutriscore_grade");
  const allergenEvidence = evidence.filter((item) => item.predicate === "declares_allergen");
  const neighborhoodNodes = neighborhood?.nodes || [];
  const ingredientNode =
    neighborhoodNodes.find((node) => node.label === "Ingredient" && /hazelnut|cocoa/.test(node.value)) ||
    neighborhoodNodes.find((node) => node.label === "Ingredient");
  const categoryNode =
    neighborhoodNodes.find((node) => node.label === "Category" && /spread|breakfast|chocolate/.test(node.value)) ||
    neighborhoodNodes.find((node) => node.label === "Category");
  const sourceEvidence = selected || evidence[0];

  const columns = { product: 13, context: 31, evidence: 56, source: 81 } as const;
  const auditNodes: GraphNode[] = [
    { id: candidate.code, kind: "product", label: candidate.product, meta: candidate.code, x: 8, y: 27, icon: Box },
    ...(allergenEvidence[0] ? [{ id: `allergen:${allergenEvidence[0].fact_id}`, kind: "allergen" as const, label: cleanTag(String(allergenEvidence[0].value)), meta: "Declared allergen", x: 70, y: 27, icon: AlertTriangle, evidence: allergenEvidence[0] }] : []),
    ...(selected ? [{ id: `fact:${selected.fact_id}`, kind: "fact" as const, label: selected.predicate.replaceAll("_", " "), meta: shortId(selected.fact_id), x: 8, y: 70, icon: FileText, evidence: selected }] : []),
    ...(sourceEvidence ? [{ id: `source:${sourceEvidence.source_id}`, kind: "source" as const, label: "Open Food Facts", meta: shortId(sourceEvidence.source_id), x: 70, y: 70, icon: Globe2, evidence: sourceEvidence }] : []),
  ];
  const nodes: GraphNode[] = scene === "audit" ? auditNodes : [
    { id: candidate.code, kind: "product", label: candidate.product, meta: candidate.code, x: columns.product, y: 52, icon: Box },
    ...(ingredientNode ? [{ id: ingredientNode.id, kind: "ingredient" as const, label: cleanTag(ingredientNode.value), meta: "Ingredient", x: columns.context, y: 19, icon: Leaf }] : []),
    ...(categoryNode ? [{ id: categoryNode.id, kind: "category" as const, label: cleanTag(categoryNode.value), meta: "Category", x: columns.context, y: 50, icon: Tags }] : []),
    ...(brandEvidence ? [{ id: `brand:${brandEvidence.fact_id}`, kind: "brand" as const, label: String(brandEvidence.value || candidate.brands[0]), meta: "Brand", x: columns.context, y: 81, icon: Building2, evidence: brandEvidence }] : []),
    ...(allergenEvidence[0] ? [{ id: `allergen:${allergenEvidence[0].fact_id}`, kind: "allergen" as const, label: cleanTag(String(allergenEvidence[0].value)), meta: "Declared allergen", x: columns.evidence, y: 18, icon: AlertTriangle, evidence: allergenEvidence[0] }] : []),
    ...(selected ? [{ id: `fact:${selected.fact_id}`, kind: "fact" as const, label: selected.predicate.replaceAll("_", " "), meta: shortId(selected.fact_id), x: columns.evidence, y: 52, icon: FileText, evidence: selected }] : []),
    ...(nutritionEvidence ? [{ id: `nutrition:${nutritionEvidence.fact_id}`, kind: "fact" as const, label: `Nutri-Score ${String(nutritionEvidence.value).toUpperCase()}`, meta: shortId(nutritionEvidence.fact_id), x: columns.evidence, y: 80, icon: FileText, evidence: nutritionEvidence }] : []),
    ...(sourceEvidence ? [{ id: `source:${sourceEvidence.source_id}`, kind: "source" as const, label: "Open Food Facts", meta: shortId(sourceEvidence.source_id), x: columns.source, y: 52, icon: Globe2, evidence: sourceEvidence }] : []),
  ];

  function changeZoom(delta: number) {
    setZoom((value) => Math.min(110, Math.max(80, value + delta)));
  }

  async function openFullscreen() {
    if (panelRef.current?.requestFullscreen) await panelRef.current.requestFullscreen();
  }

  return (
    <section className="graph-panel" data-scene={scene} aria-labelledby="graph-title" ref={panelRef}>
      <div className="panel-title-row graph-title-row">
        <div><p id="graph-title">Knowledge graph</p><span>{scene === "ground" ? "Grounded evidence path" : "Selected proof path"}</span></div>
        <div className="graph-toolbar" aria-label="Graph view controls">
          <button type="button" aria-label="Focus selected product" onClick={() => setZoom(100)}><Search aria-hidden /></button>
          <div className="zoom-control">
            <button type="button" aria-label="Zoom out" disabled={zoom <= 80} onClick={() => changeZoom(-10)}><Minus aria-hidden /></button>
            <output aria-live="polite">{zoom}%</output>
            <button type="button" aria-label="Zoom in" disabled={zoom >= 110} onClick={() => changeZoom(10)}><Plus aria-hidden /></button>
          </div>
          <button type="button" aria-label="Open graph fullscreen" onClick={openFullscreen}><Maximize2 aria-hidden /></button>
          <button type="button" aria-label={`${showLabels ? "Hide" : "Show"} relationship labels`} aria-pressed={showLabels} onClick={() => setShowLabels((value) => !value)}><SlidersHorizontal aria-hidden /></button>
        </div>
      </div>

      <div className="graph-stage" data-show-labels={showLabels || undefined} data-hovering={hoveredNodeId || undefined}>
        <div className="graph-map" style={{ transform: `scale(${zoom / 100})` }}>
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            <defs>
              <marker id="edge-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0 L8 4 L0 8 Z" /></marker>
              <marker id="answer-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0 L8 4 L0 8 Z" /></marker>
            </defs>
            {scene === "audit" ? <>
              <path className="graph-edge graph-edge-answer" d="M15 27 C31 27 51 27 67 27" markerEnd="url(#answer-arrow)" />
              <path className="graph-edge graph-edge-answer" d="M70 34 C70 51 28 52 11 66" markerEnd="url(#answer-arrow)" />
              <path className="graph-edge graph-edge-answer" d="M15 70 C31 70 51 70 67 70" markerEnd="url(#answer-arrow)" />
            </> : <>
            <path className="graph-edge" d="M16 48 C20 35 25 23 29 20" markerEnd="url(#edge-arrow)" />
            <path className="graph-edge graph-edge-category" d="M16.3 52 C21 51 25 50 28.8 50" markerEnd="url(#edge-arrow)" />
            <path className="graph-edge" d="M16 55 C24 56 25 74 29.2 80" markerEnd="url(#edge-arrow)" />
            <path className="graph-edge" d="M15.6 48 C25 5 44 4 54.5 15.5" markerEnd="url(#edge-arrow)" />
            <path className="graph-edge" d="M15.8 55 C24 72 42 90 54.2 82" markerEnd="url(#edge-arrow)" />
            <path className="graph-edge graph-edge-answer" d="M16.2 50.5 C28 34 42 38 53.8 50.5" markerEnd="url(#answer-arrow)" />
            <path className="graph-edge graph-edge-answer" d="M57.8 55 C64 66 74 66 79.8 55" markerEnd="url(#answer-arrow)" />
            </>}
          </svg>
          {(scene === "audit" ? [["DECLARES", 40, 20], ["HAS FACT", 40, 49], ["OBSERVED IN", 40, 63]] : [
            ["CONTAINS", 21, 33], ["IN CATEGORY", 21, 42], ["MADE BY", 24, 70],
            ["DECLARES", 40, 6], ["HAS FACT", 40, 37], ["SUPPORTED BY", 69, 66],
          ]).map(([label, x, y]) => <span className={`edge-label${label === "IN CATEGORY" ? " edge-label-category" : ""}`} style={{ left: `${x}%`, top: `${y}%` }} key={label}>{label}</span>)}
          {nodes.map((node) => {
            const Icon = node.icon;
            const content = <><span className="node-icon"><Icon aria-hidden /></span><span className="node-copy"><strong>{node.label}</strong><small>{node.meta}</small></span></>;
            const sharedProps = {
              className: "graph-node",
              "data-kind": node.kind,
              "data-selected": node.evidence?.fact_id === selected?.fact_id || undefined,
              "data-hovered": node.id === hoveredNodeId || undefined,
              style: { left: `${node.x}%`, top: `${node.y}%` },
              "aria-label": `${node.kind}: ${node.label}. ${node.meta}`,
              onMouseEnter: () => setHoveredNodeId(node.id),
              onMouseLeave: () => setHoveredNodeId(undefined),
            };
            return node.evidence ? <button type="button" {...sharedProps} key={`${node.kind}-${node.id}`} onFocus={() => setHoveredNodeId(node.id)} onBlur={() => setHoveredNodeId(undefined)} onClick={() => onSelectEvidence(node.evidence)}>{content}</button> : <div {...sharedProps} key={`${node.kind}-${node.id}`}>{content}</div>;
          })}
        </div>

        <div className="graph-legend" aria-label="Graph legend">
          <span><i data-kind="product" />Product</span>
          <span><i data-kind="allergen" />Allergen</span>
          <span><i data-kind="fact" />Fact</span>
          <span><i data-kind="source" />Source</span>
          {scene !== "audit" ? <><span><i data-kind="ingredient" />Ingredient</span><span><i data-kind="brand" />Brand</span><span className="legend-line" data-kind="relation" />Other relation</> : null}
          <span className="legend-line" data-kind="answer" />Answer path
        </div>
      </div>
    </section>
  );
}
