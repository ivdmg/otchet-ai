import { useEffect, useRef } from "react";

import "./hero-particles.css";

const desktopParticles = 52000;
const mobileParticles = 28000;

const vertexSource = `
attribute vec3 aDirection;
uniform float uTime;
uniform float uResolution;
uniform vec3 uPointer;
uniform vec3 uPulse;
uniform float uDark;
uniform float uMobile;
varying vec3 vColor;

// Resonant Core deformation, using the public Cymatic demo's preset values.
vec3 surface(vec3 direction) {
  const float energy = .65;
  const float waveDetail = .50;
  const float motion = .35;
  float phase = uTime * motion * 1.8;
  float latitude = acos(clamp(direction.y, -.99999, .99999));
  float longitude = atan(direction.z, direction.x);
  float mode = mix(3.0, 9.0, waveDetail);
  float latitudeWave = sin(mode * latitude + .8 * phase);
  float longitudeWave = cos(6.0 * longitude - .25 * phase);
  float belt = 1.0 - direction.y * direction.y;
  float interference = sin(8.0 * direction.x + 5.0 * direction.y - .9 * phase)
    * cos(7.0 * direction.z + .4 * phase);
  float displacement = latitudeWave * longitudeWave * belt + .38 * interference;
  return direction * (1.3 + .32 * energy * displacement);
}

vec3 rotate(vec3 point) {
  float yaw = uTime * .35 * 1.8 * .085;
  float pitch = -.16;
  vec3 spun = vec3(cos(yaw) * point.x + sin(yaw) * point.z, point.y,
    -sin(yaw) * point.x + cos(yaw) * point.z);
  return vec3(spun.x, cos(pitch) * spun.y - sin(pitch) * spun.z,
    sin(pitch) * spun.y + cos(pitch) * spun.z);
}

void main() {
  vec3 tangent = normalize(cross(abs(aDirection.y) > .97 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0), aDirection));
  vec3 bitangent = cross(aDirection, tangent);
  vec3 surfacePoint = surface(aDirection);
  vec3 normal = normalize(cross(
    surface(normalize(aDirection + .012 * tangent)) - surfacePoint,
    surface(normalize(aDirection + .012 * bitangent)) - surfacePoint
  ));
  vec3 point = rotate(surfacePoint);
  normal = rotate(normal);

  float perspective = 6.2 / (6.2 - point.z);
  vec2 screen = point.xy * perspective * .56;
  vec2 fromPointer = screen - uPointer.xy;
  float lens = exp(-dot(fromPointer, fromPointer) * 13.0) * uPointer.z;
  screen += fromPointer * lens * .52;

  // The click moves a highlight across the surface, leaving the geometry alone.
  float age = uPulse.z;
  float phase = min(age, 1.0);
  vec2 sweep = mix(uPulse.xy, -.65 * uPulse.xy + vec2(.2, -.14), phase);
  vec2 fromHighlight = screen - sweep;
  float sweepLight = exp(-dot(fromHighlight, fromHighlight) * 9.0);
  float ringOffset = (length(screen - uPulse.xy) - phase * 1.65) * 5.5;
  float lightWave = exp(-ringOffset * ringOffset);
  float envelope = smoothstep(0.0, .085, age) * (1.0 - smoothstep(.22, 1.0, age));

  float diffuse = max(0.0, dot(normal, normalize(vec3(-.55, .7, .85))));
  float specular = pow(max(0.0, dot(normal, normalize(vec3(-.30, .43, 1.0)))), 17.0);
  vec3 sweepDirection = normalize(vec3(sweep - screen, .6));
  float movingSpecular = pow(max(0.0, dot(normal, sweepDirection)), 5.0);
  float shimmer = lens * .09
    + envelope * (.28 * sweepLight + .24 * lightWave) * (.37 + .63 * movingSpecular);
  vec3 shadow = mix(vec3(.31, .13, .063), vec3(.37, .16, .086), uDark);
  vec3 copper = vec3(.97, .57, .30);
  vColor = mix(shadow, copper, .22 + diffuse * .68) + specular * vec3(.15, .13, .08)
    + shimmer * vec3(1.0, .72, .43);

  gl_Position = vec4(screen, -point.z * .45, 1.0);
  gl_PointSize = max(1.0, uResolution * mix(.0077, .0105, uMobile) * perspective * (1.0 + .3 * lens));
}
`;

const fragmentSource = `
precision mediump float;
varying vec3 vColor;
void main() {
  vec2 uv = gl_PointCoord * 2.0 - 1.0;
  float radius = length(uv);
  if (radius > 1.0) discard;
  float dome = sqrt(max(0.0, 1.0 - dot(uv, uv)));
  vec3 beadNormal = vec3(uv.x, -uv.y, dome);
  float beadLight = max(0.0, dot(beadNormal, normalize(vec3(-.45, .55, .85))));
  float beadSpecular = pow(max(0.0, dot(beadNormal, normalize(vec3(-.25, .3, 1.0)))), 18.0);
  vec3 beadColor = vColor * (.55 + .45 * beadLight) + vColor * beadSpecular * .20;
  gl_FragColor = vec4(beadColor, 1.0 - smoothstep(.8, 1.0, radius));
}
`;

function particleDirections(particleCount: number) {
  const directions = new Float32Array(particleCount * 3);
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));
  for (let index = 0; index < particleCount; index++) {
    const y = 1 - 2 * (index + 0.5) / particleCount;
    const radius = Math.sqrt(1 - y * y);
    const angle = goldenAngle * index;
    directions.set([radius * Math.cos(angle), y, radius * Math.sin(angle)], index * 3);
  }
  return directions;
}

export function HeroParticles({ theme }: { theme: "dark" | "light" }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const button = buttonRef.current;
    const gl = canvas?.getContext("webgl", { alpha: true, antialias: true });
    if (!canvas || !button || !gl) return;

    const vertex = gl.createShader(gl.VERTEX_SHADER);
    const fragment = gl.createShader(gl.FRAGMENT_SHADER);
    const program = gl.createProgram();
    const buffer = gl.createBuffer();
    const dispose = () => {
      gl.deleteShader(vertex);
      gl.deleteShader(fragment);
      gl.deleteProgram(program);
      gl.deleteBuffer(buffer);
    };
    if (!vertex || !fragment || !program || !buffer) return dispose;

    gl.shaderSource(vertex, vertexSource);
    gl.shaderSource(fragment, fragmentSource);
    gl.compileShader(vertex);
    gl.compileShader(fragment);
    gl.attachShader(program, vertex);
    gl.attachShader(program, fragment);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return dispose;

    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    const compact = matchMedia("(max-width: 800px)");
    let particleCount = 0;
    const updateDensity = () => {
      particleCount = compact.matches ? mobileParticles : desktopParticles;
      gl.bufferData(gl.ARRAY_BUFFER, particleDirections(particleCount), gl.STATIC_DRAW);
      gl.uniform1f(gl.getUniformLocation(program, "uMobile"), compact.matches ? 1 : 0);
    };
    updateDensity();
    const direction = gl.getAttribLocation(program, "aDirection");
    gl.vertexAttribPointer(direction, 3, gl.FLOAT, false, 0, 0);
    gl.enableVertexAttribArray(direction);
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

    const timeUniform = gl.getUniformLocation(program, "uTime");
    const resolutionUniform = gl.getUniformLocation(program, "uResolution");
    const pointerUniform = gl.getUniformLocation(program, "uPointer");
    const pulseUniform = gl.getUniformLocation(program, "uPulse");
    gl.uniform1f(gl.getUniformLocation(program, "uDark"), theme === "dark" ? 1 : 0);

    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
    const pointer = { x: 0, y: 0, weight: 0 };
    const target = { x: 0, y: 0, weight: 0 };
    const pulse = { x: 0, y: 0, at: -Infinity };
    let visible = false;
    let frame = 0;
    let previous = 0;
    let time = 0;

    const draw = () => {
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniform1f(timeUniform, reducedMotion.matches ? 1 : time);
      gl.uniform1f(resolutionUniform, canvas.width);
      gl.uniform3f(pointerUniform, pointer.x, pointer.y, reducedMotion.matches ? 0 : pointer.weight);
      gl.uniform3f(pulseUniform, pulse.x, pulse.y, reducedMotion.matches ? 5 : Math.min(5, time - pulse.at));
      gl.drawArrays(gl.POINTS, 0, particleCount);
      button.dataset.ready = "";
    };
    const tick = (now: number) => {
      const delta = Math.min(0.05, (now - previous) / 1000);
      previous = now;
      time += delta;
      const ease = 1 - Math.exp(-delta * 16);
      pointer.x += (target.x - pointer.x) * ease;
      pointer.y += (target.y - pointer.y) * ease;
      pointer.weight += (target.weight - pointer.weight) * ease;
      draw();
      frame = requestAnimationFrame(tick);
    };
    const sync = () => {
      cancelAnimationFrame(frame);
      if (!visible || document.hidden) return;
      draw();
      if (reducedMotion.matches) return;
      previous = performance.now();
      frame = requestAnimationFrame(tick);
    };
    const resize = () => {
      const size = Math.max(1, Math.round(canvas.clientWidth * Math.min(devicePixelRatio, 1.75)));
      canvas.width = canvas.height = size;
      gl.viewport(0, 0, size, size);
      draw();
    };
    const locate = (event: MouseEvent) => {
      const bounds = canvas.getBoundingClientRect();
      return {
        x: 2 * (event.clientX - bounds.left) / bounds.width - 1,
        y: 1 - 2 * (event.clientY - bounds.top) / bounds.height,
      };
    };
    const move = (event: PointerEvent) => {
      if (event.pointerType !== "touch") Object.assign(target, locate(event), { weight: 1 });
    };
    const leave = () => { target.weight = 0; };
    const click = (event: MouseEvent) => {
      Object.assign(pulse, event.detail ? locate(event) : { x: 0, y: 0 }, { at: time });
    };

    const sizeObserver = new ResizeObserver(resize);
    const visibilityObserver = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      sync();
    });
    const resizeDensity = () => {
      updateDensity();
      draw();
    };
    compact.addEventListener("change", resizeDensity);
    sizeObserver.observe(canvas);
    visibilityObserver.observe(canvas);
    reducedMotion.addEventListener("change", sync);
    document.addEventListener("visibilitychange", sync);
    button.addEventListener("pointermove", move);
    button.addEventListener("pointerleave", leave);
    button.addEventListener("click", click);
    resize();
    return () => {
      cancelAnimationFrame(frame);
      visibilityObserver.disconnect();
      sizeObserver.disconnect();
      compact.removeEventListener("change", resizeDensity);
      reducedMotion.removeEventListener("change", sync);
      document.removeEventListener("visibilitychange", sync);
      button.removeEventListener("pointermove", move);
      button.removeEventListener("pointerleave", leave);
      button.removeEventListener("click", click);
      delete button.dataset.ready;
      dispose();
    };
  }, [theme]);

  return (
    <div className="hero-particle-scene">
      <button type="button" className="hero-particle-orb" ref={buttonRef} aria-label="Запустить световой блик на орбе">
        <canvas ref={canvasRef} aria-hidden="true" />
      </button>
    </div>
  );
}
