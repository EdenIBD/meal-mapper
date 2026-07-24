import { useMemo } from "react";
import type { RecipeComposeResponse, RecipeGraphNode } from "../types";

const WIDTH = 1_000;
const NODE_WIDTH = 170;
const NODE_HEIGHT = 60;

type PositionedNode = RecipeGraphNode & { x: number; y: number };

function truncate(value: string, limit = 24) {
  return value.length <= limit ? value : `${value.slice(0, limit - 1)}…`;
}

function edgeLabel(value: string) {
  return value.replaceAll("_", " ").toLowerCase();
}

function nodeLabel(node: RecipeGraphNode) {
  return node.kind === "Allergen"
    ? node.label.replace(/^[a-z]{2}:/, "").replaceAll("-", " ")
    : node.label;
}

export function RecipeGraph({
  graph,
}: {
  graph: RecipeComposeResponse["graph"];
}) {
  const layout = useMemo(() => {
    const visible = graph.nodes.filter((node) => node.kind !== "RecipeStep");
    const recipe = visible.find((node) => node.kind === "Recipe");
    const slots = visible.filter((node) => node.kind === "IngredientSlot");
    const products = visible.filter((node) => node.kind === "Product");
    const allergens = visible.filter((node) => node.kind === "Allergen");
    const rows = Math.max(slots.length, products.length, allergens.length, 1);
    const height = Math.max(440, rows * 92 + 84);
    const positions = new Map<string, PositionedNode>();

    if (recipe) {
      positions.set(recipe.id, {
        ...recipe,
        x: 20,
        y: height / 2 - NODE_HEIGHT / 2,
      });
    }
    slots.forEach((node, index) => {
      positions.set(node.id, {
        ...node,
        x: 220,
        y: 42 + index * 92,
      });
    });
    products.forEach((node, index) => {
      positions.set(node.id, {
        ...node,
        x: 500,
        y: 42 + index * 92,
      });
    });
    allergens.forEach((node, index) => {
      const total = allergens.length * 92;
      positions.set(node.id, {
        ...node,
        x: 800,
        y: Math.max(42, (height - total) / 2 + index * 92),
      });
    });
    const edges = graph.edges
      .filter((edge) =>
        ["REQUIRES", "SELECTED_PRODUCT", "DECLARES_ALLERGEN"].includes(
          edge.type,
        ),
      )
      .flatMap((edge) => {
        const source = positions.get(edge.source);
        const target = positions.get(edge.target);
        return source && target ? [{ ...edge, source, target }] : [];
      });
    const labels = new Map(
      graph.nodes.map((node) => [node.id, nodeLabel(node)]),
    );
    return { height, nodes: [...positions.values()], edges, labels };
  }, [graph]);

  return (
    <section className="recipe-graph-panel" aria-labelledby="recipe-graph-title">
      <header>
        <div>
          <p>Knowledge graph</p>
          <h3 id="recipe-graph-title">Recipe and selected product subgraphs</h3>
        </div>
        <span>{layout.nodes.length} nodes · scroll horizontally for the complete path</span>
      </header>
      <div className="recipe-graph-scroll">
        <svg
          viewBox={`0 0 ${WIDTH} ${layout.height}`}
          role="img"
          aria-labelledby="recipe-graph-svg-title recipe-graph-description"
        >
          <title id="recipe-graph-svg-title">
            Recipe composition knowledge graph
          </title>
          <desc id="recipe-graph-description">
            The recipe requires ingredient slots, each slot selects one product,
            and product allergen declarations remain visible.
          </desc>
          <g className="recipe-graph-edges">
            {layout.edges.map((edge, index) => {
              const x1 = edge.source.x + NODE_WIDTH;
              const y1 = edge.source.y + NODE_HEIGHT / 2;
              const x2 = edge.target.x;
              const y2 = edge.target.y + NODE_HEIGHT / 2;
              const curve = Math.max(42, (x2 - x1) * 0.38);
              const path = `M ${x1} ${y1} C ${x1 + curve} ${y1}, ${x2 - curve} ${y2}, ${x2} ${y2}`;
              return (
                <g key={`${edge.source.id}-${edge.type}-${edge.target.id}`}>
                  <path d={path} />
                  {layout.edges.findIndex((item) => item.type === edge.type) === index ? (
                    <text x={(x1 + x2) / 2} y={(y1 + y2) / 2 - 10}>
                      {edgeLabel(edge.type)}
                    </text>
                  ) : null}
                </g>
              );
            })}
          </g>
          <g className="recipe-graph-nodes">
            {layout.nodes.map((node) => (
              <g
                key={node.id}
                transform={`translate(${node.x} ${node.y})`}
                data-kind={node.kind}
              >
                <rect width={NODE_WIDTH} height={NODE_HEIGHT} rx="10" />
                <text className="recipe-graph-node-label" x="14" y="25">
                  {truncate(nodeLabel(node), 20)}
                </text>
                <text className="recipe-graph-node-meta" x="14" y="44">
                  {truncate(node.meta || node.kind, 22)}
                </text>
              </g>
            ))}
          </g>
        </svg>
      </div>
      <div className="recipe-graph-legend" aria-label="Graph legend">
        {["Recipe", "IngredientSlot", "Product", "Allergen"].map((kind) => (
          <span key={kind} data-kind={kind}>
            <i aria-hidden />
            {kind === "IngredientSlot" ? "Ingredient slot" : kind}
          </span>
        ))}
      </div>
      <details className="recipe-graph-text">
        <summary>Read graph as text</summary>
        <ul>
          {graph.edges.map((edge) => (
            <li key={`${edge.source}-${edge.type}-${edge.target}`}>
              <strong>{layout.labels.get(edge.source) || edge.source}</strong>{" "}
              {edgeLabel(edge.type)}{" "}
              <strong>{layout.labels.get(edge.target) || edge.target}</strong>
            </li>
          ))}
        </ul>
      </details>
    </section>
  );
}
