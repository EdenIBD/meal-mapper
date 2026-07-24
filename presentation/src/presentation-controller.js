import { gsap } from "gsap";

const NOTES = [
  {
    title: "Opening",
    cue: "Let the camera enter the kitchen atrium. At “prove”, follow the saffron thread into the Observatory.",
  },
  {
    title: "The trust gap",
    cue: "We are inside the claim now. Point to the three broken spans: field, source and capture time.",
  },
  {
    title: "The evidence model",
    cue: "Move through the four portals in order: product, exact fact, source, capture time.",
  },
  {
    title: "Grounded discovery",
    cue: "In the pantry, activate each reviewed question. The selected package stays connected to its evidence.",
  },
  {
    title: "Safe Text2Cypher",
    cue: "Follow the query along the floor. It crosses four gates before the tool-room door opens.",
  },
  {
    title: "The evidence agent",
    cue: "The token moves through retrieve, validate and certify. Open the recorded Trace with T.",
  },
  {
    title: "Recipe intelligence",
    cue: "At the recipe bench, separate explicit ingredient evidence from mapped or inferred links.",
  },
  {
    title: "Local-first control",
    cue: "The remote window goes dark; the local archive and reviewed snapshot stay lit.",
  },
  {
    title: "Voice-ready",
    cue: "The waveform enters the same aperture and the same gates. Voice changes the surface, not the source of truth.",
  },
  {
    title: "Closing",
    cue: "End at the proof table. The atrium is visible in the distance, but this is a new room and a resolved composition.",
  },
];

const STATIC_FALLBACKS = {
  0: {
    src: "./fallback/chapter-01.png",
    alt: "Product connected to Fact, Source and Time in an evidence path",
    caption: "Opening: one answer becomes inspectable through Product → Fact → Source → Time.",
  },
  1: {
    src: "./fallback/chapter-02.png",
    alt: "An unsupported answer separated from its field, source and capture time",
    caption: "Trust gap: an answer without field, source and capture time remains an unsupported claim.",
  },
  2: {
    src: "./fallback/chapter-03.png",
    alt: "Four connected evidence layers: Product, Fact, Source and Time",
    caption: "Evidence chamber: Product → Fact → Source → Time.",
  },
  3: {
    src: "./fallback/chapter-04.png",
    alt: "Poulain selected from a deterministic product set and connected to its evidence",
    caption: "Static discovery path: question → Poulain → fact → source → time.",
  },
  4: {
    src: "./fallback/chapter-05.png",
    alt: "A bounded read-only query connected to the evidence path",
    caption: "Query passage: generated → validated → read-only → bounded.",
  },
  5: {
    src: "./fallback/chapter-06.png",
    alt: "A validated query route ending in an evidence certificate",
    caption: "Tool room: resolve → validate → retrieve → certify.",
  },
  6: {
    src: "./fallback/chapter-07.png",
    alt: "Recipe connected through an ingredient slot to Poulain and its evidence",
    caption: "Static recipe path: recipe → ingredient → product → fact → source → time.",
  },
  7: {
    src: "./fallback/chapter-08.png",
    alt: "A local validated snapshot preserving its complete evidence path",
    caption: "Local archive: the committed snapshot remains available without the network.",
  },
  8: {
    src: "./fallback/chapter-09.png",
    alt: "A spoken question entering the same deterministic evidence path as text",
    caption: "Listening alcove: voice → reviewed intent → grounded query → evidence.",
  },
  9: {
    src: "./fallback/chapter-10.png",
    alt: "A completed evidence path presented as an inspectable proof",
    caption: "Proof table: answer → query → source → capture time.",
  },
};

function isTypingTarget(target) {
  return target instanceof HTMLElement
    && (target.matches("input, textarea, select") || target.isContentEditable);
}

function handlesOwnNavigation(target) {
  return target instanceof HTMLElement
    && Boolean(target.closest("button, a, input, textarea, select, pre, [role='tab'], [contenteditable='true']"));
}

export class PresentationController {
  constructor({ data, scene, graph2d }) {
    this.data = data;
    this.scene = scene;
    this.graph2d = graph2d;
    this.chapters = [...document.querySelectorAll(".chapter")];
    this.currentChapter = 0;
    this.selectedScenario = "milk";
    this.view = scene ? "3d" : graph2d ? "2d" : "static";
    this.runtimeMode = "snapshot";
    this.reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.transitionToken = 0;
    this.transitionTimeline = null;
    this.panelOpener = null;
    this.panelTween = null;
    this.notesOpener = null;
    this.helpOpener = null;
    this.voiceTimeline = null;
    this.noticeTimer = 0;
    this.touchStart = null;
    this.ratios = new Map();
    this.journeyAnchors = [];
    this.journeyScrollRaf = 0;
    this.eventController = new AbortController();

    this.elements = {
      announcer: document.querySelector("#status-announcer"),
      notice: document.querySelector("#audience-notice"),
      progress: document.querySelector("#rail-progress"),
      counter: document.querySelector("#chapter-counter"),
      railButtons: [...document.querySelectorAll("[data-go]")],
      modeButton: document.querySelector("#mode-button"),
      modeLabel: document.querySelector("#mode-label"),
      modeDescription: document.querySelector("#mode-description"),
      viewButton: document.querySelector("#view-button"),
      motionButton: document.querySelector("#motion-button"),
      inspector: document.querySelector("#evidence-inspector"),
      inspectorClose: document.querySelector("#inspector-close"),
      notes: document.querySelector("#presenter-notes"),
      notesButton: document.querySelector("#notes-button"),
      help: document.querySelector("#shortcut-help"),
      helpButton: document.querySelector("#help-button"),
      staticImage: document.querySelector("#static-fallback img"),
      staticCaption: document.querySelector("#static-fallback figcaption"),
      voiceReplayButton: document.querySelector("#voice-replay-button"),
      voiceTextForm: document.querySelector("#voice-text-form"),
      voiceTextInput: document.querySelector("#voice-text-input"),
      voiceTranscript: document.querySelector("#voice-transcript"),
      voiceStatus: document.querySelector("#voice-demo-status"),
      voiceSteps: [...document.querySelectorAll("#voice-demo-steps li")],
      tabs: [...document.querySelectorAll('[role="tab"]')],
      tabPanels: [...document.querySelectorAll('[role="tabpanel"]')],
    };

    document.documentElement.dataset.view = this.view;
    document.documentElement.dataset.motion = this.reducedMotion ? "reduced" : "full";
    this.scene?.setReducedMotion(this.reducedMotion);
    this.bindEvents();
    this.observeChapters();
    this.bindJourneyScroll();
    this.updateScenario("milk", false);
    this.updateViewControl();
    this.updateViewAccessibility();
    this.updateMotionControl();

    const hashIndex = this.chapters.findIndex((chapter) => `#${chapter.id}` === location.hash);
    if (hashIndex > 0) {
      requestAnimationFrame(() => this.goTo(hashIndex, { behavior: "auto" }));
    } else {
      this.transitionTo(0, true);
    }
  }

  bindEvents() {
    const { signal } = this.eventController;
    const on = (target, type, listener, options = {}) => {
      target.addEventListener(type, listener, { ...options, signal });
    };

    on(document.querySelector("#previous-button"), "click", () => this.goTo(this.currentChapter - 1));
    on(document.querySelector("#next-button"), "click", () => this.goTo(this.currentChapter + 1));
    on(document.querySelector("#evidence-button"), "click", (event) => this.openPanel("evidence", event.currentTarget));
    on(document.querySelector("#fullscreen-button"), "click", () => this.toggleFullscreen());
    on(document.querySelector("#notes-close"), "click", () => this.closeNotes());
    on(document.querySelector("#help-close"), "click", () => this.closeHelp());
    on(this.elements.inspectorClose, "click", () => this.closePanel());
    on(this.elements.notesButton, "click", (event) => this.toggleNotes(event.currentTarget));
    on(this.elements.helpButton, "click", (event) => this.toggleHelp(event.currentTarget));
    on(this.elements.modeButton, "click", () => this.toggleRuntimeMode());
    on(this.elements.viewButton, "click", () => this.setView(this.view === "3d" ? "2d" : "3d"));
    on(this.elements.motionButton, "click", () => this.toggleMotion());
    on(this.elements.voiceReplayButton, "click", () => this.replayRecordedVoiceDemo());
    on(this.elements.voiceTextForm, "submit", (event) => {
      event.preventDefault();
      const question = this.elements.voiceTextInput.value.trim();
      if (!question) {
        this.elements.voiceTextInput.focus();
        this.announce("Enter a question for the text fallback.");
        return;
      }
      this.elements.voiceTranscript.textContent = `“${question}”`;
      const scenario = this.findVoiceScenario(question);
      if (!scenario) {
        this.voiceTimeline?.kill();
        this.elements.voiceSteps.forEach((step) => step.classList.remove("is-active", "is-complete"));
        this.elements.voiceStatus.textContent = "Question outside the reviewed demo set · no query generated";
        this.announce("This question is outside the reviewed deterministic demo set. No query was generated.");
        return;
      }
      this.updateScenario(scenario.id, false);
      this.replayVoiceDemo();
    });

    this.elements.railButtons.forEach((button) => {
      on(button, "click", () => this.goTo(Number(button.dataset.go), { focus: true }));
    });
    document.querySelectorAll("[data-scenario]").forEach((button) => {
      on(button, "click", () => this.updateScenario(button.dataset.scenario, true));
    });
    document.querySelectorAll("[data-open-panel]").forEach((button) => {
      on(button, "click", (event) => this.openPanel(button.dataset.openPanel, event.currentTarget));
    });

    this.elements.tabs.forEach((tab) => {
      on(tab, "click", () => this.setTab(tab.id.replace("tab-", ""), true));
      on(tab, "keydown", (event) => this.handleTabKey(event));
    });

    on(document, "keydown", this.handleKeydown);
    on(thisStory(), "touchstart", this.handleTouchStart, { passive: true });
    on(thisStory(), "touchend", this.handleTouchEnd, { passive: true });
  }

  observeChapters() {
    this.observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => this.ratios.set(entry.target, entry.intersectionRatio));
      const [mostVisible] = [...this.ratios.entries()].sort((a, b) => b[1] - a[1]);
      if (!mostVisible || mostVisible[1] < 0.3) return;
      const index = Number(mostVisible[0].dataset.chapter);
      if (index !== this.currentChapter) this.transitionTo(index);
    }, {
      rootMargin: "-22% 0px -22% 0px",
      threshold: [0, 0.24, 0.3, 0.34],
    });
    this.chapters.forEach((chapter) => this.observer.observe(chapter));
  }

  bindJourneyScroll() {
    if (!this.scene) return;
    this.measureJourneyAnchors();
    const { signal } = this.eventController;
    window.addEventListener("scroll", this.handleJourneyScroll, { passive: true, signal });
    window.addEventListener("resize", this.handleJourneyResize, { passive: true, signal });
    document.fonts?.ready.then(() => {
      this.measureJourneyAnchors();
      this.updateJourneyFromScroll();
    });
    requestAnimationFrame(() => this.updateJourneyFromScroll());
  }

  measureJourneyAnchors() {
    this.journeyAnchors = this.chapters.map((chapter) => chapter.offsetTop);
  }

  handleJourneyResize = () => {
    this.measureJourneyAnchors();
    this.handleJourneyScroll();
  };

  handleJourneyScroll = () => {
    if (this.journeyScrollRaf) return;
    this.journeyScrollRaf = requestAnimationFrame(() => {
      this.journeyScrollRaf = 0;
      this.updateJourneyFromScroll();
    });
  };

  updateJourneyFromScroll() {
    if (!this.scene || this.view !== "3d" || this.reducedMotion || this.journeyAnchors.length < 2) return;
    const scrollPosition = window.scrollY;
    const lastIndex = this.journeyAnchors.length - 1;
    let segment = lastIndex - 1;

    for (let index = 0; index < lastIndex; index += 1) {
      if (scrollPosition < this.journeyAnchors[index + 1]) {
        segment = index;
        break;
      }
    }

    const start = this.journeyAnchors[segment];
    const end = this.journeyAnchors[segment + 1];
    const local = Math.max(0, Math.min(1, (scrollPosition - start) / Math.max(end - start, 1)));
    this.updateJourneyCopyState(segment, local);
    this.scene.setJourneyProgress((segment + local) / lastIndex, true);
  }

  updateJourneyCopyState(segment, local) {
    const departing = 1 - Math.max(0, Math.min(1, (local - 0.54) / 0.2));
    const arriving = Math.max(0, Math.min(1, (local - 0.78) / 0.2));
    this.chapters.forEach((chapter, index) => {
      const panel = chapter.querySelector(".chapter-panel");
      if (!panel) return;
      const opacity = index === segment
        ? departing
        : index === segment + 1
          ? arriving
          : 0;
      panel.style.opacity = String(Math.max(0, opacity));
      panel.style.translate = index === segment
        ? `0 ${Math.round((1 - departing) * -34)}px`
        : index === segment + 1
          ? `0 ${Math.round((1 - arriving) * 34)}px`
          : "0 0";
      panel.style.clipPath = index === segment
        ? `inset(0 0 ${Math.round((1 - departing) * 18)}% 0)`
        : index === segment + 1
          ? `inset(${Math.round((1 - arriving) * 18)}% 0 0 0)`
          : "inset(0)";
    });
  }

  transitionTo(index, immediate = false) {
    const bounded = Math.max(0, Math.min(index, this.chapters.length - 1));
    const token = ++this.transitionToken;
    this.currentChapter = bounded;
    document.documentElement.dataset.presentationState = immediate ? "stable" : "transitioning";
    this.transitionTimeline?.kill();

    this.chapters.forEach((chapter, chapterIndex) => {
      chapter.classList.toggle("is-active", chapterIndex === bounded);
    });
    this.elements.railButtons.forEach((button, buttonIndex) => {
      if (buttonIndex === bounded) {
        button.setAttribute("aria-current", "step");
      } else {
        button.removeAttribute("aria-current");
      }
    });

    const progress = ((bounded + 1) / this.chapters.length) * 100;
    this.elements.progress.style.width = `${progress}%`;
    this.elements.counter.textContent = `${String(bounded + 1).padStart(2, "0")} / ${this.chapters.length}`;
    history.replaceState(null, "", `#${this.chapters[bounded].id}`);
    document.title = `FoodGraph — ${NOTES[bounded].title}`;
    this.updateNotes();
    this.updateStaticFallback(bounded);

    const panel = this.chapters[bounded].querySelector(".chapter-panel");
    const duration = immediate || this.reducedMotion ? 0 : 0.44;
    this.transitionTimeline = gsap.timeline({
      defaults: { duration, ease: "power2.out", overwrite: "auto" },
    });
    this.transitionTimeline.fromTo(panel, { y: 20 }, { y: 0 }, 0);
    if (immediate || this.reducedMotion || this.view !== "3d") {
      this.chapters.forEach((chapter, chapterIndex) => {
        const chapterPanel = chapter.querySelector(".chapter-panel");
        if (chapterPanel) {
          chapterPanel.style.opacity = chapterIndex === bounded ? "1" : "0.08";
          chapterPanel.style.translate = "0 0";
          chapterPanel.style.clipPath = "inset(0)";
        }
      });
      if (this.view === "3d") this.scene?.applyChapter(bounded, true);
    } else {
      this.updateJourneyFromScroll();
    }
    this.graph2d?.applyChapter(bounded);

    this.announce(`Chapter ${bounded + 1} of ${this.chapters.length}: ${NOTES[bounded].title}.`);
    window.setTimeout(() => {
      if (token === this.transitionToken) document.documentElement.dataset.presentationState = "stable";
    }, duration * 1000 + 40);
  }

  goTo(index, options = {}) {
    const bounded = Math.max(0, Math.min(index, this.chapters.length - 1));
    const behavior = options.behavior ?? (this.reducedMotion ? "auto" : "smooth");
    this.chapters[bounded].scrollIntoView({ behavior, block: "start" });
    this.transitionTo(bounded, behavior === "auto");
    if (options.focus) this.chapters[bounded].focus({ preventScroll: true });
  }

  updateScenario(id, announce = true) {
    const scenario = this.data.questions.find((question) => question.id === id) ?? this.data.questions[0];
    const fact = this.data.product.facts.find((item) => item.id === scenario.factId) ?? this.data.product.facts[0];
    this.selectedScenario = scenario.id;
    document.querySelectorAll("[data-scenario]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.scenario === scenario.id));
    });

    setText("inspector-question", scenario.text);
    setText("inspector-answer", `${scenario.answer.text} ${scenario.answer.boundary}`);
    setText("evidence-product", `${this.data.product.name} · ${this.data.product.code}`);
    setText("evidence-fact", `${fact.field} = ${fact.value}`);
    setText("evidence-source", `${this.data.source.name} · crowdsourced`);
    setText("evidence-time", this.data.snapshot.capturedAt);
    setText("evidence-snapshot", this.data.snapshot.id);
    setText("evidence-status", scenario.answer.confidenceType);
    setText("evidence-field", fact.field);
    setText("evidence-hash", `${this.data.snapshot.fixtureSha256.slice(0, 12)}…`);
    setText("inspector-query", scenario.generatedCypher);
    setText("chapter-query", scenario.generatedCypher);
    setText("certificate-trace", scenario.certificate.traceId);
    setText("certificate-snapshot", scenario.certificate.snapshotId);

    const validation = document.querySelector("#inspector-validation");
    validation.replaceChildren(...scenario.validation.map((label) => makeListItem(label)));
    const trace = document.querySelector("#inspector-trace");
    trace.replaceChildren(...scenario.trace.map((label, index) => {
      const item = makeListItem();
      item.dataset.step = String(index + 1).padStart(2, "0");
      const name = document.createElement("span");
      name.textContent = label;
      const status = document.createElement("small");
      status.textContent = "complete";
      item.append(name, status);
      return item;
    }));

    this.scene?.highlightScenario(scenario.id);
    this.graph2d?.highlightScenario(scenario.id);
    if (announce) this.announce(`${scenario.text} ${scenario.answer.text}`);
  }

  openPanel(tab = "evidence", opener = document.activeElement) {
    const overlayOpener = !this.elements.notes.hidden
      ? this.notesOpener
      : !this.elements.help.hidden
        ? this.helpOpener
        : null;
    const resolvedOpener = opener instanceof HTMLElement && opener.closest(".presenter-notes, .shortcut-help")
      ? overlayOpener
      : opener;
    this.closeNotes(false);
    this.closeHelp(false);
    this.panelOpener = resolvedOpener instanceof HTMLElement ? resolvedOpener : null;
    const inspector = this.elements.inspector;
    this.panelTween?.kill();
    gsap.killTweensOf(inspector);
    inspector.hidden = false;
    inspector.inert = false;
    this.setTab(tab, false);
    const duration = this.reducedMotion ? 0 : 0.22;
    this.panelTween = gsap.fromTo(inspector, { autoAlpha: 0, x: 28 }, {
      autoAlpha: 1,
      x: 0,
      duration,
      ease: "power2.out",
      onComplete: () => {
        this.panelTween = null;
        document.querySelector(`#tab-${tab}`)?.focus();
      },
    });
  }

  closePanel(restoreFocus = true, immediate = false) {
    if (this.elements.inspector.hidden) return false;
    const inspector = this.elements.inspector;
    this.panelTween?.kill();
    gsap.killTweensOf(inspector);
    const finish = () => {
      inspector.hidden = true;
      inspector.inert = true;
      gsap.set(inspector, { clearProps: "opacity,visibility,transform" });
      if (restoreFocus) this.panelOpener?.focus?.();
      this.panelTween = null;
    };
    if (immediate || this.reducedMotion) {
      finish();
      return true;
    }
    const duration = this.reducedMotion ? 0 : 0.18;
    this.panelTween = gsap.to(inspector, {
      autoAlpha: 0,
      x: 28,
      duration,
      ease: "power1.out",
      onComplete: finish,
    });
    return true;
  }

  setTab(name, focus) {
    this.elements.tabs.forEach((tab) => {
      const selected = tab.id === `tab-${name}`;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
      if (selected && focus) tab.focus();
    });
    this.elements.tabPanels.forEach((panel) => {
      panel.hidden = panel.id !== `panel-${name}`;
    });
  }

  handleTabKey(event) {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    event.stopPropagation();
    const current = this.elements.tabs.indexOf(event.currentTarget);
    const next = event.key === "Home"
      ? 0
      : event.key === "End"
        ? this.elements.tabs.length - 1
        : (current + (event.key === "ArrowRight" ? 1 : -1) + this.elements.tabs.length) % this.elements.tabs.length;
    this.setTab(this.elements.tabs[next].id.replace("tab-", ""), true);
  }

  toggleMotion() {
    this.reducedMotion = !this.reducedMotion;
    document.documentElement.dataset.motion = this.reducedMotion ? "reduced" : "full";
    this.scene?.setReducedMotion(this.reducedMotion);
    if (!this.reducedMotion) this.updateJourneyFromScroll();
    this.updateMotionControl();
    this.announce(this.reducedMotion ? "Reduced motion is active." : "Full presentation motion is active.");
  }

  updateMotionControl() {
    this.elements.motionButton.setAttribute("aria-pressed", String(this.reducedMotion));
    this.elements.motionButton.textContent = this.reducedMotion ? "Motion reduced" : "Motion";
  }

  async setView(nextView, message) {
    let resolved = nextView;
    if (nextView === "3d" && !this.scene) {
      resolved = this.graph2d ? "2d" : "static";
      message = "The cinematic scene is unavailable. The evidence view remains in fallback mode.";
    }
    if (nextView === "2d" && !this.graph2d) resolved = "static";
    this.view = resolved;
    document.documentElement.dataset.view = resolved;
    document.querySelector("#static-fallback").hidden = resolved !== "static";
    this.updateViewAccessibility();
    if (resolved !== "3d") {
      this.chapters.forEach((chapter, chapterIndex) => {
        const panel = chapter.querySelector(".chapter-panel");
        if (panel) panel.style.opacity = chapterIndex === this.currentChapter ? "1" : "0.08";
      });
    }
    if (resolved === "2d") this.graph2d?.fit();
    if (resolved === "3d") {
      this.measureJourneyAnchors();
      if (this.reducedMotion) {
        this.scene?.resetCurrent();
      } else {
        this.updateJourneyFromScroll();
      }
    }
    this.updateViewControl();
    this.updateNotes();
    const viewName = resolved === "3d" ? "cinematic evidence view" : resolved === "2d" ? "2D evidence view" : "static evidence view";
    this.announce(message ?? `${viewName} active.`);
    if (message) this.showNotice(message);
  }

  updateViewControl() {
    this.elements.viewButton.textContent = this.view === "3d" ? "SCENE" : this.view.toUpperCase();
    this.elements.viewButton.setAttribute(
      "aria-label",
      this.view === "3d" ? "Switch to two-dimensional fallback" : "Return to cinematic scene",
    );
  }

  updateViewAccessibility() {
    const canvas = document.querySelector("#evidence-canvas");
    const plates = document.querySelector("#scene-plates");
    const graph = document.querySelector("#graph-2d");
    const fallback = document.querySelector("#static-fallback");
    canvas.setAttribute("aria-hidden", String(this.view !== "3d"));
    plates.setAttribute("aria-hidden", "true");
    graph.setAttribute("aria-hidden", String(this.view !== "2d"));
    fallback.setAttribute("aria-hidden", String(this.view !== "static"));
  }

  updateStaticFallback(chapter) {
    const fallback = STATIC_FALLBACKS[chapter] ?? STATIC_FALLBACKS[0];
    this.elements.staticImage.src = fallback.src;
    this.elements.staticImage.alt = fallback.alt;
    this.elements.staticCaption.textContent = fallback.caption;
  }

  async toggleRuntimeMode() {
    if (this.runtimeMode === "live") {
      this.setSnapshotMode();
      return;
    }
    this.runtimeMode = "checking";
    this.elements.modeLabel.textContent = "CHECKING LOCAL DATABASE";
    this.elements.modeButton.setAttribute("aria-label", "Runtime mode: checking local FoodGraph database.");
    this.elements.modeButton.disabled = true;
    this.elements.modeDescription.textContent = "Checking for a controlled local FoodGraph backend.";

    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 1200);
    try {
      const response = await fetch("/api/meta", {
        headers: { Accept: "application/json" },
        signal: controller.signal,
      });
      if (!response.ok) throw new Error("Local backend unavailable");
      const payload = await response.json();
      if (payload.database !== "foodgraph") throw new Error("Unexpected database");
      if (payload.fixture?.snapshot_id !== this.data.snapshot.id) throw new Error("Unexpected snapshot");
      if (payload.fixture?.sha256 !== this.data.snapshot.fixtureSha256) throw new Error("Unexpected fixture");
      this.runtimeMode = "live";
      this.elements.modeLabel.textContent = "LOCAL LIVE DATABASE";
      this.elements.modeButton.setAttribute("aria-label", "Runtime mode: local live FoodGraph database. Return to validated snapshot.");
      this.elements.modeDescription.textContent = "Controlled local backend detected. The presentation remains read-only.";
      this.announce("Local Live Database mode active.");
    } catch {
      this.setSnapshotMode();
      this.showNotice("Local database unavailable. Continuing with the validated snapshot.");
    } finally {
      window.clearTimeout(timeout);
      this.elements.modeButton.disabled = false;
      this.updateNotes();
    }
  }

  setSnapshotMode() {
    this.runtimeMode = "snapshot";
    this.elements.modeLabel.textContent = "VALIDATED SNAPSHOT";
    this.elements.modeButton.setAttribute("aria-label", "Runtime mode: validated snapshot. Check local live database.");
    this.elements.modeDescription.textContent = "Guaranteed Demo Mode. Uses the committed snapshot and does not require Neo4j or network access.";
    this.updateNotes();
    this.announce("Guaranteed Demo Mode active. Validated snapshot.");
  }

  async toggleFullscreen() {
    try {
      if (document.fullscreenElement) {
        await document.exitFullscreen();
      } else {
        await document.documentElement.requestFullscreen();
      }
    } catch {
      this.showNotice("Fullscreen could not be opened. The presentation remains available in the current window.");
    }
  }

  toggleNotes(opener) {
    if (this.elements.notes.hidden) {
      const resolvedOpener = opener instanceof HTMLElement && opener.closest(".inspector")
        ? this.panelOpener
        : opener instanceof HTMLElement && opener.closest(".shortcut-help")
          ? this.helpOpener
          : opener;
      this.closePanel(false, true);
      this.closeHelp(false);
      this.notesOpener = resolvedOpener instanceof HTMLElement ? resolvedOpener : null;
      this.elements.notes.hidden = false;
      this.elements.notes.inert = false;
      this.elements.notesButton.setAttribute("aria-expanded", "true");
      this.updateNotes();
      document.querySelector("#notes-close").focus();
    } else {
      this.closeNotes();
    }
  }

  closeNotes(restoreFocus = true) {
    if (this.elements.notes.hidden) return false;
    this.elements.notes.hidden = true;
    this.elements.notes.inert = true;
    this.elements.notesButton.setAttribute("aria-expanded", "false");
    if (restoreFocus) this.notesOpener?.focus?.();
    this.notesOpener = null;
    return true;
  }

  toggleHelp(opener) {
    if (this.elements.help.hidden) {
      const resolvedOpener = opener instanceof HTMLElement && opener.closest(".inspector")
        ? this.panelOpener
        : opener instanceof HTMLElement && opener.closest(".presenter-notes")
          ? this.notesOpener
          : opener;
      this.closePanel(false, true);
      this.closeNotes(false);
      this.helpOpener = resolvedOpener instanceof HTMLElement ? resolvedOpener : null;
      this.elements.help.hidden = false;
      this.elements.help.inert = false;
      this.elements.helpButton.setAttribute("aria-expanded", "true");
      document.querySelector("#help-close").focus();
    } else {
      this.closeHelp();
    }
  }

  closeHelp(restoreFocus = true) {
    if (this.elements.help.hidden) return false;
    this.elements.help.hidden = true;
    this.elements.help.inert = true;
    this.elements.helpButton.setAttribute("aria-expanded", "false");
    if (restoreFocus) this.helpOpener?.focus?.();
    this.helpOpener = null;
    return true;
  }

  findVoiceScenario(question) {
    const normalized = question.toLocaleLowerCase("en").replace(/[^a-z0-9]+/g, " ").trim();
    if (normalized === "does this product declare milk") {
      return this.data.questions.find((scenario) => scenario.id === "milk");
    }
    return this.data.questions.find((scenario) => (
      scenario.text.toLocaleLowerCase("en").replace(/[^a-z0-9]+/g, " ").trim() === normalized
    ));
  }

  replayRecordedVoiceDemo() {
    const question = "Does this product declare milk?";
    this.elements.voiceTextInput.value = question;
    this.elements.voiceTranscript.textContent = `“${question}”`;
    this.updateScenario("milk", false);
    this.replayVoiceDemo();
  }

  replayVoiceDemo() {
    if (this.currentChapter !== 8) this.goTo(8, { behavior: "auto", focus: true });
    this.voiceTimeline?.kill();
    this.elements.voiceSteps.forEach((step) => step.classList.remove("is-active", "is-complete"));
    this.elements.voiceStatus.textContent = "Playing deterministic recorded interaction";
    const duration = this.reducedMotion ? 0 : 0.28;
    this.voiceTimeline = gsap.timeline({
      defaults: { duration, ease: "power1.out" },
      onComplete: () => {
        this.elements.voiceStatus.textContent = "Recorded interaction complete · evidence remains inspectable";
        this.announce("Recorded voice interaction complete. The evidence path is ready to inspect.");
      },
    });
    this.elements.voiceSteps.forEach((step, index) => {
      this.voiceTimeline.call(() => {
        this.elements.voiceSteps.forEach((item, itemIndex) => {
          item.classList.toggle("is-active", itemIndex === index);
          item.classList.toggle("is-complete", itemIndex < index);
        });
      }, null, index * duration);
    });
    this.voiceTimeline.call(() => {
      this.elements.voiceSteps.forEach((step) => {
        step.classList.remove("is-active");
        step.classList.add("is-complete");
      });
    });
  }

  updateNotes() {
    setText("notes-current", NOTES[this.currentChapter].title);
    setText("notes-next", NOTES[this.currentChapter + 1]?.title ?? "Questions");
    setText("notes-cue", NOTES[this.currentChapter].cue);
    const mode = this.runtimeMode === "live" ? "Local live database" : "Validated snapshot";
    setText("notes-mode", `${mode} · ${this.view.toUpperCase()} view`);
  }

  showNotice(message) {
    const notice = this.elements.notice;
    window.clearTimeout(this.noticeTimer);
    notice.textContent = message;
    notice.hidden = false;
    this.noticeTimer = window.setTimeout(() => {
      notice.hidden = true;
    }, 5200);
  }

  announce(message) {
    this.elements.announcer.textContent = "";
    requestAnimationFrame(() => {
      this.elements.announcer.textContent = message;
    });
  }

  handleContextLoss() {
    this.setView("2d", "The cinematic scene is unavailable. The evidence view has switched to the 2D presentation mode.");
  }

  handleKeydown = (event) => {
    if (event.defaultPrevented || isTypingTarget(event.target)) return;
    const key = event.key.toLowerCase();
    const digit = event.code.match(/^Digit([0-9])$/)?.[1];
    const navigationKey = ["arrowright", "arrowleft", " ", "pagedown", "pageup", "home", "end"].includes(key);
    if (navigationKey && handlesOwnNavigation(event.target)) return;

    if (event.altKey && digit !== undefined) {
      event.preventDefault();
      this.goTo(digit === "0" ? 9 : Number(digit) - 1, { focus: true });
      return;
    }
    if (["arrowright", " ", "pagedown"].includes(key)) {
      event.preventDefault();
      this.goTo(this.currentChapter + 1, { focus: true });
    } else if (["arrowleft", "pageup"].includes(key)) {
      event.preventDefault();
      this.goTo(this.currentChapter - 1, { focus: true });
    } else if (key === "home") {
      event.preventDefault();
      this.goTo(0, { focus: true });
    } else if (key === "end") {
      event.preventDefault();
      this.goTo(9, { focus: true });
    } else if (key === "f") {
      event.preventDefault();
      this.toggleFullscreen();
    } else if (key === "r") {
      event.preventDefault();
      this.scene?.resetCurrent();
      this.graph2d?.applyChapter(this.currentChapter);
      this.announce("Current evidence scene reset.");
    } else if (key === "e" || key === "q" || key === "t") {
      event.preventDefault();
      this.openPanel(key === "e" ? "evidence" : key === "q" ? "query" : "trace");
    } else if (key === "d") {
      event.preventDefault();
      this.toggleRuntimeMode();
    } else if (key === "m") {
      event.preventDefault();
      this.toggleMotion();
    } else if (key === "n") {
      event.preventDefault();
      this.toggleNotes(document.activeElement);
    } else if (key === "v") {
      event.preventDefault();
      this.replayRecordedVoiceDemo();
    } else if (key === "2") {
      event.preventDefault();
      this.setView("2d");
    } else if (key === "3") {
      event.preventDefault();
      this.setView("3d");
    } else if (key === "escape") {
      const closed = this.closePanel();
      if (!closed && !this.elements.notes.hidden) this.closeNotes();
      if (!closed && !this.elements.help.hidden) this.closeHelp();
    } else if (key === "?") {
      event.preventDefault();
      this.toggleHelp(document.activeElement);
    }
  };

  handleTouchStart = (event) => {
    if (event.target.closest("button, a, pre, .inspector")) return;
    const touch = event.changedTouches[0];
    this.touchStart = { x: touch.clientX, y: touch.clientY };
  };

  handleTouchEnd = (event) => {
    if (!this.touchStart) return;
    const touch = event.changedTouches[0];
    const dx = touch.clientX - this.touchStart.x;
    const dy = touch.clientY - this.touchStart.y;
    this.touchStart = null;
    if (Math.abs(dx) > 64 && Math.abs(dx) > Math.abs(dy) * 1.4) {
      this.goTo(this.currentChapter + (dx < 0 ? 1 : -1));
    }
  };

  destroy() {
    this.observer?.disconnect();
    this.eventController.abort();
    if (this.journeyScrollRaf) cancelAnimationFrame(this.journeyScrollRaf);
    this.transitionTimeline?.kill();
    this.voiceTimeline?.kill();
    this.panelTween?.kill();
    window.clearTimeout(this.noticeTimer);
    this.scene?.dispose();
    this.graph2d?.destroy();
  }
}

function thisStory() {
  return document.querySelector("#story");
}

function setText(id, text) {
  const element = document.getElementById(id);
  if (element) element.textContent = text;
}

function makeListItem(text) {
  const item = document.createElement("li");
  if (text !== undefined) item.textContent = text;
  return item;
}
