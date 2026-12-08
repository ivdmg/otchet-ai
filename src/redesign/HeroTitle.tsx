import { useLayoutEffect, useRef } from "react";
import "./hero-title.css";

const titleText = "Генерация учебных работ";
const duration = 2050;

function interpolateCurve(start: number, bend: number, end: number, progress: number) {
  const remaining = 1 - progress;
  return remaining * remaining * start + 2 * remaining * progress * bend + progress * progress * end;
}

export function HeroTitle({ theme }: { theme: "dark" | "light" }) {
  const titleRef = useRef<HTMLHeadingElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const initialTheme = useRef(theme);

  useLayoutEffect(() => {
    const title = titleRef.current;
    const canvas = canvasRef.current;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (!title || !canvas || motion.matches) return;

    const context = canvas.getContext("2d");
    const mask = document.createElement("canvas");
    const maskContext = mask.getContext("2d", { willReadFrequently: true });
    if (!context || !maskContext) return;

    const bounds = title.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    mask.width = Math.ceil(bounds.width);
    mask.height = Math.ceil(bounds.height);
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
    const fieldWidth = document.documentElement.clientWidth;
    const marginY = Math.max(96, bounds.height * .8);
    const fieldHeight = bounds.height + 2 * marginY;
    canvas.style.left = `${-bounds.left}px`;
    canvas.style.top = `${-marginY}px`;
    canvas.style.width = `${fieldWidth}px`;
    canvas.style.height = `${fieldHeight}px`;
    canvas.width = Math.ceil(fieldWidth * pixelRatio);
    canvas.height = Math.ceil(fieldHeight * pixelRatio);
    context.scale(pixelRatio, pixelRatio);

    for (const word of title.querySelectorAll<HTMLSpanElement>(".hero-title-word")) {
      const style = getComputedStyle(word);
      const rect = word.getBoundingClientRect();
      maskContext.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
      maskContext.textBaseline = "middle";
      maskContext.fillText(word.textContent || "", rect.left - bounds.left, rect.top - bounds.top + rect.height / 2, rect.width);
    }

    const pixels = maskContext.getImageData(0, 0, mask.width, mask.height).data;
    const particles = [];
    const spacing = Math.max(3, Math.round(Math.sqrt(mask.width * mask.height / 8500)));
    for (let y = 0; y < mask.height; y += spacing) {
      for (let x = 0; x < mask.width; x += spacing) {
        if (pixels[(y * mask.width + x) * 4 + 3] < 128) continue;
        const targetX = bounds.left + x;
        const targetY = marginY + y;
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
          radius: .55 + Math.random() * 1.65,
          delay: (1 - x / bounds.width) * .16 + Math.random() * .18,
        });
      }
    }
    if (!particles.length) return;

    let frame = 0;
    const start = performance.now();
    const stop = () => {
      cancelAnimationFrame(frame);
      title.removeAttribute("data-particle-reveal");
      context.clearRect(0, 0, fieldWidth, fieldHeight);
    };
    const render = (time: number) => {
      const elapsed = (time - start) / duration;
      if (elapsed >= 1) {
        stop();
        return;
      }
      context.clearRect(0, 0, fieldWidth, fieldHeight);
      context.fillStyle = initialTheme.current === "dark" ? "#edf1f8" : "#5e697a";
      for (const particle of particles) {
        const progress = (elapsed - particle.delay) / .65;
        if (progress <= 0 || progress >= 1) continue;
        const travel = progress * progress * (3 - 2 * progress);
        context.globalAlpha = Math.min(1, progress / .24, (1 - progress) / .25) * .84;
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
      frame = requestAnimationFrame(render);
    };

    title.setAttribute("data-particle-reveal", "");
    frame = requestAnimationFrame(render);
    motion.addEventListener("change", stop);
    window.addEventListener("resize", stop);
    return () => {
      motion.removeEventListener("change", stop);
      window.removeEventListener("resize", stop);
      stop();
    };
  }, []);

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
}
