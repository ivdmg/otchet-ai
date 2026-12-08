import { LiquidMetal, liquidMetalPresets } from "@paper-design/shaders-react";
import { useEffect, useState } from "react";
import "./workspace-glass.css";

function PlatinumShader() {
  const [speed, setSpeed] = useState<number | null>(null);

  useEffect(() => {
    const context = document.createElement("canvas").getContext("webgl2");
    if (!context) return;
    context.getExtension("WEBGL_lose_context")?.loseContext();

    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    const updateSpeed = () => setSpeed(preference.matches ? 0 : 1);
    updateSpeed();
    preference.addEventListener("change", updateSpeed);
    return () => preference.removeEventListener("change", updateSpeed);
  }, []);

  if (speed === null) return null;

  return (
    <LiquidMetal
      {...liquidMetalPresets[2].params}
      className="workspace-platinum-shader"
      speed={speed}
      minPixelRatio={1}
      maxPixelCount={950_000}
    />
  );
}

export function WorkspaceBackdrop() {
  return (
    <div className="workspace-backdrop" aria-hidden="true">
      <div className="workspace-platinum-track">
        <div className="workspace-platinum-bubble">
          <PlatinumShader />
        </div>
      </div>
    </div>
  );
}
