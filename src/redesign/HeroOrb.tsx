import { memo, useEffect, useRef } from "react";
import type { Orb, Stroke } from "./liquid-orb";

const radiusRatio = .435;
const frameInterval = 1000 / 30;
const settleTime = 2700;
type OrbPointer = { x: number; y: number; touch: boolean };

export const HeroOrb = memo(function HeroOrb() {
  const orbRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const element = orbRef.current;
    const canvas = canvasRef.current;
    if (!element || !canvas) return;

    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    let orb: Orb | null = null;
    let requested = false;
    let disposed = false;
    let frame = 0;
    let lastFrame = 0;
    let lastMove = 0;
    let time = 0;
    let visible = true;
    let canvasSize = 0;
    let radius = 0;
    let pointer: OrbPointer | null = null;
    let previous: OrbPointer | null = null;
    let tiltX = 0;
    let tiltY = 0;

    const draw = () => {
      orb?.draw(time, canvasSize / 2, canvasSize / 2, radius, tiltX, tiltY);
    };
    const resize = () => {
      if (!orb) return;
      canvasSize = canvas.clientWidth;
      radius = element.clientWidth * radiusRatio;
      orb.layout(canvasSize, canvasSize);
      draw();
    };
    const stop = () => {
      cancelAnimationFrame(frame);
      frame = lastFrame = 0;
      previous = null;
    };
    const render = (now: number) => {
      frame = 0;
      if (!orb || !visible || document.hidden || motion.matches) return;
      const elapsed = now - lastFrame;
      if (!lastFrame || elapsed >= frameInterval - 1) {
        const dt = lastFrame ? Math.min(elapsed / 1000, .05) : 1 / 30;
        lastFrame = now;
        time += dt;
        let stroke: Stroke | null = null;
        if (pointer && previous) {
          const dx = pointer.x - previous.x;
          const dy = pointer.y - previous.y;
          const distance = Math.hypot(dx, dy);
          if (distance > .002 && distance < .9) {
            const speed = Math.min(1 / dt, 7 / distance);
            stroke = {
              ax: previous.x, ay: previous.y,
              bx: pointer.x, by: pointer.y,
              vx: dx * speed, vy: dy * speed,
              radius: pointer.touch ? .3 : .22,
              energy: Math.min(.3, distance * 1.1),
            };
          }
        }
        previous = pointer;
        const easing = 1 - Math.exp(-dt * 3);
        tiltX += ((pointer?.x ?? 0) * .22 - tiltX) * easing;
        tiltY += (-(pointer?.y ?? 0) * .16 - tiltY) * easing;
        orb.step(dt, stroke);
        draw();
      }
      if (now - lastMove < settleTime) frame = requestAnimationFrame(render);
      else stop();
    };
    const wake = () => {
      if (orb && !frame && visible && !document.hidden && !motion.matches) {
        frame = requestAnimationFrame(render);
      }
    };
    const move = (event: PointerEvent) => {
      if (motion.matches) return;
      const bounds = element.getBoundingClientRect();
      if (!bounds.width) return;
      const x = ((event.clientX - bounds.left) / bounds.width - .5) / radiusRatio;
      const y = (.5 - (event.clientY - bounds.top) / bounds.height) / radiusRatio;
      if (Math.hypot(x, y) > 1) {
        release();
        return;
      }
      pointer = { x, y, touch: event.pointerType === "touch" };
      lastMove = performance.now();
      if (!requested) {
        requested = true;
        void import("./liquid-orb").then(({ createOrb }) => {
          if (disposed) return;
          if (motion.matches) {
            requested = false;
            return;
          }
          orb = createOrb(canvas);
          if (!orb) return;
          resize();
          element.setAttribute("data-rendered", "");
          lastMove = performance.now();
          wake();
        }).catch(() => {
          // Keep the still frame available when WebGL cannot be loaded.
        });
      }
      wake();
    };
    const release = () => {
      if (!pointer) return;
      pointer = previous = null;
      lastMove = performance.now();
      wake();
    };
    const onMotion = () => {
      if (motion.matches) {
        stop();
        element.removeAttribute("data-rendered");
      } else if (orb) {
        element.setAttribute("data-rendered", "");
      }
    };
    const onLost = () => {
      stop();
      element.removeAttribute("data-rendered");
      orb?.dispose();
      orb = null;
    };

    const sizes = new ResizeObserver(resize);
    sizes.observe(element);
    const visibility = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (!visible) stop();
    });
    visibility.observe(element);
    const onVisibility = () => { if (document.hidden) stop(); };
    motion.addEventListener("change", onMotion);
    document.addEventListener("visibilitychange", onVisibility);
    element.addEventListener("pointermove", move);
    element.addEventListener("pointerleave", release);
    element.addEventListener("pointercancel", release);
    element.addEventListener("pointerup", release);
    canvas.addEventListener("webglcontextlost", onLost);

    return () => {
      disposed = true;
      stop();
      sizes.disconnect();
      visibility.disconnect();
      motion.removeEventListener("change", onMotion);
      document.removeEventListener("visibilitychange", onVisibility);
      element.removeEventListener("pointermove", move);
      element.removeEventListener("pointerleave", release);
      element.removeEventListener("pointercancel", release);
      element.removeEventListener("pointerup", release);
      canvas.removeEventListener("webglcontextlost", onLost);
      element.removeAttribute("data-rendered");
      orb?.dispose();
    };
  }, []);

  return (
    <div ref={orbRef} className="hero-liquid-orb" aria-hidden="true">
      <picture>
        <source media="(max-width: 560px)" srcSet={`${import.meta.env.BASE_URL}hero-orb-mobile.webp`} />
        <img src={`${import.meta.env.BASE_URL}hero-orb.webp`} width="960" height="960" alt="" fetchPriority="high" />
      </picture>
      <canvas ref={canvasRef} />
    </div>
  );
});
