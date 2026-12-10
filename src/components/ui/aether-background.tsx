import { useEffect, useRef } from "react";

// Light-flow shader adapted from the supplied Aether component.
const FRAGMENT = `#version 300 es
precision highp float;
out vec4 O;
uniform float time;
uniform float lightTheme;
uniform float fieldScale;
uniform float beamWidth;
uniform vec2 resolution;
#define FC gl_FragCoord.xy
#define R resolution
#define T time
#define S smoothstep
#define MN min(R.x,R.y)
float pattern(vec2 uv) {
  float d=.0;
  for (float i=.0; i<3.; i++) {
    uv.x+=sin(T*(1.+i)+uv.y*1.5)*.2;
    float distanceToRay = abs(uv.x);
    // Narrow the actual ray profile and suppress its long halo on phones.
    float halo = exp(-distanceToRay * (1. - beamWidth) * 8.);
    d+=.005 * beamWidth * halo / (max(distanceToRay,.001)*fieldScale);
  }
  return d;	
}
vec3 scene(vec2 uv) {
  vec3 col=vec3(0);
  uv=vec2(atan(uv.x,uv.y)*2./6.28318,-log(max(length(uv),.001))+T);
  for (float i=.0; i<3.; i++) {
    int k=int(mod(i,3.));
    col[k]+=pattern(uv+i*6.*beamWidth/MN);
  }
  return col;
}
void main() {
  vec2 uv=(FC-.5*R)/MN;
  vec3 col=vec3(0);
  uv.y+=R.x>R.y?.5:.5*(R.y/R.x);
  uv *= fieldScale;
  col+=scene(uv);
  col = 1. - exp(-max(col, vec3(0.)) * .65);
  vec3 dark = vec3(.012,.014,.018) + col * vec3(.72,.8,.94);
  // The same RGB light field on white: darken its core and retain the
  // original channel fringes instead of introducing a second rainbow palette.
  vec3 light = vec3(.96,.97,.985) - pow(col, vec3(.78)) * vec3(.72,.76,.82);
  O=vec4(mix(dark,light,lightTheme),1.);
}`;
const VERTEX = `#version 300 es
in vec2 position;
void main() { gl_Position = vec4(position, 0., 1.); }`;

export function AetherBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = canvasRef.current;
    const gl = canvas?.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "low-power" });
    if (!canvas || !gl) return;
    const shaders: WebGLShader[] = [];
    const compile = (type: number, source: string) => {
      const shader = gl.createShader(type);
      if (!shader) throw new Error("Shader unavailable");
      shaders.push(shader);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error("Shader compilation failed");
      return shader;
    };
    const program = gl.createProgram();
    const buffer = gl.createBuffer();
    if (!program || !buffer) { if (program) gl.deleteProgram(program); if (buffer) gl.deleteBuffer(buffer); return; }
    try {
      gl.attachShader(program, compile(gl.VERTEX_SHADER, VERTEX));
      gl.attachShader(program, compile(gl.FRAGMENT_SHADER, FRAGMENT));
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error("Shader link failed");
    } catch {
      shaders.forEach(shader => gl.deleteShader(shader));
      gl.deleteProgram(program); gl.deleteBuffer(buffer);
      return;
    }
    shaders.forEach(shader => gl.deleteShader(shader));
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,1,-1,-1,1,1,1,-1]), gl.STATIC_DRAW);
    const position = gl.getAttribLocation(program, "position");
    gl.enableVertexAttribArray(position);
    gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
    const resolution = gl.getUniformLocation(program, "resolution");
    const time = gl.getUniformLocation(program, "time");
    const theme = gl.getUniformLocation(program, "lightTheme");
    const fieldScale = gl.getUniformLocation(program, "fieldScale");
    const beamWidth = gl.getUniformLocation(program, "beamWidth");
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    let visible = false, frame = 0, last = 0, elapsed = 2.4;
    const draw = () => {
      gl.useProgram(program);
      gl.uniform2f(resolution, canvas.width, canvas.height);
      gl.uniform1f(time, elapsed);
      gl.uniform1f(fieldScale, canvas.clientWidth <= 680 ? 1.8 : 1);
      gl.uniform1f(beamWidth, canvas.clientWidth <= 680 ? .24 : 1);
      gl.uniform1f(theme, document.documentElement.dataset.theme === "light" ? 1 : 0);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    };
    const tick = (now: number) => {
      frame = 0;
      if (!visible || document.hidden || motion.matches) return;
      if (!last || now - last >= 1000 / 60) {
        elapsed += last ? Math.min((now - last) / 1000, .1) * .085 : 0;
        last = now;
        draw();
      }
      frame = requestAnimationFrame(tick);
    };
    const wake = () => {
      draw();
      if (!frame && visible && !document.hidden && !motion.matches) { last = 0; frame = requestAnimationFrame(tick); }
    };
    const fit = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.max(1, Math.round(canvas.clientWidth * dpr));
      canvas.height = Math.max(1, Math.round(canvas.clientHeight * dpr));
      gl.viewport(0, 0, canvas.width, canvas.height);
      wake();
    };
    const sizes = new ResizeObserver(fit);
    sizes.observe(canvas);
    const observer = new IntersectionObserver(entries => {
      visible = entries[0].isIntersecting;
      if (visible) wake(); else { cancelAnimationFrame(frame); frame = 0; }
    });
    observer.observe(canvas);
    const themes = new MutationObserver(wake);
    themes.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    document.addEventListener("visibilitychange", wake);
    motion.addEventListener("change", wake);
    fit();
    return () => {
      cancelAnimationFrame(frame);
      sizes.disconnect(); observer.disconnect(); themes.disconnect();
      document.removeEventListener("visibilitychange", wake);
      motion.removeEventListener("change", wake);
      gl.deleteBuffer(buffer); gl.deleteProgram(program);
    };
  }, []);
  return <canvas ref={canvasRef} className="aether-background" aria-hidden="true" />;
}
