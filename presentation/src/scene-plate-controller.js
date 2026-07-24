const clamp = (value, min = 0, max = 1) => Math.max(min, Math.min(max, value));
const ease = (value) => {
  const bounded = clamp(value);
  return bounded * bounded * (3 - 2 * bounded);
};

const REVEALS = [
  (value) => `circle(${value * 142}% at 67% 52%)`,
  (value) => `inset(0 ${(1 - value) * 100}% 0 0)`,
  (value) => `polygon(0 0, ${value * 118}% 0, ${Math.max(0, value * 118 - 18)}% 100%, 0 100%)`,
  (value) => `inset(${(1 - value) * 100}% 0 0 0)`,
  (value) => `polygon(${50 - value * 50}% 0, ${50 + value * 50}% 0, ${50 + value * 50}% 100%, ${50 - value * 50}% 100%)`,
  (value) => `circle(${value * 145}% at 36% 64%)`,
  (value) => `inset(0 0 ${(1 - value) * 100}% 0)`,
  (value) => `polygon(${100 - value * 118}% 0, 100% 0, 100% 100%, ${Math.min(100, 118 - value * 118)}% 100%)`,
  (value) => `circle(${value * 148}% at 62% 42%)`,
];

export class ScenePlateController {
  constructor(root, onFailure) {
    this.root = root;
    this.plates = [...root.querySelectorAll("[data-scene-plate]")];
    this.reducedMotion = false;
    this.currentProgress = 0;
    this.pointerX = 0;
    this.pointerY = 0;
    this.failed = false;
    this.onFailure = onFailure;
    this.abortController = new AbortController();
    this.plates.forEach((plate) => {
      plate.addEventListener("error", this.handlePlateFailure, {
        once: true,
        signal: this.abortController.signal,
      });
      if (plate.complete && plate.naturalWidth === 0) queueMicrotask(this.handlePlateFailure);
    });
    window.addEventListener("pointermove", this.handlePointerMove, {
      passive: true,
      signal: this.abortController.signal,
    });
    this.applyProgress(0);
  }

  handlePlateFailure = () => {
    if (this.failed) return;
    this.failed = true;
    this.onFailure?.();
  };

  setJourneyProgress(progress) {
    this.currentProgress = clamp(progress);
    this.applyProgress(this.currentProgress);
  }

  handlePointerMove = (event) => {
    if (this.reducedMotion) return;
    this.pointerX = clamp((event.clientX / window.innerWidth - 0.5) * 2, -1, 1);
    this.pointerY = clamp((event.clientY / window.innerHeight - 0.5) * 2, -1, 1);
    this.applyProgress(this.currentProgress);
  };

  applyProgress(progress) {
    const chapterPosition = progress * Math.max(this.plates.length - 1, 1);
    const current = Math.floor(chapterPosition);
    const blend = ease(chapterPosition - current);
    const next = Math.min(current + 1, this.plates.length - 1);
    const reveal = REVEALS[current] ?? REVEALS[0];
    document.documentElement.dataset.sceneIndex = String(blend > 0.56 ? next : current);

    this.plates.forEach((plate, index) => {
      const isCurrent = index === current;
      const isNext = index === next && next !== current;
      plate.style.opacity = String(isCurrent || isNext ? 1 : 0);
      plate.style.zIndex = String(isNext ? 2 : isCurrent ? 1 : 0);
      plate.style.clipPath = isNext ? reveal(blend) : "inset(0)";
      const pointerX = this.pointerX * (isNext ? 5 : 3);
      const pointerY = this.pointerY * (isNext ? 3 : 2);
      const x = isNext ? (1 - blend) * 2.4 + pointerX * 0.1 : blend * -2.1 + pointerX * 0.1;
      const y = pointerY * 0.1;
      const scale = isNext ? 1.09 - blend * 0.06 : 1.025 + blend * 0.055;
      plate.style.transform = this.reducedMotion
        ? "scale(1.001)"
        : `translate3d(${x}%, ${y}%, 0) scale(${scale})`;
      plate.classList.toggle("is-visible", isCurrent || isNext);
    });
  }

  applyChapter(index) {
    this.setJourneyProgress(index / Math.max(this.plates.length - 1, 1));
  }

  setReducedMotion(reduced) {
    this.reducedMotion = reduced;
    this.applyProgress(this.currentProgress);
  }

  highlightScenario() {}

  resetCurrent() {
    this.applyProgress(this.currentProgress);
  }

  dispose() {
    this.abortController.abort();
    this.plates.forEach((plate) => {
      plate.style.opacity = "";
      plate.style.transform = "";
      plate.style.clipPath = "";
      plate.style.zIndex = "";
    });
  }
}
