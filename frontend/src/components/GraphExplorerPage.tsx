import { ArrowRight, Box, ChevronRight, LoaderCircle, Search, Send, SlidersHorizontal, X } from "lucide-react";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import type { ExplorerEntityType, ExplorerProduct, ExplorerProductsResponse, NeighborhoodNode } from "../types";

const entityTypes: Array<{ value: ExplorerEntityType; label: string }> = [
  { value: "product", label: "Products" },
  { value: "brand", label: "Brands" },
  { value: "ingredient", label: "Ingredients" },
  { value: "allergen", label: "Allergens" },
];

const nodeKinds = ["Product", "Ingredient", "Category", "Brand", "Allergen", "Fact", "Source", "Label", "Additive"];

function entityNoun(type: ExplorerEntityType, count: number) {
  const label = type === "product" ? "product" : type;
  return `${count} ${label}${count === 1 ? "" : "s"}`;
}

function readable(value: string) {
  return value.replace(/^en:/, "").replace(/^fr:/, "").replaceAll("-", " ");
}

function displayNodeLabel(node: NeighborhoodNode) {
  return node.label === "Fact" ? "Evidence" : node.label;
}

function entryKey(entry: ExplorerProduct) {
  return `${entry.entity_label || "Product"}:${entry.product}:${entry.code}`;
}

function nodePosition(node: NeighborhoodNode, index: number) {
  const lane = { Product: 12, Ingredient: 35, Category: 35, Brand: 35, Allergen: 59, Fact: 59, Source: 82, Label: 82, Additive: 82 }[node.label] ?? 59;
  const presets: Record<string, number[]> = {
    Product: [50], Ingredient: [18, 34], Category: [58], Brand: [82], Allergen: [18, 34], Fact: [62], Source: [82], Label: [62], Additive: [48],
  };
  return { x: lane, y: (presets[node.label] || [50])[index % (presets[node.label] || [50]).length] };
}

export function GraphExplorerPage({
  onUseInAsk,
  historyRequest,
  onHistoryChange,
}: {
  onUseInAsk: (product: ExplorerProduct) => void;
  historyRequest?: {
    id: string;
    query: string;
    entityType: ExplorerEntityType;
    snapshot?: ExplorerProductsResponse;
    failure?: string;
  };
  onHistoryChange: () => void;
}) {
  const [entityType, setEntityType] = useState<ExplorerEntityType>("product");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<ExplorerProduct[]>([]);
  const [resultTotal, setResultTotal] = useState(0);
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [catalogResults, setCatalogResults] = useState<ExplorerProduct[]>([]);
  const [catalogOffset, setCatalogOffset] = useState(0);
  const [catalogHasMore, setCatalogHasMore] = useState(false);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [selected, setSelected] = useState<ExplorerProduct>();
  const [nodes, setNodes] = useState<NeighborhoodNode[]>([]);
  const [edges, setEdges] = useState<Array<{ source: string; target: string; type: string }>>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string>();
  const [visibleKinds, setVisibleKinds] = useState<Set<string>>(new Set(["Product", "Ingredient", "Category", "Brand", "Allergen", "Fact", "Source"]));
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>();
  const loadRequest = useRef(0);
  const neighborhoodRequest = useRef(0);

  const loadProducts = async (
    nextQuery = query,
    nextType = entityType,
    recordHistory = false,
  ) => {
    const requestId = ++loadRequest.current;
    neighborhoodRequest.current += 1;
    setLoading(true);
    setError(undefined);
    setResults([]);
    setResultTotal(0);
    setSelected(undefined);
    setNodes([]);
    setEdges([]);
    setSelectedNodeId(undefined);
    try {
      const response = await api.explorerProducts(nextQuery, nextType, 10, 0, recordHistory);
      if (requestId !== loadRequest.current) return;
      setResults(response.results);
      setResultTotal(response.total);
      if (response.results.length) await selectProduct(response.results[0]);
      if (!response.results.length) { setSelected(undefined); setNodes([]); setEdges([]); }
      if (recordHistory) onHistoryChange();
    } catch (cause) {
      if (requestId !== loadRequest.current) return;
      setError(cause instanceof Error ? cause.message : "Could not search the local snapshot.");
    } finally {
      if (requestId === loadRequest.current) setLoading(false);
    }
  };

  const loadCatalog = async (append = false) => {
    setCatalogLoading(true);
    try {
      const offset = append ? catalogOffset : 0;
      const response = await api.explorerProducts(query, entityType, 24, offset);
      setCatalogResults((current) => append ? [...current, ...response.results] : response.results);
      setCatalogOffset(response.offset + response.results.length);
      setCatalogHasMore(response.has_more);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not browse the local snapshot.");
    } finally { setCatalogLoading(false); }
  };

  function openCatalog() { setCatalogOpen(true); void loadCatalog(); }
  function chooseCatalogProduct(product: ExplorerProduct) { setCatalogOpen(false); void selectProduct(product); }

  useEffect(() => {
    if (!catalogOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === "Escape") setCatalogOpen(false); };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [catalogOpen]);

  const selectProduct = async (product: ExplorerProduct) => {
    const requestId = ++neighborhoodRequest.current;
    setSelected(product); setSelectedNodeId(`Product:${product.code}`); setError(undefined);
    try {
      const neighborhood = await api.neighborhood(product.code);
      if (requestId !== neighborhoodRequest.current) return;
      setNodes(neighborhood.nodes); setEdges(neighborhood.edges);
    } catch (cause) {
      if (requestId !== neighborhoodRequest.current) return;
      setNodes([]); setEdges([]);
      setError(cause instanceof Error ? cause.message : "This product has no loaded graph neighborhood.");
    }
  };

  useEffect(() => {
    if (historyRequest) {
      setQuery(historyRequest.query);
      setEntityType(historyRequest.entityType);
      if (historyRequest.failure) {
        loadRequest.current += 1;
        neighborhoodRequest.current += 1;
        setResults([]);
        setResultTotal(0);
        setSelected(undefined);
        setNodes([]);
        setEdges([]);
        setSelectedNodeId(undefined);
        setError(historyRequest.failure);
        setLoading(false);
      } else if (historyRequest.snapshot) {
        loadRequest.current += 1;
        neighborhoodRequest.current += 1;
        setResults(historyRequest.snapshot.results);
        setResultTotal(historyRequest.snapshot.total);
        setError(undefined);
        setLoading(false);
        setSelected(historyRequest.snapshot.results[0]);
        setNodes([]);
        setEdges([]);
        setSelectedNodeId(undefined);
      } else {
        void loadProducts(historyRequest.query, historyRequest.entityType);
      }
    } else {
      void loadProducts("", "product");
    }
  }, [historyRequest?.id]); // Initial catalog load is not a user search and is not saved.

  const byKind = useMemo(() => nodes.reduce<Record<string, number>>((acc, node) => ({ ...acc, [node.label]: (acc[node.label] || 0) + 1 }), {}), [nodes]);
  const curatedNodes = useMemo(() => {
    const caps: Record<string, number> = { Product: 1, Ingredient: 2, Category: 1, Brand: 1, Allergen: 2, Fact: 1, Source: 1, Label: 1, Additive: 1 };
    const used: Record<string, number> = {};
    return nodes.filter((node) => { used[node.label] = (used[node.label] || 0) + 1; return used[node.label] <= (caps[node.label] || 1); });
  }, [nodes]);
  const filteredNodes = curatedNodes.filter((node) => visibleKinds.has(node.label));
  const activeIds = new Set(filteredNodes.map((node) => node.id));
  const filteredEdges = edges.filter((edge) => activeIds.has(edge.source) && activeIds.has(edge.target));
  const positions = useMemo(() => {
    const counts: Record<string, number> = {};
    return new Map(curatedNodes.map((node) => {
      const index = counts[node.label] || 0; counts[node.label] = index + 1;
      return [node.id, nodePosition(node, index)];
    }));
  }, [curatedNodes]);
  const selectedNode = filteredNodes.find((node) => node.id === selectedNodeId) || filteredNodes[0];

  function submit(event: FormEvent) { event.preventDefault(); setSelected(undefined); setCatalogOpen(false); void loadProducts(query, entityType, true); }
  function changeType(value: ExplorerEntityType) { setEntityType(value); setSelected(undefined); setCatalogOpen(false); void loadProducts(query, value, true); }
  function toggleKind(kind: string) {
    if (kind === "Product") return;
    setVisibleKinds((current) => { const next = new Set(current); next.has(kind) ? next.delete(kind) : next.add(kind); return next; });
  }

  return <section className="graph-explorer" aria-label="Manual graph explorer">
    <div className="explorer-toolbar" data-prompt-surface>
      <p className="prompt-surface-title">Explore the graph</p>
      <form className="explorer-search" onSubmit={submit}>
        <label className="sr-only" htmlFor="explorer-search">Search the graph snapshot</label>
        <input id="explorer-search" value={query} maxLength={1_000} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => {
          if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
            event.preventDefault();
            event.currentTarget.form?.requestSubmit();
          }
        }} placeholder="Search product, brand, ingredient or allergen" />
        <button className="explorer-search-button prompt-action" type="submit" disabled={loading}>
          {loading ? <LoaderCircle className="is-spinning" aria-hidden /> : <Search aria-hidden />}
          <span>{loading ? "Searching" : "Search snapshot"}</span>
          {!loading ? <ArrowRight aria-hidden /> : null}
        </button>
      </form>
      <div className="explorer-prompt-shortcuts">
        <span className="explorer-query-length">{query.length}/1000</span>
        <kbd title="Search with Command or Control + Enter">⌘/Ctrl ↵</kbd>
      </div>
    </div>

    <div className="explorer-type-tabs" role="tablist" aria-label="Search entity type">
      {entityTypes.map((type) => <button key={type.value} type="button" role="tab" aria-selected={entityType === type.value} onClick={() => changeType(type.value)}>{type.label}</button>)}
    </div>

    <div className="explorer-workbench">
      <aside className="explorer-results" aria-label="Snapshot search results">
        <div className="explorer-panel-heading"><div><span>Snapshot results</span><strong>{loading ? "Searching…" : `${results.length} of ${entityNoun(entityType, resultTotal)}`}</strong></div></div>
        {error ? <p className="explorer-error">{error}</p> : null}
        <div className="explorer-result-list">
          {results.map((product) => <button type="button" className="explorer-result" data-selected={entryKey(product) === (selected ? entryKey(selected) : "") || undefined} key={entryKey(product)} onClick={() => void selectProduct(product)}>
            {product.image_url ? <img src={product.image_url} alt="" /> : <span className="explorer-product-fallback"><Box aria-hidden /></span>}
            <span><strong>{readable(product.product)}</strong><small>{product.brands.map(readable).join(", ") || "No linked product returned"}</small><code>{product.entity_label || "Product"} · {product.code}</code></span><ChevronRight aria-hidden />
          </button>)}
          {!loading && !results.length ? <p className="explorer-empty">No {entityType}s matched this snapshot search.</p> : null}
        </div>
        {resultTotal > results.length ? <button className="explorer-browse-all" type="button" onClick={openCatalog}>Browse all {entityNoun(entityType, resultTotal)} <ChevronRight aria-hidden /></button> : null}
      </aside>

      <section className="explorer-canvas" aria-labelledby="explorer-canvas-title">
        <header className="explorer-panel-heading"><div><span id="explorer-canvas-title">Knowledge graph</span><strong>{selected ? selected.product : "Select a product"}</strong></div><span className="explorer-status">Representative product loaded</span></header>
        <div className="explorer-filter-row" aria-label="Visible graph node types"><SlidersHorizontal aria-hidden />
          {nodeKinds.filter((kind) => byKind[kind]).map((kind) => <button type="button" aria-pressed={visibleKinds.has(kind)} key={kind} onClick={() => toggleKind(kind)}>{kind === "Fact" ? "Evidence" : kind} <small>{byKind[kind]}</small></button>)}
        </div>
        <div className="explorer-map" aria-live="polite">
          {selected && filteredNodes.length ? <>
            <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
              {filteredEdges.map((edge) => { const source = positions.get(edge.source); const target = positions.get(edge.target); if (!source || !target) return null; return <path key={`${edge.source}-${edge.target}-${edge.type}`} d={`M${source.x + 4} ${source.y} C${(source.x + target.x) / 2} ${source.y}, ${(source.x + target.x) / 2} ${target.y}, ${target.x - 4} ${target.y}`} />; })}
            </svg>
            {filteredNodes.map((node) => { const position = positions.get(node.id)!; return <button type="button" className="explorer-node" data-kind={node.label.toLowerCase()} data-selected={node.id === selectedNode?.id || undefined} key={node.id} style={{ left: `${position.x}%`, top: `${position.y}%` }} onClick={() => setSelectedNodeId(node.id)}><span>{displayNodeLabel(node)}</span><strong>{readable(node.value)}</strong></button>; })}
          </> : <div className="explorer-map-empty"><Box aria-hidden /><strong>Select a result to map its graph neighborhood.</strong><span>Each line connects real nodes returned by Neo4j.</span></div>}
        </div>
      </section>

      <aside className="explorer-inspector" aria-label="Selected graph node">
        <div className="explorer-panel-heading"><div><span>Inspector</span><strong>{selectedNode ? readable(selectedNode.value) : "No node selected"}</strong></div></div>
        {selectedNode ? <div className="explorer-inspector-body"><dl><div><dt>Type</dt><dd>{selectedNode.label === "Fact" ? "Evidence record" : selectedNode.label}</dd></div>{selectedNode.label === "Fact" ? <><div><dt>Claim</dt><dd>{readable(selectedNode.value)}</dd></div><div><dt>Source field</dt><dd><code>{selectedNode.source_field || "Captured product field"}</code></dd></div></> : <div><dt>Graph ID</dt><dd><code>{selectedNode.id}</code></dd></div>}<div><dt>Connected by</dt><dd>{edges.filter((edge) => edge.source === selectedNode.id || edge.target === selectedNode.id).map((edge) => readable(edge.type)).filter((value, index, all) => all.indexOf(value) === index).join(", ") || "Root node"}</dd></div></dl>{selected ? <button type="button" className="explorer-use-ask" onClick={() => onUseInAsk(selected)}><Send aria-hidden /> Use this product in Ask Meal Mapper</button> : null}</div> : null}
      </aside>
    </div>
    {catalogOpen ? <div className="explorer-modal-backdrop" role="presentation" onMouseDown={() => setCatalogOpen(false)}>
      <section className="explorer-catalog-modal" role="dialog" aria-modal="true" aria-labelledby="catalog-title" onMouseDown={(event) => event.stopPropagation()}>
        <header><div><span>Snapshot catalog</span><h2 id="catalog-title">{entityNoun(entityType, resultTotal)}</h2></div><button type="button" aria-label="Close catalog" onClick={() => setCatalogOpen(false)}><X aria-hidden /></button></header>
        <p>Choose an entry to inspect a representative product's real one-hop Neo4j neighborhood.</p>
        <div className="explorer-catalog-list">{catalogResults.map((product, index) => <button type="button" key={`${product.code}-${product.product}-${index}`} onClick={() => chooseCatalogProduct(product)}><span>{product.image_url ? <img src={product.image_url} alt="" /> : <Box aria-hidden />}</span><strong>{readable(product.product)}</strong><small>{product.brands.map(readable).join(", ") || "No linked product returned"}</small><ChevronRight aria-hidden /></button>)}</div>
        {catalogHasMore ? <button className="explorer-catalog-more" type="button" disabled={catalogLoading} onClick={() => void loadCatalog(true)}>{catalogLoading ? "Loading…" : `Load more ${entityType}s`}</button> : null}
      </section>
    </div> : null}
  </section>;
}
