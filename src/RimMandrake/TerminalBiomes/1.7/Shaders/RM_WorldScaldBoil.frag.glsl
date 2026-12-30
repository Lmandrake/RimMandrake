#version 450
#include "RM_WorldSeaNoise.glsl"

layout(location = 0) in vec4 vColor;     // r = distance to the coast (0 = coast, 1 = 4 tile widths or more), a = share of this sea
layout(location = 1) in vec2 vUv;        // place on the sea, in tile widths
layout(location = 2) in vec3 vWorldPos;

layout(location = 0) out vec4 outColor;

layout(set = 0, binding = 1) uniform FragmentUniforms
{
    vec4 SunDir;
    mat4 WorldToCamera;
    mat4 ViewProj;
} uFragment;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;      // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Trough;     // @default = vec4(0.140, 0.300, 0.330, 0.42)    w = how much of the sea under it the look covers at the coast
    vec4 _Water;      // @default = vec4(0.225, 0.435, 0.465, 0.94)    w = the same far out
    vec4 _Swell;      // @default = vec4(0.345, 0.560, 0.572, 1.0)
    vec4 _Foam;       // @default = vec4(0.690, 0.795, 0.780, 1.0)     w = strength of the foam
    float _RMTime;    // @default = 0.0
} uMaterial;

// The Scald: water that boils. Pale water wells up in cells and pushes foam to their edges; bubbles of three sizes swell, burst and
// leave a ring. The margin simmers, the deep water boils without a pause (his words, 2026-09-25).
// The defaults above are the colours of today's look; a painted look brings its own (<boil> in WorldLooks/looks.xml).
#define Trough uMaterial._Trough.rgb
#define Water  uMaterial._Water.rgb
#define Swell  uMaterial._Swell.rgb
#define Foam   uMaterial._Foam.rgb

// x = shade of the dome (-1 dark side, 1 lit side), y = foam of the rim or of the burst ring, z = the dome covers this place
vec3 bubbles(vec2 p, float t, float density)
{
    vec2 cell = floor(p), f = fract(p);
    vec3 best = vec3(0.0);
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y), id = cell + g;
            float h = seaHash(id + 3.7);
            float clock = t * (0.7 + 0.6 * h) + h * 57.0;
            float turn = mod(floor(clock), 97.0), phase = fract(clock);
            vec2 j = seaHash2(id + turn * 13.1);
            if (seaHash(id * 1.7 + turn * 5.3) > density) continue;
            vec2 d = f - g - 0.5 - (j - 0.5) * 0.7;
            float big = 0.20 + 0.24 * j.x, r = length(d);
            if (r > big * 1.8) continue;
            vec2 n = d / max(r, 1e-4);
            if (phase < 0.6)
            {
                float rad = big * sqrt(smoothstep(0.0, 0.62, phase));
                float inside = 1.0 - smoothstep(rad * 0.90, rad, r);
                float lit = dot(n, vec2(-0.6, 0.8)) * smoothstep(0.1, 1.0, r / max(rad, 1e-3));
                float rim = smoothstep(rad * 0.55, rad * 0.95, r) * inside * (0.25 + 0.75 * max(lit, 0.0));
                if (inside > best.z) best = vec3(lit, max(best.y, rim), inside);
            }
            else
            {
                float k = (phase - 0.6) / 0.4;
                float rad = big * (1.0 + 0.55 * k), wide = big * mix(0.50, 0.16, k);
                float torn = smoothstep(0.20, 0.55, seaNoise(n * 2.3 + id * 7.0 + turn) + 0.25 * (1.0 - k));
                float ring = (1.0 - smoothstep(0.0, wide, abs(r - rad))) * torn * (1.0 - k);
                best.y = max(best.y, ring);
            }
        }
    return best;
}

void main()
{
    float t = uMaterial._RMTime;
    vec2 q = vUv;
    float px = length(fwidth(q));                                    // tile widths in one pixel: small detail leaves before it flickers
    float deep = smoothstep(0.02, 0.60, vColor.r);
    float rage = mix(0.30, 1.0, deep);

    vec2 warp = vec2(seaNoise(q * 1.3 + vec2(0.0, t * 0.10)), seaNoise(q * 1.3 + vec2(41.0, -t * 0.09))) - 0.5;
    vec2 w = q + warp * 0.55;
    vec2 near = q + warp * 0.12;                                      // the bubbles stay round

    // the convection cells
    vec2 torn2 = vec2(seaNoise(q * 4.1 + 3.0), seaNoise(q * 4.1 + 60.0)) - 0.5;
    vec2 cp = (w + torn2 * 0.20) * 0.85, ci = floor(cp), cf = fract(cp);
    float f1 = 9.0, f2 = 9.0, pulse = 0.0;
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y);
            vec2 h = seaHash2(ci + g);
            vec2 d = g + 0.5 + 0.38 * sin(t * (0.22 + 0.2 * h.yx) + 6.283 * h) - cf;
            float dd = length(d);
            if (dd < f1) { f2 = f1; f1 = dd; pulse = 0.5 + 0.5 * sin(t * (0.5 + 0.5 * h.x) + 6.283 * h.y); }
            else if (dd < f2) f2 = dd;
        }
    f1 = min(f1, 1.12); f2 = min(f2, 1.12);                          // a point outside the nine cells is never nearer than this: past it the count is cut in straight lines
    float edge = f2 - f1;
    float broad = seaFbm(q * 0.33 + vec2(t * 0.012, -t * 0.009));     // slow patches: some of the sea rages more than the rest
    float well = (1.0 - smoothstep(0.05, 0.62, f1)) * (0.45 + 0.55 * pulse);

    vec3 c = mix(Trough, Water, smoothstep(0.02, 0.38, edge));
    c = mix(c, Swell, well * 0.75);
    c = mix(c, c * 0.82, (1.0 - smoothstep(0.35, 0.62, broad)) * 0.6);
    float ragged = seaFbm(w * 3.4 + vec2(-t * 0.13, t * 0.11));
    float where = smoothstep(0.34, 0.66, seaNoise(q * 0.8 + vec2(t * 0.05, 11.0)) * 0.6 + broad * 0.5);   // no line runs all the way round
    float line = (1.0 - smoothstep(0.02, 0.10 + 0.34 * where, edge)) * smoothstep(0.40, 0.60, ragged + 0.12 * where);
    float froth = smoothstep(0.55, 0.72, ragged) * smoothstep(0.42, 0.62, broad) * 0.50;                  // loose froth over the wildest water
    float far = smoothstep(0.05, 0.22, px);                           // from high up the lines would be a hard white web: they sink into the swell
    float foam = max(line * mix(0.72, 0.34, far), froth);

    // the bubbles: great ones far apart, middling ones, and the fine simmer
    float calm = mix(0.45, 1.0, deep);                                // near the shore the bubbles are fainter; their number is the same, or a dome is cut in half
    vec3 b1 = bubbles(near * 1.15 + 9.0, t * 0.24, 0.42) * vec3(1.0, calm, calm);
    float s2 = 1.0 - smoothstep(0.030, 0.080, px), s3 = 1.0 - smoothstep(0.010, 0.028, px);
    vec3 b2 = s2 <= 0.0 ? vec3(0.0) : bubbles(near * 2.60 + 3.0, t * 0.38, 0.62) * vec3(1.0, calm, calm);
    vec3 b3 = s3 <= 0.0 ? vec3(0.0) : bubbles(q * 6.20 + 5.0, t * 0.60, 0.60);
    c = mix(c, mix(Water, Swell, 0.42 + 0.45 * b1.x), b1.z * 0.55);
    c = mix(c, mix(Water, Swell, 0.45 + 0.55 * b2.x), b2.z * 0.65 * s2);
    c = mix(c, mix(Water, Swell, 0.5 + 0.6 * b3.x), b3.z * 0.40 * s3);
    foam = max(foam, b1.y * 0.58);
    foam = max(foam, b2.y * 0.72 * s2);
    foam = max(foam, b3.y * 0.45 * s3 * smoothstep(0.45, 0.70, broad + 0.10 * deep));
    foam *= uMaterial._Foam.w;
    c = mix(c, Foam, clamp(foam * rage, 0.0, 1.0));

    float a = mix(uMaterial._Trough.w, uMaterial._Water.w, deep);
    a = max(a, foam * rage);
    outColor = vec4(c * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), a * vColor.a * uMaterial._Color.a);
}
