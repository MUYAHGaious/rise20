"use client";

import { type RefObject, useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { vibrate } from "@/lib/haptics";

function clamp(v: number, min: number, max: number): number {
  return v < min ? min : v > max ? max : v;
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

/**
 * Creates a lightweight brushed-gold meridian texture so rolling motion on the
 * 15 orbital board spheres reads clearly as the user scrolls or taps.
 */
function createBallTexture(): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 128;
  canvas.height = 64;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    const grad = ctx.createLinearGradient(0, 0, 0, 64);
    grad.addColorStop(0, "#f7e2a8");
    grad.addColorStop(0.5, "#e6be6a");
    grad.addColorStop(1, "#d8a642");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 128, 64);

    // Bright equatorial sheen band.
    ctx.fillStyle = "rgba(255, 250, 230, 0.42)";
    ctx.fillRect(0, 28, 128, 8);

    // Two crisp dark-obsidian meridian stripes so rotation is unmistakable.
    ctx.fillStyle = "#16243d";
    ctx.fillRect(28, 0, 6, 64);
    ctx.fillRect(92, 0, 6, 64);

    // Fine contrasting gold pinstripes next to the meridians.
    ctx.fillStyle = "#8a6216";
    ctx.fillRect(36, 0, 2, 64);
    ctx.fillRect(100, 0, 2, 64);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Interactive minimalist 3D sculptural centerpiece: a brushed-gold faceted
 * monolith encircled by five rising level rings and 15 rolling orbital nodes.
 * Scroll zooms the camera, separates the 5 level tiers, and rolls the spheres;
 * dragging spins the sculpture with inertia and tapping fires a gold ripple.
 */
export function HeroSculpture3D({
  className = "",
  scrollProgressRef,
  onInteract,
}: {
  className?: string;
  scrollProgressRef?: RefObject<number>;
  onInteract?: () => void;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const onInteractRef = useRef(onInteract);
  useEffect(() => {
    onInteractRef.current = onInteract;
  }, [onInteract]);

  const [fallback, setFallback] = useState(false);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "high-performance",
      });
    } catch {
      queueMicrotask(() => setFallback(true));
      return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    host.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 100);
    camera.position.set(0, 0.25, 8.4);

    // Studio lighting: warm key light, deep obsidian rim, animated gold bounce.
    scene.add(new THREE.AmbientLight(0xf6efe0, 0.78));
    const keyLight = new THREE.DirectionalLight(0xfff5de, 2.45);
    keyLight.position.set(4.5, 5.5, 4.5);
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(0x4b74b8, 1.4);
    rimLight.position.set(-4.5, -2.5, -3.5);
    scene.add(rimLight);

    const warmGlow = new THREE.PointLight(0xe6be6a, 6.5, 16);
    warmGlow.position.set(1.8, -1.6, 2.6);
    scene.add(warmGlow);

    const root = new THREE.Group();
    scene.add(root);

    // Materials: brushed architectural gold, satin obsidian & striped rolling spheres.
    const ballTexture = createBallTexture();
    const goldMat = new THREE.MeshPhysicalMaterial({
      color: 0xe3b95d,
      metalness: 0.92,
      roughness: 0.2,
      clearcoat: 0.55,
      clearcoatRoughness: 0.18,
    });
    const darkMat = new THREE.MeshPhysicalMaterial({
      color: 0x16243d,
      metalness: 0.78,
      roughness: 0.32,
      clearcoat: 0.4,
      clearcoatRoughness: 0.28,
    });
    const nodeMat = new THREE.MeshStandardMaterial({
      map: ballTexture,
      color: 0xffffff,
      metalness: 0.72,
      roughness: 0.22,
      emissive: 0x5c400e,
      emissiveIntensity: 0.35,
    });
    const lineMat = new THREE.LineBasicMaterial({
      color: 0xe3b95d,
      transparent: true,
      opacity: 0.35,
    });

    // Central faceted monolith.
    const coreGeo = new THREE.OctahedronGeometry(0.92, 0);
    const core = new THREE.Mesh(coreGeo, goldMat);
    core.scale.set(0.86, 1.24, 0.86);
    root.add(core);

    // Inner obsidian bevel frame for contrast.
    const innerFrameGeo = new THREE.OctahedronGeometry(1.12, 0);
    const innerFrameEdges = new THREE.EdgesGeometry(innerFrameGeo);
    const innerFrameLine = new THREE.LineSegments(innerFrameEdges, lineMat);
    innerFrameLine.scale.set(0.86, 1.24, 0.86);
    root.add(innerFrameLine);

    // Five rising concentric rings representing the 5 RISE 20 levels.
    const ringConfigs = [
      { radius: 1.48, tube: 0.032, tiltX: Math.PI / 2.2, tiltZ: 0.18, y: -0.58, mat: darkMat },
      { radius: 1.66, tube: 0.026, tiltX: Math.PI / 2.6, tiltZ: -0.26, y: -0.28, mat: goldMat },
      { radius: 1.84, tube: 0.03, tiltX: Math.PI / 3.1, tiltZ: 0.32, y: 0.0, mat: darkMat },
      { radius: 2.0, tube: 0.024, tiltX: Math.PI / 2.15, tiltZ: -0.2, y: 0.28, mat: goldMat },
      { radius: 2.16, tube: 0.02, tiltX: Math.PI / 1.9, tiltZ: 0.12, y: 0.56, mat: goldMat },
    ];
    const rings: THREE.Mesh[] = [];
    const ringGeos: THREE.BufferGeometry[] = [];
    for (const cfg of ringConfigs) {
      const g = new THREE.TorusGeometry(cfg.radius, cfg.tube, 24, 96);
      ringGeos.push(g);
      const mesh = new THREE.Mesh(g, cfg.mat);
      mesh.rotation.set(cfg.tiltX, 0, cfg.tiltZ);
      mesh.position.y = cfg.y;
      root.add(mesh);
      rings.push(mesh);
    }

    // 15 physically rolling spheres representing the 15-seat board.
    const nodeRadius = 0.088;
    const nodeGeo = new THREE.SphereGeometry(nodeRadius, 24, 24);
    const orbitGroup = new THREE.Group();
    root.add(orbitGroup);
    const nodes: {
      mesh: THREE.Mesh;
      radius: number;
      angle: number;
      speed: number;
      baseY: number;
      yAmp: number;
      tierIdx: number;
    }[] = [];
    for (let i = 0; i < 15; i++) {
      const mesh = new THREE.Mesh(nodeGeo, nodeMat);
      const angle = (i / 15) * Math.PI * 2;
      const tierIdx = i % 5;
      const radius = 1.6 + (i % 3) * 0.26;
      const speed = 0.0028 + (i % 2) * 0.0009;
      const baseY = ringConfigs[tierIdx]?.y ?? 0;
      const yAmp = 0.32 + (i % 4) * 0.14;
      mesh.position.set(Math.cos(angle) * radius, Math.sin(angle * 2) * yAmp, Math.sin(angle) * radius);
      orbitGroup.add(mesh);
      nodes.push({ mesh, radius, angle, speed, baseY, yAmp, tierIdx });
    }

    function resize() {
      if (!host) return;
      const width = host.clientWidth || 320;
      const height = host.clientHeight || 320;
      renderer.setSize(width, height);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    }
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(host);

    // Smooth ambient pointer tracking + drag-to-spin + tap ripple.
    let targetX = 0;
    let targetY = 0;
    let currentX = 0;
    let currentY = 0;

    let dragging = false;
    let interactedNotified = false;
    let downX = 0;
    let downY = 0;
    let lastX = 0;
    let lastY = 0;
    let dragDist = 0;
    let dragVelX = 0;
    let dragVelY = 0;
    let dragRotX = 0;
    let dragRotY = 0;
    let pulse = 0;

    function markInteracted() {
      if (!interactedNotified) {
        interactedNotified = true;
        onInteractRef.current?.();
      }
    }

    function onWindowPointerMove(e: PointerEvent) {
      const nx = (e.clientX / window.innerWidth) * 2 - 1;
      const ny = (e.clientY / window.innerHeight) * 2 - 1;
      targetY = nx * 0.32;
      targetX = ny * 0.2;
    }

    function onCanvasPointerDown(e: PointerEvent) {
      dragging = true;
      downX = e.clientX;
      downY = e.clientY;
      lastX = e.clientX;
      lastY = e.clientY;
      dragDist = 0;
      dragVelX = 0;
      dragVelY = 0;
      try {
        renderer.domElement.setPointerCapture(e.pointerId);
      } catch {
        // ignore if unsupported
      }
    }

    function onCanvasPointerMove(e: PointerEvent) {
      if (!dragging) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      dragDist = Math.hypot(e.clientX - downX, e.clientY - downY);
      if (dragDist > 4) {
        markInteracted();
      }
      dragVelY = dx * 0.0085;
      dragVelX = dy * 0.0055;
      dragRotY += dragVelY;
      dragRotX = clamp(dragRotX + dragVelX, -0.75, 0.75);
    }

    function onCanvasPointerUp(e: PointerEvent) {
      if (!dragging) return;
      dragging = false;
      try {
        renderer.domElement.releasePointerCapture(e.pointerId);
      } catch {
        // ignore if unsupported
      }
      if (dragDist < 6) {
        // Quick tap/click fires a smooth ripple pulse.
        pulse = 1.0;
        markInteracted();
        vibrate("tap");
      }
    }

    if (!reduceMotion) {
      window.addEventListener("pointermove", onWindowPointerMove, { passive: true });
      renderer.domElement.addEventListener("pointerdown", onCanvasPointerDown);
      renderer.domElement.addEventListener("pointermove", onCanvasPointerMove);
      renderer.domElement.addEventListener("pointerup", onCanvasPointerUp);
      renderer.domElement.addEventListener("pointercancel", onCanvasPointerUp);
    }

    let rafId = 0;
    let elapsed = 0;
    let s = 0;

    const renderFrame = () => {
      if (!reduceMotion) {
        elapsed += 0.008;

        // Smoothly damp scroll progress (0..1) and compute velocity for rolling balls.
        const targetScroll = clamp(scrollProgressRef?.current ?? 0, 0, 1);
        const scrollVelocity = clamp(targetScroll - s, -0.25, 0.25);
        s += (targetScroll - s) * 0.085;

        // Apply drag inertia and tap pulse decay.
        if (!dragging) {
          dragRotY += dragVelY;
          dragRotX = clamp(dragRotX + dragVelX, -0.75, 0.75);
          dragVelY *= 0.94;
          dragVelX *= 0.94;
        }
        pulse *= 0.93;
        if (pulse < 0.002) pulse = 0;

        // Smooth pointer tracking.
        currentX += (targetX - currentX) * 0.04;
        currentY += (targetY - currentY) * 0.04;

        // Camera choreography: zoom in (0->0.55), then pull back & arc (0.55->1.0).
        const phase1 = smoothstep(0, 0.55, s);
        const phase2 = smoothstep(0.55, 1, s);
        const camZ = lerp(lerp(8.4, 5.15, phase1), 6.5, phase2) - pulse * 0.22;
        const camY = lerp(lerp(0.25, 1.1, phase1), -0.45, phase2);
        const camX = lerp(lerp(0, -0.35, phase1), 0.25, phase2);
        camera.position.set(camX, camY, camZ);
        camera.lookAt(0, 0, 0);

        // Orbit warm key bounce light with scroll for sweeping metallic highlights.
        warmGlow.intensity = lerp(6.5, 10.5, s) + pulse * 4.5;
        warmGlow.position.set(
          Math.cos(s * Math.PI * 1.4 + 0.7) * 3.1,
          lerp(-1.6, 1.8, s),
          Math.sin(s * Math.PI * 1.4 + 0.7) * 2.8 + 1.2,
        );

        // Root sculpture orientation combines pointer, drag, idle drift & scroll spin.
        root.rotation.x = currentX + dragRotX + Math.sin(elapsed * 0.5) * 0.05;
        root.rotation.y = currentY + dragRotY + elapsed * 0.28 + s * Math.PI * 1.6;

        // Core monolith morph & gentle breathe.
        const coreScaleFactor = lerp(lerp(1, 1.14, phase1), 0.96, phase2) + pulse * 0.09;
        core.scale.set(0.86 * coreScaleFactor, 1.24 * coreScaleFactor, 0.86 * coreScaleFactor);
        core.rotation.y = -elapsed * 0.45 - s * 1.4;
        core.position.y = Math.sin(elapsed * 0.9) * 0.08 * (1 - s * 0.4);

        const frameScale = lerp(1, 1.32, s) + pulse * 0.14;
        innerFrameLine.scale.set(0.86 * frameScale, 1.24 * frameScale, 0.86 * frameScale);
        innerFrameLine.rotation.y = elapsed * 0.28 + s * Math.PI;
        lineMat.opacity = 0.32 + s * 0.28 + pulse * 0.35;

        // Five rising level rings separate into a tower and tilt flatter on scroll.
        rings.forEach((r, idx) => {
          const cfg = ringConfigs[idx];
          if (!cfg) return;
          r.position.y = cfg.y * (1 + s * 1.45);
          r.rotation.x = lerp(cfg.tiltX, Math.PI / 2, phase1 * 0.85 + phase2 * 0.15);
          r.rotation.z += (idx % 2 === 0 ? 1 : -1) * (0.0012 + Math.abs(scrollVelocity) * 0.06);
          const ringScale = 1 + pulse * 0.08 + phase2 * (idx * 0.045);
          r.scale.setScalar(ringScale);
        });

        // 15 rolling spheres: advance angle with scroll velocity and physically roll.
        const radiusScale = lerp(lerp(1, 0.94, phase1), 1.22, phase2) + pulse * 0.12;
        nodeMat.emissiveIntensity = 0.35 + pulse * 0.55 + s * 0.2;
        for (const n of nodes) {
          const deltaAngle = n.speed + scrollVelocity * 2.4 + pulse * 0.045;
          n.angle += deltaAngle;
          const r = n.radius * radiusScale;
          const yWave = Math.sin(n.angle * 2 + elapsed * 0.6) * n.yAmp * (1 - s * 0.55);
          const yTier = n.baseY * (1 + s * 1.45);
          const y = lerp(yWave, yTier, s * 0.85 + 0.15);
          n.mesh.position.set(Math.cos(n.angle) * r, y, Math.sin(n.angle) * r);
          // Physical rolling proportional to arc travel (forward on scroll down, reverse up).
          n.mesh.rotation.z -= deltaAngle * (r / nodeRadius) * 0.25;
          n.mesh.rotation.x += deltaAngle * 0.85;
        }
      }
      renderer.render(scene, camera);
      if (!reduceMotion) {
        rafId = requestAnimationFrame(renderFrame);
      }
    };
    renderFrame();

    return () => {
      cancelAnimationFrame(rafId);
      observer.disconnect();
      window.removeEventListener("pointermove", onWindowPointerMove);
      renderer.domElement.removeEventListener("pointerdown", onCanvasPointerDown);
      renderer.domElement.removeEventListener("pointermove", onCanvasPointerMove);
      renderer.domElement.removeEventListener("pointerup", onCanvasPointerUp);
      renderer.domElement.removeEventListener("pointercancel", onCanvasPointerUp);
      coreGeo.dispose();
      innerFrameGeo.dispose();
      innerFrameEdges.dispose();
      ringGeos.forEach((g) => g.dispose());
      nodeGeo.dispose();
      ballTexture.dispose();
      goldMat.dispose();
      darkMat.dispose();
      nodeMat.dispose();
      lineMat.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === host) {
        host.removeChild(renderer.domElement);
      }
    };
  }, [scrollProgressRef]);

  if (fallback) {
    return (
      <div className={`grid place-items-center ${className}`} aria-hidden="true">
        <div className="relative size-56 rounded-full border border-gold/40 bg-navy/5 p-8">
          <div className="grid size-full place-items-center rounded-full border border-gold/60 bg-navy text-gold shadow-xl">
            <span className="font-display text-3xl font-bold tracking-tight">R20</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div
      ref={hostRef}
      aria-hidden="true"
      className={`relative h-full w-full cursor-grab touch-pan-y select-none active:cursor-grabbing ${className}`}
    />
  );
}
