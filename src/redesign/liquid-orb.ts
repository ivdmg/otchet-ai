import {
  Camera,
  DataTexture,
  HalfFloatType,
  LinearFilter,
  LinearSRGBColorSpace,
  Matrix3,
  Matrix4,
  Mesh,
  PerspectiveCamera,
  PlaneGeometry,
  RGBAFormat,
  Scene,
  ShaderMaterial,
  SphereGeometry,
  Vector2,
  Vector3,
  WebGLRenderTarget,
  WebGLRenderer,
  type Texture,
} from "three";

const NOISE = /* glsl */ `
vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
vec4 mod289(vec4 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
vec4 permute(vec4 x) { return mod289(((x * 34.0) + 1.0) * x); }
vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }
float snoise(vec3 v) {
  const vec2 C = vec2(1.0 / 6.0, 1.0 / 3.0);
  const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
  vec3 i = floor(v + dot(v, C.yyy));
  vec3 x0 = v - i + dot(i, C.xxx);
  vec3 g = step(x0.yzx, x0.xyz);
  vec3 l = 1.0 - g;
  vec3 i1 = min(g.xyz, l.zxy);
  vec3 i2 = max(g.xyz, l.zxy);
  vec3 x1 = x0 - i1 + C.xxx;
  vec3 x2 = x0 - i2 + C.yyy;
  vec3 x3 = x0 - D.yyy;
  i = mod289(i);
  vec4 p = permute(permute(permute(i.z + vec4(0.0, i1.z, i2.z, 1.0))
    + i.y + vec4(0.0, i1.y, i2.y, 1.0)) + i.x + vec4(0.0, i1.x, i2.x, 1.0));
  float n_ = 0.142857142857;
  vec3 ns = n_ * D.wyz - D.xzx;
  vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
  vec4 x_ = floor(j * ns.z);
  vec4 y_ = floor(j - 7.0 * x_);
  vec4 x = x_ * ns.x + ns.yyyy;
  vec4 y = y_ * ns.x + ns.yyyy;
  vec4 h = 1.0 - abs(x) - abs(y);
  vec4 b0 = vec4(x.xy, y.xy);
  vec4 b1 = vec4(x.zw, y.zw);
  vec4 s0 = floor(b0) * 2.0 + 1.0;
  vec4 s1 = floor(b1) * 2.0 + 1.0;
  vec4 sh = -step(h, vec4(0.0));
  vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
  vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
  vec3 p0 = vec3(a0.xy, h.x);
  vec3 p1 = vec3(a0.zw, h.y);
  vec3 p2 = vec3(a1.xy, h.z);
  vec3 p3 = vec3(a1.zw, h.w);
  vec4 norm = taylorInvSqrt(vec4(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3)));
  p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
  vec4 m = max(0.6 - vec4(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), 0.0);
  m = m * m;
  return 42.0 * dot(m * m, vec4(dot(p0, x0), dot(p1, x1), dot(p2, x2), dot(p3, x3)));
}
`;

// Half width of the fluid grid in orb radii, so the flow reaches past the rim.
const SPAN = 1.5;
const SIM = 96;
const JACOBI = 10;

const COMMON = /* glsl */ `
const float SPAN = ${SPAN.toFixed(2)};
`;

const SWELL = /* glsl */ `
uniform float uTime;
// Two low octaves only, higher ones produce spikes.
float swell(vec3 n) {
  return snoise(n * 0.9 + vec3(0.0, uTime * 0.1, uTime * 0.06));
}
`;

const VERTEX = /* glsl */ `
uniform float uAmp;
uniform sampler2D uFlow;
uniform vec2 uCenter;
uniform float uScale;
uniform float uPull;
varying vec3 vNormal;
varying vec3 vWorld;
varying vec2 vDisc;
${COMMON}
${NOISE}
${SWELL}
float field(vec3 n) {
  return swell(n) * 0.82 + snoise(n * 1.7 + vec3(uTime * 0.08, 0.0, -uTime * 0.05)) * 0.18;
}
void main() {
  vec3 n = normalize(position);
  vec3 helper = abs(n.y) < 0.99 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
  vec3 t = normalize(cross(n, helper));
  vec3 b = normalize(cross(n, t));
  float e = 0.012;
  vec3 n1 = normalize(n + t * e);
  vec3 n2 = normalize(n + b * e);
  float f0 = field(n);
  vec3 p0 = n * (1.0 + uAmp * f0);
  vec3 p1 = n1 * (1.0 + uAmp * field(n1));
  vec3 p2 = n2 * (1.0 + uAmp * field(n2));
  // Normal from displaced neighbours, otherwise lighting ignores the swell.
  vec3 dn = normalize(cross(p1 - p0, p2 - p0));
  if (dot(dn, n) < 0.0) dn = -dn;
  vec4 world = modelMatrix * vec4(p0, 1.0);
  vec2 q = (world.xy - uCenter) / uScale;
  vDisc = q;
  vec2 fuv = q / (2.0 * SPAN) + 0.5;
  // Wide average, a single tap creases the outline where a stroke ends.
  const float o = 0.035;
  vec4 flow = (texture2D(uFlow, fuv) * 2.0
    + texture2D(uFlow, fuv + vec2(o, 0.0)) + texture2D(uFlow, fuv - vec2(o, 0.0))
    + texture2D(uFlow, fuv + vec2(0.0, o)) + texture2D(uFlow, fuv - vec2(0.0, o))) / 6.0;
  // flow.xy points back to where the material came from, so the surface
  // moves the other way. Stirred areas swell a little.
  vec2 push = q * flow.z * 0.05 - flow.xy * uPull;
  world.xy += push * min(1.0, 0.13 / (length(push) + 1e-5)) * uScale;
  vWorld = world.xyz;
  vNormal = normalize(mat3(modelMatrix) * dn);
  gl_Position = projectionMatrix * viewMatrix * world;
}
`;

const FRAGMENT = /* glsl */ `
uniform vec3 uLight;
uniform float uShift;
uniform sampler2D uFlow;
uniform mat3 uToObject;
varying vec3 vNormal;
varying vec3 vWorld;
varying vec2 vDisc;
${COMMON}
${NOISE}
${SWELL}

// Closed warm ramp instead of a full spectrum, never reaches green or blue.
vec3 film(float s) {
  s = fract(s) * 5.0;
  vec3 c0 = vec3(0.97, 0.44, 0.15);
  vec3 c1 = vec3(1.00, 0.56, 0.20);
  vec3 c2 = vec3(0.90, 0.36, 0.10);
  vec3 c3 = vec3(0.65, 0.19, 0.055);
  vec3 c4 = vec3(0.84, 0.30, 0.075);
  float f = fract(s);
  f = f * f * (3.0 - 2.0 * f);
  if (s < 1.0) return mix(c0, c1, f);
  if (s < 2.0) return mix(c1, c2, f);
  if (s < 3.0) return mix(c2, c3, f);
  if (s < 4.0) return mix(c3, c4, f);
  return mix(c4, c0, f);
}

// Front hemisphere point under a disc position, clamped inside the rim.
vec3 cap(vec2 q) {
  float l = length(q);
  if (l > 0.995) q *= 0.995 / l;
  return vec3(q, sqrt(max(0.0, 1.0 - dot(q, q))));
}

void main() {
  vec4 flow = texture2D(uFlow, vDisc / (2.0 * SPAN) + 0.5);
  float stir = clamp(flow.z, 0.0, 1.0);
  // Colour and highlights are read where the flow carried this point from,
  // so rim colour gets dragged across the face.
  vec3 home = cap(vDisc + flow.xy);
  vec3 N = normalize(vNormal);
  vec3 Nc = normalize(N + home - cap(vDisc));
  vec3 V = normalize(cameraPosition - vWorld);
  float edge = 1.0 - clamp(dot(N, V), 0.0, 1.0);
  float edgeC = 1.0 - clamp(dot(Nc, V), 0.0, 1.0);

  vec3 L = normalize(uLight);
  vec3 L2 = normalize(vec3(-0.7, -0.45, 0.55));
  float wrap = dot(Nc, L) * 0.5 + 0.5;

  vec3 source = uToObject * home;
  float thickness = swell(source) * 0.35 + edgeC * 0.95
    + dot(Nc, vec3(0.25, 0.55, 0.2)) * 0.18 + uTime * 0.012 + uShift + stir * 0.3;
  // Finer bands only where stirred, the base pattern is too wide to show
  // the swirl on its own.
  if (stir > 0.01) thickness += snoise(source * 2.6 + vec3(0.0, uTime * 0.05, 0.0)) * stir * 0.28;
  // Channels sampled slightly apart along the smear, max a third of one ramp
  // step so the fringe stays inside the warm range.
  float spread = min(0.065, length(flow.xy) * 0.1 + stir * 0.035);
  vec3 tint = vec3(
    film(thickness - spread).r,
    film(thickness).g,
    film(thickness + spread).b
  );

  vec3 amber = vec3(0.88, 0.34, 0.087) * (0.57 + 0.43 * wrap);
  // Tint at the rim, the shaded half and wherever the flow is stirred.
  float amount = smoothstep(0.05, 0.8, edgeC) * 0.9 + (1.0 - wrap) * 0.35 + stir * 0.7;
  vec3 col = mix(amber, tint * (0.68 + 0.32 * wrap), clamp(amount, 0.0, 0.92));

  col *= 0.49 + 0.51 * smoothstep(-0.95, 0.58, vDisc.y);

  vec3 H = normalize(L + V);
  float nh = max(dot(Nc, H), 0.0);
  float spec = pow(nh, 68.0) * 0.25 + pow(nh, 10.0) * 0.12;
  float spec2 = pow(max(dot(Nc, normalize(L2 + V)), 0.0), 26.0) * 0.18;
  col += vec3(1.0, 0.49, 0.16) * spec + vec3(0.45, 0.17, 0.043) * spec2;

  // The transparent rim blends with either page theme.
  float rim = smoothstep(0.78, 1.0, edge);
  gl_FragColor = vec4(min(col, vec3(1.0)), 1.0 - rim * 0.84);
}
`;

/* ---------- fluid passes, all on a SIM x SIM grid in disc space ---------- */

const SIM_VERTEX = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}
`;

const SPLAT = /* glsl */ `
uniform sampler2D uSrc;
uniform vec2 uA;
uniform vec2 uB;
uniform vec2 uVel;
uniform float uRadius;
uniform float uMix;
uniform float uEnergy;
varying vec2 vUv;
void main() {
  vec2 p = (vUv - 0.5) * 2.0 * SPAN;
  vec2 ab = uB - uA;
  float t = clamp(dot(p - uA, ab) / max(dot(ab, ab), 1e-6), 0.0, 1.0);
  vec2 off = p - uA - ab * t;
  float g = exp(-dot(off, off) / (uRadius * uRadius));
  vec4 c = texture2D(uSrc, vUv);
  // Liquid under the pointer takes its velocity, adding force instead
  // would keep accelerating on slow drags.
  c.xy = mix(c.xy, uVel, g * uMix);
  c.z = min(1.2, c.z + uEnergy * g);
  gl_FragColor = c;
}
`;

const CURL = /* glsl */ `
uniform sampler2D uVel;
uniform vec2 uTexel;
varying vec2 vUv;
void main() {
  float l = texture2D(uVel, vUv - vec2(uTexel.x, 0.0)).y;
  float r = texture2D(uVel, vUv + vec2(uTexel.x, 0.0)).y;
  float b = texture2D(uVel, vUv - vec2(0.0, uTexel.y)).x;
  float t = texture2D(uVel, vUv + vec2(0.0, uTexel.y)).x;
  gl_FragColor = vec4(0.5 * (r - l - t + b), 0.0, 0.0, 1.0);
}
`;

const VORTICITY = /* glsl */ `
uniform sampler2D uVel;
uniform sampler2D uCurl;
uniform vec2 uTexel;
uniform float uDt;
uniform float uSwirl;
varying vec2 vUv;
void main() {
  float l = abs(texture2D(uCurl, vUv - vec2(uTexel.x, 0.0)).x);
  float r = abs(texture2D(uCurl, vUv + vec2(uTexel.x, 0.0)).x);
  float b = abs(texture2D(uCurl, vUv - vec2(0.0, uTexel.y)).x);
  float t = abs(texture2D(uCurl, vUv + vec2(0.0, uTexel.y)).x);
  float c = texture2D(uCurl, vUv).x;
  vec2 force = vec2(t - b, l - r);
  force *= uSwirl * c / (length(force) + 1e-4);
  vec2 v = texture2D(uVel, vUv).xy + force * uDt;
  gl_FragColor = vec4(clamp(v, -8.0, 8.0), 0.0, 1.0);
}
`;

const DIVERGENCE = /* glsl */ `
uniform sampler2D uVel;
uniform vec2 uTexel;
varying vec2 vUv;
void main() {
  float l = texture2D(uVel, vUv - vec2(uTexel.x, 0.0)).x;
  float r = texture2D(uVel, vUv + vec2(uTexel.x, 0.0)).x;
  float b = texture2D(uVel, vUv - vec2(0.0, uTexel.y)).y;
  float t = texture2D(uVel, vUv + vec2(0.0, uTexel.y)).y;
  gl_FragColor = vec4(0.5 * (r - l + t - b), 0.0, 0.0, 1.0);
}
`;

const PRESSURE = /* glsl */ `
uniform sampler2D uPressure;
uniform sampler2D uDivergence;
uniform vec2 uTexel;
varying vec2 vUv;
void main() {
  float l = texture2D(uPressure, vUv - vec2(uTexel.x, 0.0)).x;
  float r = texture2D(uPressure, vUv + vec2(uTexel.x, 0.0)).x;
  float b = texture2D(uPressure, vUv - vec2(0.0, uTexel.y)).x;
  float t = texture2D(uPressure, vUv + vec2(0.0, uTexel.y)).x;
  float d = texture2D(uDivergence, vUv).x;
  gl_FragColor = vec4((l + r + b + t - d) * 0.25, 0.0, 0.0, 1.0);
}
`;

const GRADIENT = /* glsl */ `
uniform sampler2D uVel;
uniform sampler2D uPressure;
uniform vec2 uTexel;
varying vec2 vUv;
void main() {
  float l = texture2D(uPressure, vUv - vec2(uTexel.x, 0.0)).x;
  float r = texture2D(uPressure, vUv + vec2(uTexel.x, 0.0)).x;
  float b = texture2D(uPressure, vUv - vec2(0.0, uTexel.y)).x;
  float t = texture2D(uPressure, vUv + vec2(0.0, uTexel.y)).x;
  vec2 v = texture2D(uVel, vUv).xy - 0.5 * vec2(r - l, t - b);
  gl_FragColor = vec4(v, 0.0, 1.0);
}
`;

const ADVECT_VELOCITY = /* glsl */ `
uniform sampler2D uVel;
uniform float uDt;
uniform float uKeep;
varying vec2 vUv;
void main() {
  vec2 v = texture2D(uVel, vUv).xy;
  vec2 moved = texture2D(uVel, vUv - v * uDt / (2.0 * SPAN)).xy * uKeep;
  // Fade out at the grid border, clamped edge texels would feed back.
  vec2 e = smoothstep(0.0, 0.1, vUv) * smoothstep(0.0, 0.1, 1.0 - vUv);
  gl_FragColor = vec4(moved * e.x * e.y, 0.0, 1.0);
}
`;

// xy: offset back to the source point, z: stir amount.
const ADVECT_FLOW = /* glsl */ `
uniform sampler2D uVel;
uniform sampler2D uFlow;
uniform float uDt;
uniform float uRelax;
uniform float uFade;
varying vec2 vUv;
void main() {
  vec2 v = texture2D(uVel, vUv).xy;
  vec4 f = texture2D(uFlow, vUv - v * uDt / (2.0 * SPAN));
  vec2 d = (f.xy - v * uDt) * uRelax;
  float l = length(d);
  // Past this the source point lands outside the orb and the smear tears.
  if (l > 0.7) d *= 0.7 / l;
  vec2 e = smoothstep(0.0, 0.1, vUv) * smoothstep(0.0, 0.1, 1.0 - vUv);
  gl_FragColor = vec4(d * e.x * e.y, f.z * uFade, 1.0);
}
`;

// Pointer segment of one frame, in orb radii, y up.
export type Stroke = {
  ax: number;
  ay: number;
  bx: number;
  by: number;
  vx: number;
  vy: number;
  radius: number;
  energy: number;
};

export type Orb = {
  layout: (w: number, h: number) => void;
  step: (dt: number, stroke: Stroke | null) => void;
  draw: (
    time: number,
    cx: number,
    cy: number,
    radiusPx: number,
    tiltX: number,
    tiltY: number,
  ) => void;
  dispose: () => void;
};

export function createOrb(canvas: HTMLCanvasElement): Orb | null {
  let renderer: WebGLRenderer;
  try {
    renderer = new WebGLRenderer({
      canvas,
      antialias: true,
      alpha: true,
      powerPreference: "default",
    });
  } catch {
    return null;
  }
  renderer.outputColorSpace = LinearSRGBColorSpace;
  renderer.setClearColor(0x000000, 0);

  // Narrow FOV, less perspective distortion off-centre.
  const camera = new PerspectiveCamera(18, 1, 1, 60);
  camera.position.set(0, 0, 20);
  camera.lookAt(0, 0, 0);

  // Zero texture keeps the orb shader valid when float targets are missing.
  const blank = new DataTexture(new Uint8Array(4), 1, 1);
  blank.needsUpdate = true;

  // Keep the silhouette smooth at the landing hero size.
  const geometry = new SphereGeometry(1, 80, 64);
  const material = new ShaderMaterial({
    vertexShader: VERTEX,
    fragmentShader: FRAGMENT,
    transparent: true,
    uniforms: {
      uTime: { value: 0 },
      uAmp: { value: 0.06 },
      uLight: { value: new Vector3(0.55, 0.75, 0.6) },
      uShift: { value: 0 },
      uFlow: { value: blank as Texture },
      uCenter: { value: new Vector2() },
      uScale: { value: 1 },
      uPull: { value: 0.3 },
      uToObject: { value: new Matrix3() },
    },
  });
  const mesh = new Mesh(geometry, material);
  const scene = new Scene();
  scene.add(mesh);
  const rotation = new Matrix4();

  // Half float render targets: core in WebGL2 only with this extension.
  const canFlow =
    renderer.extensions.has("EXT_color_buffer_float") ||
    renderer.extensions.has("EXT_color_buffer_half_float");

  const target = () =>
    new WebGLRenderTarget(SIM, SIM, {
      type: HalfFloatType,
      format: RGBAFormat,
      minFilter: LinearFilter,
      magFilter: LinearFilter,
      depthBuffer: false,
    });
  const pair = () => {
    const p = { read: target(), write: target() };
    return {
      p,
      swap() {
        [p.read, p.write] = [p.write, p.read];
      },
    };
  };
  const velocity = canFlow ? pair() : null;
  const flow = canFlow ? pair() : null;
  const pressure = canFlow ? pair() : null;
  const curl = canFlow ? target() : null;
  const divergence = canFlow ? target() : null;

  const texel = new Vector2(1 / SIM, 1 / SIM);
  const sim = (fragment: string, uniforms: Record<string, { value: unknown }>) =>
    new ShaderMaterial({
      vertexShader: SIM_VERTEX,
      fragmentShader: COMMON + fragment,
      uniforms,
      depthTest: false,
      depthWrite: false,
    });
  const splat = sim(SPLAT, {
    uSrc: { value: null },
    uA: { value: new Vector2() },
    uB: { value: new Vector2() },
    uVel: { value: new Vector2() },
    uRadius: { value: 0.2 },
    uMix: { value: 0 },
    uEnergy: { value: 0 },
  });
  const curlPass = sim(CURL, { uVel: { value: null }, uTexel: { value: texel } });
  const vorticity = sim(VORTICITY, {
    uVel: { value: null },
    uCurl: { value: null },
    uTexel: { value: texel },
    uDt: { value: 0 },
    uSwirl: { value: 9 },
  });
  const divergencePass = sim(DIVERGENCE, { uVel: { value: null }, uTexel: { value: texel } });
  const pressurePass = sim(PRESSURE, {
    uPressure: { value: null },
    uDivergence: { value: null },
    uTexel: { value: texel },
  });
  const gradient = sim(GRADIENT, {
    uVel: { value: null },
    uPressure: { value: null },
    uTexel: { value: texel },
  });
  const advectVelocity = sim(ADVECT_VELOCITY, {
    uVel: { value: null },
    uDt: { value: 0 },
    uKeep: { value: 1 },
  });
  const advectFlow = sim(ADVECT_FLOW, {
    uVel: { value: null },
    uFlow: { value: null },
    uDt: { value: 0 },
    uRelax: { value: 1 },
    uFade: { value: 1 },
  });
  const passes = [
    splat,
    curlPass,
    vorticity,
    divergencePass,
    pressurePass,
    gradient,
    advectVelocity,
    advectFlow,
  ];

  const quad = new Mesh(new PlaneGeometry(2, 2), splat);
  quad.frustumCulled = false;
  const simScene = new Scene();
  simScene.add(quad);
  const simCamera = new Camera();

  const run = (pass: ShaderMaterial, out: WebGLRenderTarget) => {
    quad.material = pass;
    renderer.setRenderTarget(out);
    renderer.render(simScene, simCamera);
  };
  const clearAll = () => {
    if (!velocity || !flow || !pressure || !curl || !divergence) return;
    for (const t of [
      velocity.p.read,
      velocity.p.write,
      flow.p.read,
      flow.p.write,
      pressure.p.read,
      pressure.p.write,
      curl,
      divergence,
    ]) {
      renderer.setRenderTarget(t);
      renderer.clear();
    }
    renderer.setRenderTarget(null);
  };
  clearAll();
  if (flow) material.uniforms.uFlow.value = flow.p.read.texture;

  let width = 1;
  let height = 1;
  let gone = false;
  // Seconds since the last stroke, the solver sleeps once the flow is flat.
  let idle = Infinity;

  return {
    layout(w, h) {
      width = Math.max(1, w);
      height = Math.max(1, h);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5, 1024 / Math.max(width, height)));
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    },
    step(rawDt, stroke) {
      if (gone || !velocity || !flow || !pressure || !curl || !divergence || rawDt <= 0) return;
      if (stroke) idle = 0;
      else if (idle === Infinity) return;
      else idle += rawDt;
      if (idle > 2.5) {
        idle = Infinity;
        clearAll();
        material.uniforms.uFlow.value = flow.p.read.texture;
        return;
      }
      const dt = Math.min(rawDt, 1 / 30);
      const u = (m: ShaderMaterial) => m.uniforms;

      if (stroke) {
        u(splat).uA.value.set(stroke.ax, stroke.ay);
        u(splat).uB.value.set(stroke.bx, stroke.by);
        u(splat).uVel.value.set(stroke.vx, stroke.vy);
        u(splat).uRadius.value = stroke.radius;
        u(splat).uSrc.value = velocity.p.read.texture;
        u(splat).uMix.value = 0.8;
        u(splat).uEnergy.value = 0;
        run(splat, velocity.p.write);
        velocity.swap();
        u(splat).uSrc.value = flow.p.read.texture;
        u(splat).uMix.value = 0;
        u(splat).uEnergy.value = stroke.energy;
        run(splat, flow.p.write);
        flow.swap();
      }

      u(curlPass).uVel.value = velocity.p.read.texture;
      run(curlPass, curl);
      u(vorticity).uVel.value = velocity.p.read.texture;
      u(vorticity).uCurl.value = curl.texture;
      u(vorticity).uDt.value = dt;
      run(vorticity, velocity.p.write);
      velocity.swap();

      u(divergencePass).uVel.value = velocity.p.read.texture;
      run(divergencePass, divergence);
      renderer.setRenderTarget(pressure.p.read);
      renderer.clear();
      u(pressurePass).uDivergence.value = divergence.texture;
      for (let i = 0; i < JACOBI; i++) {
        u(pressurePass).uPressure.value = pressure.p.read.texture;
        run(pressurePass, pressure.p.write);
        pressure.swap();
      }
      u(gradient).uVel.value = velocity.p.read.texture;
      u(gradient).uPressure.value = pressure.p.read.texture;
      run(gradient, velocity.p.write);
      velocity.swap();

      // Flow first, it should move with the velocity of this step.
      u(advectFlow).uVel.value = velocity.p.read.texture;
      u(advectFlow).uFlow.value = flow.p.read.texture;
      u(advectFlow).uDt.value = dt;
      // Offset settles in about 1.5 s, the stir colour a bit slower.
      u(advectFlow).uRelax.value = Math.exp(-dt * 1.5);
      u(advectFlow).uFade.value = Math.exp(-dt * 1.15);
      run(advectFlow, flow.p.write);
      flow.swap();

      u(advectVelocity).uVel.value = velocity.p.read.texture;
      u(advectVelocity).uDt.value = dt;
      u(advectVelocity).uKeep.value = Math.exp(-dt * 1.4);
      run(advectVelocity, velocity.p.write);
      velocity.swap();

      renderer.setRenderTarget(null);
      material.uniforms.uFlow.value = flow.p.read.texture;
    },
    draw(time, cx, cy, radiusPx, tiltX, tiltY) {
      if (gone) return;
      const perPx = (2 * camera.position.z * Math.tan((camera.fov * Math.PI) / 360)) / height;
      const scale = Math.max(0.0001, radiusPx * perPx);
      mesh.position.set((cx - width / 2) * perPx, -(cy - height / 2) * perPx, 0);
      mesh.scale.setScalar(scale);
      mesh.rotation.set(0.25 + tiltY, time * 0.09 + tiltX, 0.08);
      rotation.makeRotationFromEuler(mesh.rotation);
      const uniforms = material.uniforms;
      (uniforms.uToObject.value as Matrix3).setFromMatrix4(rotation).transpose();
      (uniforms.uCenter.value as Vector2).set(mesh.position.x, mesh.position.y);
      uniforms.uScale.value = scale;
      uniforms.uTime.value = time;
      uniforms.uShift.value = tiltX * 0.35;
      (uniforms.uLight.value as Vector3).set(0.55 + tiltX * 0.8, 0.75 - tiltY * 0.8, 0.6);
      renderer.render(scene, camera);
    },
    dispose() {
      gone = true;
      geometry.dispose();
      material.dispose();
      blank.dispose();
      quad.geometry.dispose();
      for (const p of passes) p.dispose();
      for (const t of [velocity, flow, pressure]) {
        t?.p.read.dispose();
        t?.p.write.dispose();
      }
      curl?.dispose();
      divergence?.dispose();
      renderer.dispose();
    },
  };
}
