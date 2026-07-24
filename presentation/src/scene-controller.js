import * as THREE from "three";
import { gsap } from "gsap";

import {
  CAMERA_STOPS,
  PALETTE,
  createWorld,
} from "./scene-world.js";

const clamp01 = (value) => Math.max(0, Math.min(1, value));

const smootherstep = (value) => {
  const t = clamp01(value);
  return t * t * t * (t * (t * 6 - 15) + 10);
};

function vectorFrom(values) {
  return new THREE.Vector3(values[0], values[1], values[2]);
}

function makeCameraCurves() {
  return CAMERA_STOPS.slice(0, -1).map((stop, index) => {
    const next = CAMERA_STOPS[index + 1];
    const start = vectorFrom(stop.camera);
    const end = vectorFrom(next.camera);
    const targetStart = vectorFrom(stop.target);
    const targetEnd = vectorFrom(next.target);
    const span = end.clone().sub(start);
    const targetSpan = targetEnd.clone().sub(targetStart);

    return {
      camera: new THREE.CubicBezierCurve3(
        start,
        start.clone().add(span.clone().multiplyScalar(0.34)).add(new THREE.Vector3(0, 0.7, 0)),
        end.clone().sub(span.clone().multiplyScalar(0.34)).add(new THREE.Vector3(0, 0.35, 0)),
        end,
      ),
      target: new THREE.CubicBezierCurve3(
        targetStart,
        targetStart.clone().add(targetSpan.clone().multiplyScalar(0.34)),
        targetEnd.clone().sub(targetSpan.clone().multiplyScalar(0.34)),
        targetEnd,
      ),
    };
  });
}

export class SceneController {
  constructor(canvas, onContextLost) {
    this.canvas = canvas;
    this.onContextLost = onContextLost;
    this.reducedMotion = false;
    this.currentChapter = 0;
    this.currentProgress = 0;
    this.currentTimeline = null;
    this.activeType = "Fact";
    this.cameraCurves = makeCameraCurves();
    this.target = new THREE.Vector3();

    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
      powerPreference: "high-performance",
    });
    this.renderer.setClearColor(PALETTE.canvas, 1);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, window.innerWidth < 800 ? 1.25 : 1.5));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.92;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(PALETTE.canvas);
    this.scene.fog = new THREE.Fog(PALETTE.canvas, 15, 31);
    this.camera = new THREE.PerspectiveCamera(CAMERA_STOPS[0].fov, 1, 0.1, 360);

    const hemisphere = new THREE.HemisphereLight(0xfff7e8, 0xa98f73, 1.35);
    this.scene.add(hemisphere);
    const sun = new THREE.DirectionalLight(0xffedcf, 2.15);
    sun.position.set(-10, 15, 12);
    this.scene.add(sun);
    const fill = new THREE.DirectionalLight(0xdce6df, 0.7);
    fill.position.set(8, 6, -10);
    this.scene.add(fill);
    this.signalLight = new THREE.PointLight(PALETTE.product, 12, 18, 2);
    this.scene.add(this.signalLight);

    this.world = createWorld(this.scene);

    this.canvas.addEventListener("webglcontextlost", this.handleContextLost, false);
    this.canvas.addEventListener("webglcontextrestored", this.handleContextRestored, false);
    window.addEventListener("resize", this.handleResize, { passive: true });
    this.handleResize();
    this.setJourneyProgress(0, true);
  }

  handleContextLost = (event) => {
    event.preventDefault();
    this.currentTimeline?.kill();
    this.onContextLost?.();
  };

  handleContextRestored = () => {
    this.handleResize();
    this.render();
  };

  handleResize = () => {
    const width = this.canvas.clientWidth || window.innerWidth;
    const height = this.canvas.clientHeight || window.innerHeight;
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, width < 800 ? 1.25 : 1.5));
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / Math.max(height, 1);
    this.camera.updateProjectionMatrix();
    this.render();
  };

  setReducedMotion(reduced) {
    this.reducedMotion = reduced;
    if (reduced) {
      this.currentTimeline?.kill();
      this.setJourneyProgress(this.currentChapter / (CAMERA_STOPS.length - 1), true);
    }
  }

  resolveJourney(progress) {
    const bounded = clamp01(progress);
    const scaled = bounded * (CAMERA_STOPS.length - 1);
    const segment = Math.min(CAMERA_STOPS.length - 2, Math.floor(scaled));
    const local = segment >= CAMERA_STOPS.length - 1 ? 1 : smootherstep(scaled - segment);
    const current = CAMERA_STOPS[segment];
    const next = CAMERA_STOPS[Math.min(segment + 1, CAMERA_STOPS.length - 1)];
    const curves = this.cameraCurves[segment];

    return {
      bounded,
      segment,
      local,
      camera: curves ? curves.camera.getPoint(local) : vectorFrom(next.camera),
      target: curves ? curves.target.getPoint(local) : vectorFrom(next.target),
      fov: THREE.MathUtils.lerp(current.fov, next.fov, local),
    };
  }

  setJourneyProgress(progress, immediate = false) {
    const state = this.resolveJourney(progress);
    const startProgress = this.currentProgress;
    this.currentChapter = Math.min(
      CAMERA_STOPS.length - 1,
      Math.round(state.bounded * (CAMERA_STOPS.length - 1)),
    );
    this.currentTimeline?.kill();

    if (immediate || this.reducedMotion) {
      this.camera.position.copy(state.camera);
      this.target.copy(state.target);
      this.camera.fov = state.fov;
      this.world.update(state.bounded, this.activeType);
      this.currentProgress = state.bounded;
      this.render();
      return null;
    }

    const proxy = { progress: startProgress };
    const timeline = gsap.timeline({
      defaults: { duration: 0.82, ease: "power3.inOut", overwrite: "auto" },
      onUpdate: () => {
        const frame = this.resolveJourney(proxy.progress);
        this.camera.position.copy(frame.camera);
        this.target.copy(frame.target);
        this.camera.fov = frame.fov;
        this.world.update(frame.bounded, this.activeType);
        this.currentProgress = frame.bounded;
        this.render();
      },
      onComplete: this.render,
    });
    timeline.to(proxy, { progress: state.bounded }, 0);
    this.currentTimeline = timeline;
    return timeline;
  }

  applyChapter(index, immediate = false) {
    const bounded = Math.max(0, Math.min(index, CAMERA_STOPS.length - 1));
    this.currentChapter = bounded;
    return this.setJourneyProgress(bounded / (CAMERA_STOPS.length - 1), immediate);
  }

  highlightScenario(scenarioId) {
    this.activeType = scenarioId === "source"
      ? "Source"
      : scenarioId === "time"
        ? "Time"
        : "Fact";
    const activeMaterial = this.world.semanticMaterials[this.activeType];
    const duration = this.reducedMotion ? 0 : 0.28;
    Object.entries(this.world.semanticMaterials).forEach(([type, material]) => {
      gsap.to(material, {
        emissiveIntensity: type === this.activeType ? 0.34 : 0.07,
        duration,
        ease: "power2.out",
        onUpdate: this.render,
      });
    });
    if (activeMaterial) {
      gsap.fromTo(
        this.signalLight,
        { intensity: 16 },
        {
          intensity: 10,
          duration: Math.max(duration, 0.01),
          ease: "power2.out",
          onUpdate: this.render,
        },
      );
    }
    this.world.update(this.currentProgress, this.activeType);
    this.render();
  }

  render = () => {
    this.camera.updateProjectionMatrix();
    this.camera.lookAt(this.target);
    this.signalLight.position.copy(this.target).add(new THREE.Vector3(-2.5, 2.8, 3.5));
    this.renderer.render(this.scene, this.camera);
  };

  resetCurrent() {
    this.applyChapter(this.currentChapter, this.reducedMotion);
  }

  dispose() {
    this.currentTimeline?.kill();
    window.removeEventListener("resize", this.handleResize);
    this.canvas.removeEventListener("webglcontextlost", this.handleContextLost);
    this.canvas.removeEventListener("webglcontextrestored", this.handleContextRestored);
    this.world.dispose();
    this.renderer.dispose();
  }
}
