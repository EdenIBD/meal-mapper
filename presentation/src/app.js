import "./styles.css";

import { Graph2DController } from "./graph-2d.js";
import { PresentationController } from "./presentation-controller.js";
import { SceneController } from "./scene-controller.js";

function supportsWebGL() {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext
      && (canvas.getContext("webgl2") || canvas.getContext("webgl")),
    );
  } catch {
    return false;
  }
}

async function loadSnapshot() {
  const response = await fetch("./data/foodgraph-demo-snapshot.json", {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error(`Snapshot unavailable (${response.status})`);
  return response.json();
}

async function boot() {
  let data;
  try {
    data = await loadSnapshot();
  } catch {
    document.documentElement.dataset.view = "static";
    const fallback = document.querySelector("#static-fallback");
    fallback.hidden = false;
    fallback.setAttribute("aria-hidden", "false");
    document.querySelector("#evidence-canvas").setAttribute("aria-hidden", "true");
    document.querySelector("#graph-2d").setAttribute("aria-hidden", "true");
    const notice = document.querySelector("#audience-notice");
    notice.textContent = "The validated data file could not be loaded. Continuing with the static evidence presentation.";
    notice.hidden = false;
    return;
  }

  let graph2d = null;
  try {
    graph2d = new Graph2DController(
      document.querySelector("#graph-2d"),
      data.graph,
      (label) => {
        const announcer = document.querySelector("#status-announcer");
        announcer.textContent = `Selected ${label}.`;
      },
    );
  } catch {
    graph2d = null;
  }

  let controller = null;
  let scene = null;
  const params = new URLSearchParams(location.search);
  const force2d = params.get("view") === "2d";
  const forceStatic = params.get("view") === "static";

  if (!force2d && !forceStatic && supportsWebGL()) {
    try {
      scene = new SceneController(
        document.querySelector("#evidence-canvas"),
        () => controller?.handleContextLoss(),
      );
    } catch {
      scene = null;
    }
  }

  controller = new PresentationController({ data, scene, graph2d });
  if (forceStatic) {
    controller.setView("static");
  } else if (force2d || !scene) {
    controller.setView(graph2d ? "2d" : "static", scene ? undefined : "3D rendering is unavailable. The evidence view is using the complete fallback.");
  }

  window.__foodgraphPresentation = Object.freeze({
    snapshotId: data.snapshot.id,
    getState: () => ({
      chapter: controller.currentChapter,
      view: controller.view,
      mode: controller.runtimeMode,
      scenario: controller.selectedScenario,
      reducedMotion: controller.reducedMotion,
    }),
    goTo: (chapter) => controller.goTo(chapter, { behavior: "auto" }),
    setView: (view) => controller.setView(view),
    openPanel: (tab) => controller.openPanel(tab),
  });
}

boot();
