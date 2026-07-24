import cytoscape from "cytoscape";

const TYPE_COLORS = {
  Product: "#ffb000",
  Fact: "#d86135",
  Source: "#b58a45",
  Time: "#9dba84",
  Recipe: "#6387a2",
  Ingredient: "#6d8ba2",
  Question: "#656d66",
  Query: "#656d66",
  Tool: "#6f9463",
  Certificate: "#6f9463",
};

const TYPE_SHAPES = {
  Product: "ellipse",
  Fact: "hexagon",
  Source: "rectangle",
  Time: "diamond",
  Recipe: "octagon",
  Ingredient: "round-rectangle",
  Question: "round-rectangle",
  Query: "tag",
  Tool: "round-tag",
  Certificate: "vee",
};

export class Graph2DController {
  constructor(container, graph, onSelect) {
    this.container = container;
    this.onSelect = onSelect;
    this.currentChapter = 0;
    this.cy = cytoscape({
      container,
      elements: [...graph.nodes, ...graph.edges],
      layout: {
        name: "preset",
        fit: false,
      },
      minZoom: 0.24,
      maxZoom: 1.8,
      boxSelectionEnabled: false,
      autoungrabify: true,
      style: [
        {
          selector: "node",
          style: {
            "background-color": (element) => TYPE_COLORS[element.data("type")] ?? "#78847e",
            "background-opacity": 0.12,
            "border-color": (element) => TYPE_COLORS[element.data("type")] ?? "#78847e",
            "border-width": 2,
            color: "#171915",
            "font-family": "IBM Plex Mono, ui-monospace, monospace",
            "font-size": 11,
            "font-weight": 500,
            label: "data(label)",
            shape: (element) => TYPE_SHAPES[element.data("type")] ?? "ellipse",
            "text-background-color": "#f1eee6",
            "text-background-opacity": 0.92,
            "text-background-padding": 4,
            "text-halign": "center",
            "text-margin-y": 44,
            "text-max-width": 140,
            "text-wrap": "wrap",
            height: 58,
            opacity: 0.25,
            width: 58,
          },
        },
        {
          selector: "node[type = \"Product\"]",
          style: { height: 76, width: 76 },
        },
        {
          selector: "node.is-context",
          style: { opacity: 0.2 },
        },
        {
          selector: "node.is-visible",
          style: { opacity: 0.88 },
        },
        {
          selector: "node.is-selected",
          style: {
            "background-opacity": 0.28,
            "border-width": 4,
            opacity: 1,
            "overlay-color": "#ffb000",
            "overlay-opacity": 0.06,
            "overlay-padding": 8,
          },
        },
        {
          selector: "edge",
          style: {
            "curve-style": "straight",
            "line-color": "#9fa69e",
            "line-style": "dashed",
            opacity: 0.18,
            "target-arrow-color": "#9fa69e",
            "target-arrow-shape": "triangle",
            width: 1,
          },
        },
        {
          selector: "edge.is-path",
          style: {
            "line-color": "#ffb000",
            "line-style": "solid",
            opacity: 0.9,
            "target-arrow-color": "#ffb000",
            width: 3,
          },
        },
        {
          selector: "edge.is-secondary",
          style: {
            "line-color": "#6f9463",
            "line-style": "solid",
            opacity: 0.48,
            "target-arrow-color": "#6f9463",
            width: 2,
          },
        },
      ],
    });

    this.cy.on("tap", "node", (event) => {
      const node = event.target;
      this.cy.nodes().removeClass("is-selected");
      node.addClass("is-selected");
      this.onSelect?.(`${node.data("type")}: ${node.data("label")}`);
    });
    this.applyChapter(0);
  }

  applyChapter(chapter) {
    this.currentChapter = chapter;
    const chapterStates = [
      {
        types: ["Product", "Fact", "Source", "Time"],
        path: "#e-product-fact, #e-fact-source, #e-source-time",
      },
      {
        types: ["Question", "Product", "Fact"],
        path: "#e-question-product, #e-product-fact",
      },
      {
        types: ["Product", "Fact", "Source", "Time"],
        path: "#e-product-fact, #e-fact-source, #e-source-time",
      },
      {
        types: ["Question", "Product", "Fact", "Source", "Time"],
        path: "#e-question-product, #e-product-fact, #e-fact-source, #e-source-time",
      },
      {
        types: ["Product", "Fact", "Source", "Time", "Query", "Tool"],
        path: "#e-product-fact, #e-fact-source, #e-source-time",
        secondary: "#e-query-tool",
      },
      {
        types: ["Product", "Fact", "Source", "Time", "Query", "Tool", "Certificate"],
        path: "#e-product-fact, #e-fact-source, #e-source-time",
        secondary: "#e-query-tool, #e-tool-cert",
      },
      {
        types: ["Recipe", "Ingredient", "Product", "Fact", "Source", "Time"],
        path: "#e-product-fact, #e-fact-source, #e-source-time",
        secondary: "#e-recipe-ingredient, #e-ingredient-product",
      },
      {
        types: ["Product", "Fact", "Source", "Time", "Certificate"],
        path: "#e-product-fact, #e-fact-source, #e-source-time",
        secondary: "#e-tool-cert",
      },
      {
        types: ["Question", "Query", "Tool", "Product", "Fact", "Source", "Time"],
        path: "#e-question-product, #e-product-fact, #e-fact-source, #e-source-time",
        secondary: "#e-query-tool",
      },
      {
        types: ["Question", "Product", "Fact", "Source", "Time", "Certificate"],
        path: "#e-question-product, #e-product-fact, #e-fact-source, #e-source-time",
        secondary: "#e-tool-cert",
      },
    ];
    const state = chapterStates[chapter] ?? chapterStates[0];
    const visibleTypes = new Set(state.types);

    this.cy.batch(() => {
      this.cy.nodes().removeClass("is-visible is-context");
      this.cy.nodes().forEach((node) => {
        const isCatalogContext = ["product_yogurt", "product_corn", "product_nutella"].includes(node.id())
          && chapter !== 3;
        node.addClass(visibleTypes.has(node.data("type")) && !isCatalogContext ? "is-visible" : "is-context");
      });
      this.cy.edges().removeClass("is-path is-secondary");
      this.cy.$(state.path).addClass("is-path");
      if (state.secondary) this.cy.$(state.secondary).addClass("is-secondary");
    });
    this.fit();
  }

  highlightScenario(id) {
    const selectedId = id === "source" ? "source_off" : id === "time" ? "time_capture" : "fact_milk";
    this.cy.nodes().removeClass("is-selected");
    this.cy.$(`#${selectedId}`).addClass("is-selected");
    if (this.container.offsetParent !== null) {
      this.cy.animate({
        center: { eles: this.cy.$(`#${selectedId}`) },
        duration: 260,
        easing: "ease-out-cubic",
      });
    }
  }

  fit() {
    if (this.container.offsetParent === null) return;
    requestAnimationFrame(() => {
      this.cy.resize();
      const visible = this.cy.nodes(".is-visible").union(this.cy.edges(".is-path, .is-secondary"));
      const visibleNodes = this.cy.nodes(".is-visible");
      const compact = this.container.clientWidth < 600;
      this.cy.batch(() => {
        this.cy.nodes().forEach((node) => {
          if (!node.scratch("desktopPosition")) {
            node.scratch("desktopPosition", { ...node.position() });
          }
        });
        if (compact) {
          visibleNodes.forEach((node, index) => {
            node.position({
              x: (index % 4) * 90,
              y: Math.floor(index / 4) * 82,
            });
          });
        } else {
          this.cy.nodes().forEach((node) => node.position(node.scratch("desktopPosition")));
        }
      });
      this.cy.style()
        .selector("node")
        .style({
          "font-size": compact ? 7.5 : 11,
          "text-margin-y": compact ? 30 : 44,
          "text-max-width": compact ? 72 : 140,
        })
        .selector("node.is-context")
        .style({ opacity: compact ? 0 : 0.2 })
        .update();
      this.cy.fit(visible.length ? visible : this.cy.elements(), compact ? 34 : 110);
      if (compact) this.cy.panBy({ x: 0, y: -this.container.clientHeight * 0.15 });
    });
  }

  destroy() {
    this.cy.destroy();
  }
}
