import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

/** A code-built chrome companion. Only its head and eyes move; the torso stays still. */
export default function ChromeRobot() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
    } catch { setFailed(true); return; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.25;
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(29, 1, 0.1, 30);
    camera.position.set(0, 1.25, 6.3);
    camera.lookAt(0, 1.18, 0);
    const pmrem = new THREE.PMREMGenerator(renderer);
    const room = new RoomEnvironment();
    const environment = pmrem.fromScene(room, 0.035);
    room.dispose();
    scene.environment = environment.texture;
    scene.environmentIntensity = 1.65;

    const chrome = new THREE.MeshPhysicalMaterial({
      color: "#c2c8d7", metalness: 1, roughness: 0.21,
      clearcoat: 1, clearcoatRoughness: 0.15,
      iridescence: 0.32, iridescenceIOR: 1.3, iridescenceThicknessRange: [180, 400],
    });
    const darkMetal = new THREE.MeshStandardMaterial({ color: "#333a49", metalness: 0.85, roughness: 0.27 });
    const screen = new THREE.MeshBasicMaterial({ color: "#171e2b" });
    const eyeMaterial = new THREE.MeshStandardMaterial({ color: "#c0fff6", emissive: "#78ebdc", emissiveIntensity: 2.2, roughness: 0.3 });
    const glowMaterial = new THREE.MeshBasicMaterial({ color: "#70f5df", transparent: true, opacity: 0.11, depthWrite: false });
    const materials = [chrome, darkMetal, screen, eyeMaterial, glowMaterial];
    const geometries: THREE.BufferGeometry[] = [];
    function box(parent: THREE.Object3D, size: [number, number, number], radius: number, material: THREE.Material, at: [number, number, number]) {
      let geometry: THREE.BufferGeometry;
      if (size[2] < radius) {
        const [w, h, depth] = size;
        const r = Math.min(radius, w / 2, h / 2);
        const shape = new THREE.Shape();
        shape.moveTo(-w / 2 + r, -h / 2);
        shape.lineTo(w / 2 - r, -h / 2);
        shape.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + r);
        shape.lineTo(w / 2, h / 2 - r);
        shape.quadraticCurveTo(w / 2, h / 2, w / 2 - r, h / 2);
        shape.lineTo(-w / 2 + r, h / 2);
        shape.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - r);
        shape.lineTo(-w / 2, -h / 2 + r);
        shape.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + r, -h / 2);
        geometry = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: 16 });
        geometry.translate(0, 0, -depth / 2);
      } else geometry = new RoundedBoxGeometry(...size, 5, radius);
      geometries.push(geometry);
      const mesh = new THREE.Mesh(geometry, material);
      mesh.position.set(...at);
      parent.add(mesh);
      return mesh;
    }
    const body = new THREE.Group();
    scene.add(body);
    // One continuous soft body: the lower edge rises in the middle to
    // form two stubby feet, without separate boots or a visible leg joint.
    const torsoGeometry = new THREE.BoxGeometry(1.02, 1.06, 0.76, 48, 40, 28);
    const torsoPositions = torsoGeometry.attributes.position;
    for (let i = 0; i < torsoPositions.count; i++) {
      const point = new THREE.Vector3().fromBufferAttribute(torsoPositions, i);
      const inner = new THREE.Vector3(
        THREE.MathUtils.clamp(point.x, -0.29, 0.29),
        THREE.MathUtils.clamp(point.y, -0.31, 0.31),
        THREE.MathUtils.clamp(point.z, -0.16, 0.16),
      );
      point.sub(inner).normalize().multiplyScalar(0.22).add(inner);
      const x = point.x;
      const y = point.y;
      const lower = 1 - THREE.MathUtils.smoothstep(y, -0.5, -0.12);
      const arch = 0.19 * Math.exp(-Math.pow(x / 0.19, 2));
      torsoPositions.setXYZ(i, x, y + arch * lower, point.z);
    }
    torsoGeometry.computeVertexNormals();
    geometries.push(torsoGeometry);
    const torso = new THREE.Mesh(torsoGeometry, chrome);
    torso.position.y = 0.56;
    body.add(torso);
    for (const side of [-1, 1]) {
      const armGeometry = new THREE.SphereGeometry(1, 40, 32);
      const positions = armGeometry.attributes.position;
      for (let i = 0; i < positions.count; i++) {
        const y = positions.getY(i);
        // Small mitten-like flippers, fuller at the bottom, tucked at the shoulder.
        positions.setXYZ(i,
          positions.getX(i) * (0.13 - y * 0.025),
          y * 0.205,
          positions.getZ(i) * 0.18);
      }
      armGeometry.computeVertexNormals();
      geometries.push(armGeometry);
      const arm = new THREE.Mesh(armGeometry, chrome);
      arm.position.set(side * 0.535, 0.82, 0.015);
      arm.rotation.z = side * 0.18;
      body.add(arm);
    }

    // The head sits directly on the body; its hidden pivot moves independently.
    const head = new THREE.Group();
    head.position.y = 1.04;
    scene.add(head);
    box(head, [1.73, 1.4, 1.13], 0.28, chrome, [0, 0.69, 0]);
    box(head, [1.48, 1.16, 0.13], 0.24, darkMetal, [0, 0.69, 0.555]);
    box(head, [1.37, 1.05, 0.12], 0.22, screen, [0, 0.69, 0.625]);
    for (const side of [-1, 1]) {
      box(head, [0.16, 0.45, 0.48], 0.075, darkMetal, [side * 0.88, 0.69, 0]);
      box(head, [0.08, 0.34, 0.36], 0.04, chrome, [side * 0.975, 0.69, 0]);
    }
    const eyes = new THREE.Group();
    head.add(eyes);
    const pupils: THREE.Mesh[] = [];
    for (const side of [-1, 1]) {
      pupils.push(box(eyes, [0.235, 0.32, 0.035], 0.065, eyeMaterial, [side * 0.255, 0.68, 0.704]));
      box(eyes, [0.29, 0.375, 0.012], 0.08, glowMaterial, [side * 0.255, 0.68, 0.699]);
    }
    const key = new THREE.DirectionalLight("#eff5ff", 4);
    key.position.set(-3, 5, 5);
    const edge = new THREE.DirectionalLight("#a8b8ff", 3);
    edge.position.set(3, 2, -2);
    const warm = new THREE.DirectionalLight("#ffe5d4", 1.2);
    warm.position.set(-4, 1, 0);
    scene.add(key, edge, warm, new THREE.HemisphereLight("#dbe6ff", "#33394d", 1.5));

    const shadowCanvas = document.createElement("canvas");
    shadowCanvas.width = shadowCanvas.height = 128;
    const context = shadowCanvas.getContext("2d")!;
    const gradient = context.createRadialGradient(64, 64, 0, 64, 64, 64);
    gradient.addColorStop(0, "rgba(12,18,30,0.35)");
    gradient.addColorStop(1, "rgba(12,18,30,0)");
    context.fillStyle = gradient;
    context.fillRect(0, 0, 128, 128);
    const shadowTexture = new THREE.CanvasTexture(shadowCanvas);
    const shadowMaterial = new THREE.MeshBasicMaterial({ map: shadowTexture, transparent: true, depthWrite: false });
    const shadowGeometry = new THREE.PlaneGeometry(2.5, 1.35);
    const shadow = new THREE.Mesh(shadowGeometry, shadowMaterial);
    shadow.rotation.x = -Math.PI / 2;
    shadow.position.y = 0.015;
    scene.add(shadow);

    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const touchScreen = matchMedia("(hover: none), (pointer: coarse)");
    let nextGlanceAt = 0;
    let visible = true;
    let frame = 0;
    let last = 0;
    let targetX = 0, targetY = 0;
    let nodAt = -10000;
    let nodStopAt = -10000;
    let nodOffset = 0;
    let nodVelocity = 0;
    let previousNodOffset = 0;
    let blinkAt = -10000;
    let activeControl: Element | null = null;
    const controls = ".hero-start .topic-entry input, .hero-start .topic-entry button";
    const syncTheme = () => {
      const dark = document.documentElement.dataset.theme !== "light";
      chrome.color.set(dark ? "#c2c8d7" : "#8c96aa");
      scene.environmentIntensity = dark ? 1.65 : 1.35;
      shadowMaterial.opacity = dark ? 0.65 : 1;
      draw();
    };
    const resize = () => {
      const { width, height } = canvas.getBoundingClientRect();
      if (!width || !height) return;
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      draw();
    };
    function draw() { renderer.render(scene, camera); }
    function tick(now: number) {
      frame = 0;
      if (!visible || document.hidden) return;
      const dt = last ? Math.min((now - last) / 1000, 0.05) : 1 / 60;
      last = now;
      const reduced = motion.matches;
      const mobile = touchScreen.matches;
      if (mobile && !reduced && now >= nextGlanceAt) {
        targetX = (Math.random() * 2 - 1) * 0.85;
        targetY = (Math.random() * 2 - 1) * 0.65;
        nextGlanceAt = now + 2200 + Math.random() * 2600;
      }
      const ease = 1 - Math.exp(-dt * (mobile ? 1.8 : 7));
      const elapsed = (now - nodAt) / 1000;
      // Smooth envelopes bring both the angle and its speed to rest.
      const nodding = elapsed >= 0 && elapsed < 1.6;
      const fadeIn = THREE.MathUtils.smootherstep(elapsed, 0, 0.18);
      const fadeOut = 1 - THREE.MathUtils.smootherstep(elapsed, 0.85, 1.6);
      const release = 1 - THREE.MathUtils.smootherstep((now - nodStopAt) / 1000, 0, 0.4);
      const nod = !reduced && !mobile && nodding
        ? Math.sin(elapsed * Math.PI * 5.2) * fadeIn * fadeOut * release * 0.4
        : 0;
      // A critically damped spring preserves momentum even when hover ends
      // or focus enters the input, instead of abruptly resetting the angle.
      const omega = 24;
      const displacement = nodOffset - nod;
      const springStep = (nodVelocity + omega * displacement) * dt;
      const decay = Math.exp(-omega * dt);
      nodOffset = nod + (displacement + springStep) * decay;
      nodVelocity = (nodVelocity - omega * springStep) * decay;
      if (reduced || mobile) { nodOffset = 0; nodVelocity = 0; }
      head.rotation.y += ((reduced ? 0 : targetX * 0.24) - head.rotation.y) * ease;
      const pitchEase = 1 - Math.exp(-dt * (mobile ? 1.8 : 7));
      // Smooth the tracking separately so the nod can retain its own velocity.
      const trackedPitch = head.rotation.x - previousNodOffset;
      head.rotation.x = trackedPitch + ((reduced ? 0 : -targetY * 0.13) - trackedPitch) * pitchEase + nodOffset;
      previousNodOffset = nodOffset;
      eyes.position.x += ((reduced ? 0 : targetX * 0.035) - eyes.position.x) * ease;
      const automaticPhase = (now / 1000) % 3;
      const clickPhase = (now - blinkAt) / 1000;
      const blinkPhase = clickPhase >= 0 && clickPhase < 0.2
        ? clickPhase
        : !reduced ? automaticPhase : 1;
      const blink = blinkPhase < 0.2 ? 1 - Math.sin(blinkPhase / 0.2 * Math.PI) * 0.95 : 1;
      pupils.forEach(eye => { eye.scale.y = blink; });
      draw();
      if (!reduced || clickPhase < 0.22) frame = requestAnimationFrame(tick);
    }
    function wake() {
      if (!frame && visible && !document.hidden) { last = 0; frame = requestAnimationFrame(tick); }
    }
    const pointer = (event: PointerEvent) => {
      if (event.pointerType === "touch" || touchScreen.matches) return;
      const rect = canvas.getBoundingClientRect();
      targetX = THREE.MathUtils.clamp((event.clientX - rect.left - rect.width / 2) / Math.max(rect.width, 1), -1, 1);
      targetY = THREE.MathUtils.clamp((rect.top + rect.height / 2 - event.clientY) / Math.max(rect.height, 1), -1, 1);
      const control = event.target instanceof Element ? event.target.closest(controls) : null;
      if (control && control !== activeControl && !document.activeElement?.matches(".hero-start .topic-entry input")) {
        nodAt = performance.now();
        nodStopAt = Infinity;
      }
      if (!control && activeControl) nodStopAt = performance.now();
      activeControl = control;
      wake();
    };
    const stopNod = (event: Event) => {
      if (event.target instanceof Element && event.target.closest(controls)) {
        nodStopAt = Math.min(nodStopAt, performance.now());
        wake();
      }
    };
    const blinkOnClick = () => { blinkAt = performance.now(); wake(); };
    const blinkOnKey = (event: KeyboardEvent) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); blinkOnClick(); }
    };
    canvas.addEventListener("click", blinkOnClick);
    canvas.addEventListener("keydown", blinkOnKey);
    const leave = () => { targetX = targetY = 0; activeControl = null; nodStopAt = performance.now(); };
    const visibility = () => { if (document.hidden) { cancelAnimationFrame(frame); frame = 0; } else wake(); };
    const observer = new IntersectionObserver(entries => {
      visible = entries[0].isIntersecting;
      if (visible) wake(); else { cancelAnimationFrame(frame); frame = 0; }
    });
    observer.observe(canvas);
    const sizes = new ResizeObserver(resize);
    sizes.observe(canvas);
    const themes = new MutationObserver(syncTheme);
    themes.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    window.addEventListener("pointermove", pointer, { passive: true });
    document.documentElement.addEventListener("pointerleave", leave);
    document.addEventListener("focusin", stopNod);
    document.addEventListener("pointerdown", stopNod, { passive: true });
    document.addEventListener("visibilitychange", visibility);
    motion.addEventListener("change", wake);
    touchScreen.addEventListener("change", wake);
    resize(); syncTheme(); wake();
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect(); sizes.disconnect(); themes.disconnect();
      canvas.removeEventListener("click", blinkOnClick);
      canvas.removeEventListener("keydown", blinkOnKey);
      window.removeEventListener("pointermove", pointer);
      document.documentElement.removeEventListener("pointerleave", leave);
      document.removeEventListener("focusin", stopNod);
      document.removeEventListener("pointerdown", stopNod);
      document.removeEventListener("visibilitychange", visibility);
      motion.removeEventListener("change", wake);
      touchScreen.removeEventListener("change", wake);
      geometries.forEach(geometry => geometry.dispose());
      materials.forEach(material => material.dispose());
      shadowGeometry.dispose(); shadowMaterial.dispose(); shadowTexture.dispose();
      environment.dispose(); pmrem.dispose(); renderer.dispose();
    };
  }, []);

  return failed ? (
    <div className="chrome-robot-fallback" role="img" aria-label="Робот-помощник"><span>▮ ▮</span></div>
  ) : <canvas ref={canvasRef} className="chrome-robot-canvas" role="button" tabIndex={0} aria-label="Робот-помощник — нажмите, чтобы он моргнул" />;
}
