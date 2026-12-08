import { memo, useLayoutEffect, useRef } from "react";
import "./hero-title.css";

const titleText = "Курсовая за пять минут";
const frameInterval = 1000 / 30;
const maskPadding = 12;

function smoothStep(value: number) {
  const progress = Math.min(1, Math.max(0, value));
  return progress * progress * (3 - 2 * progress);
}

function interpolateCurve(start: number, bend: number, end: number, progress: number) {
  const remaining = 1 - progress;
  return remaining * remaining * start + 2 * remaining * progress * bend + progress * progress * end;
}

export const HeroTitle = memo(function HeroTitle({ animate }: { animate: boolean }) {
  const titleRef = useRef<HTMLHeadingElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useLayoutEffect(() => {
    const title = titleRef.current;
    const canvas = canvasRef.current;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (!animate || !title || !canvas || motion.matches) return;

    const context = canvas.getContext("2d");
    const mask = document.createElement("canvas");
    const maskContext = mask.getContext("2d", { willReadFrequently: true });
    if (!context || !maskContext) return;

    const bounds = title.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    mask.width = Math.ceil(bounds.width + 2 * maskPadding);
    mask.height = Math.ceil(bounds.height + 2 * maskPadding);
    const fieldWidth = document.documentElement.clientWidth;
    const marginY = Math.max(96, bounds.height * .8);
    const fieldHeight = bounds.height + 2 * marginY;
    canvas.style.left = `${-bounds.left}px`;
    canvas.style.top = `${-marginY}px`;
    canvas.style.width = `${fieldWidth}px`;
    canvas.style.height = `${fieldHeight}px`;
    canvas.width = Math.ceil(fieldWidth);
    canvas.height = Math.ceil(fieldHeight);

    for (const word of title.querySelectorAll<HTMLSpanElement>(".hero-title-word")) {
      const style = getComputedStyle(word);
      const rect = word.getBoundingClientRect();
      maskContext.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
      if ("letterSpacing" in maskContext) maskContext.letterSpacing = style.letterSpacing;
      maskContext.textBaseline = "alphabetic";
      const text = word.textContent || "";
      const metrics = maskContext.measureText(text);
      const baseline = rect.top - bounds.top + (rect.height + metrics.fontBoundingBoxAscent - metrics.fontBoundingBoxDescent) / 2;
      maskContext.fillText(text, maskPadding + rect.left - bounds.left, maskPadding + baseline, rect.width);
    }

    const pixels = maskContext.getImageData(0, 0, mask.width, mask.height).data;
    const particles = [];
    const spacing = Math.max(2, Math.round(Math.sqrt(mask.width * bounds.height / 6500)));
    for (let y = 0; y < mask.height; y += spacing) {
      for (let x = 0; x < mask.width; x += spacing) {
        if (pixels[(y * mask.width + x) * 4 + 3] < 128) continue;
        const targetX = bounds.left + x - maskPadding;
        const targetY = marginY + y - maskPadding;
        const sideways = Math.random() < .62 ? -1 : 1;
        const vertical = Math.random() < .5 ? -1 : 1;
        const availableX = sideways < 0 ? targetX - 10 : fieldWidth - targetX - 10;
        const spreadX = Math.max(0, Math.min(availableX, fieldWidth * .32, 235));
        particles.push({
          targetX,
          targetY,
          originX: targetX + sideways * spreadX * (.38 + Math.random() * .62),
          originY: targetY + vertical * (22 + Math.random() * marginY * .72),
          bendX: targetX + sideways * spreadX * (.08 + Math.random() * .26),
          bendY: targetY - vertical * (12 + Math.random() * 42),
          radius: .75 + Math.random() * 1.65,
          delay: (1 - x / mask.width) * .19 + Math.random() * .16,
        });
      }
    }
    if (!particles.length) return;

    let frame = 0;
    let lastFrame = -Infinity;
    const stop = () => {
      cancelAnimationFrame(frame);
      title.removeAttribute("data-particle-reveal");
      canvas.width = canvas.height = 1;
    };
    title.setAttribute("data-particle-reveal", "");
    const animation = title.querySelector(".hero-title-line")?.getAnimations()[0];
    const timing = animation?.effect?.getTiming();
    if (!animation || !timing || typeof timing.duration !== "number") {
      stop();
      return;
    }
    const duration = timing.duration;
    const render = (time: number) => {
      const elapsed = (Number(animation.currentTime) - timing.delay) / duration;
      if (elapsed >= 1) {
        stop();
        return;
      }
      frame = requestAnimationFrame(render);
      if (elapsed <= 0 || time - lastFrame < frameInterval - 1) return;
      lastFrame = time;
      context.clearRect(0, 0, fieldWidth, fieldHeight);
      context.fillStyle = document.documentElement.dataset.theme !== "light" ? "#edf1f8" : "#35241e";
      for (const particle of particles) {
        const age = elapsed - particle.delay;
        if (age <= 0) continue;
        const travel = smoothStep(age / .59);
        const fadeIn = smoothStep(age / .25);
        const fadeOut = smoothStep((1 - elapsed) / .30);
        context.globalAlpha = fadeIn * fadeOut * .94;
        context.beginPath();
        context.arc(
          interpolateCurve(particle.originX, particle.bendX, particle.targetX, travel),
          interpolateCurve(particle.originY, particle.bendY, particle.targetY, travel),
          particle.radius * (1 - travel * .38),
          0,
          2 * Math.PI,
        );
        context.fill();
      }
    };

    frame = requestAnimationFrame(render);
    const onResize = () => {
      if (document.documentElement.clientWidth !== fieldWidth) stop();
    };
    motion.addEventListener("change", stop);
    window.addEventListener("resize", onResize);
    return () => {
      motion.removeEventListener("change", stop);
      window.removeEventListener("resize", onResize);
      stop();
    };
  }, [animate]);

  return (
    <h1 className="landing-particle-title" ref={titleRef}>
      <span className="hero-title-line">
        {titleText.split(" ").map((word, index) => (
          <span className="hero-title-word" key={word}>{index > 0 && " "}{word}</span>
        ))}
      </span>
      <canvas ref={canvasRef} className="hero-title-particles" aria-hidden="true" />
    </h1>
  );
});
