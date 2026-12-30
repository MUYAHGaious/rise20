"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { vibrate } from "@/lib/haptics";

function clamp(v: number, min: number, max: number): number {
  return v < min ? min : v > max ? max : v;
}

/**
 * Interactive minimalist 3D sculptural centerpiece: a brushed-gold faceted
 * monolith encircled by five rising level rings and 15 orbital board nodes.
 * Smooth ambient motion, gentle pointer parallax, drag-to-spin with inertia,
 * and tap-to-pulse ripple — with zero scroll hijacking.
 */
export function HeroSculpture3D({ className = "" }: { className?: string }) {
  const hostRef = useRef<HTMLDivElement>(null);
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
    renderer.domElement.style.width = "100%";
    renderer.domElement.style.height = "100%";
    renderer.domElement.style.display = "block";
    host.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 100);
    camera.position.set(0, 0.35, 8.2);

    // Studio lighting: warm key light, deep obsidian rim, subtle gold bounce.
    scene.add(new THREE.AmbientLight(0xf6efe0, 0.75));
    const keyLight = new THREE.DirectionalLight(0xfff5de, 2.4);
    keyLight.position.set(4.5, 5.5, 4.5);
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(0x4b74b8, 1.35);
    rimLight.position.set(-4.5, -2.5, -3.5);
    scene.add(rimLight);

    const warmGlow = new THREE.PointLight(0xe6be6a, 6.5, 14);
    warmGlow.position.set(1.8, -1.6, 2.6);
    scene.add(warmGlow);

    const root = new THREE.Group();
    scene.add(root);

    // Materials: brushed architectural gold & satin midnight obsidian.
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
      color: 0xf4dca1,
      metalness: 0.85,
      roughness: 0.16,
      emissive: 0x6b4d12,
      emissiveIntensity: 0.45,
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

    // 15 subtle polished-gold orbital spheres representing the 15-seat board.
    const nodeGeo = new THREE.SphereGeometry(0.072, 20, 20);
    const orbitGroup = new THREE.Group();
    root.add(orbitGroup);
    const nodes: { mesh: THREE.Mesh; radius: number; angle: number; speed: number; yAmp: number }[] = [];
    for (let i = 0; i < 15; i++) {
      const mesh = new THREE.Mesh(nodeGeo, nodeMat);
      const angle = (i / 15) * Math.PI * 2;
      const radius = 1.65 + (i % 3) * 0.26;
      const speed = 0.0028 + (i % 2) * 0.0008;
      const yAmp = 0.38 + (i % 4) * 0.16;
      mesh.position.set(Math.cos(angle) * radius, Math.sin(angle * 2) * yAmp, Math.sin(angle) * radius);
      orbitGroup.add(mesh);
      nodes.push({ mesh, radius, angle, speed, yAmp });
    }

    function resize() {
      if (!host) return;
      const width = host.clientWidth || 280;
      const height = host.clientHeight || 280;
      renderer.setSize(width, height, false);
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
        pulse = 1.0;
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
    const renderFrame = () => {
      if (!reduceMotion) {
        elapsed += 0.008;

        if (!dragging) {
          dragRotY += dragVelY;
          dragRotX = clamp(dragRotX + dragVelX, -0.75, 0.75);
          dragVelY *= 0.94;
          dragVelX *= 0.94;
        }
        pulse *= 0.93;
        if (pulse < 0.002) pulse = 0;

        currentX += (targetX - currentX) * 0.04;
        currentY += (targetY - currentY) * 0.04;

        root.rotation.x = currentX + dragRotX + Math.sin(elapsed * 0.5) * 0.06;
        root.rotation.y = currentY + dragRotY + elapsed * 0.32;

        const coreScale = 1 + pulse * 0.08;
        core.scale.set(0.86 * coreScale, 1.24 * coreScale, 0.86 * coreScale);
        core.rotation.y = -elapsed * 0.45;
        core.position.y = Math.sin(elapsed * 0.9) * 0.08;

        const frameScale = 1 + pulse * 0.14;
        innerFrameLine.scale.set(0.86 * frameScale, 1.24 * frameScale, 0.86 * frameScale);
        innerFrameLine.rotation.y = elapsed * 0.28;
        lineMat.opacity = 0.35 + pulse * 0.35;
        warmGlow.intensity = 6.5 + pulse * 4.5;
        nodeMat.emissiveIntensity = 0.45 + pulse * 0.5;

        rings.forEach((r, idx) => {
          r.rotation.z += (idx % 2 === 0 ? 1 : -1) * 0.0012;
          r.scale.setScalar(1 + pulse * 0.07);
        });
        for (const n of nodes) {
          n.angle += n.speed + pulse * 0.035;
          const r = n.radius * (1 + pulse * 0.1);
          n.mesh.position.set(
            Math.cos(n.angle) * r,
            Math.sin(n.angle * 2 + elapsed * 0.6) * n.yAmp,
            Math.sin(n.angle) * r,
          );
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
      goldMat.dispose();
      darkMat.dispose();
      nodeMat.dispose();
      lineMat.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === host) {
        host.removeChild(renderer.domElement);
      }
    };
  }, []);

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
