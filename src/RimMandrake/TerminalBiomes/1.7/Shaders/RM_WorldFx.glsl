// Shared by the living effects of the world map (design/specs/2026-12-30-world-map-effects/boundary.md).
// Every effect gives out light that is added and a cover that hides the ground: colour = light + ground * (1 - alpha).
#include "RM_WorldSeaNoise.glsl"

layout(location = 0) in vec4 vPlace;     // the channels stand in RM_WorldFx.vert.glsl
layout(location = 1) in vec4 vWind;
layout(location = 2) in vec4 vTint;
layout(location = 3) in vec3 vWorldPos;

layout(location = 0) out vec4 outColor;

layout(set = 0, binding = 1) uniform FragmentUniforms
{
    vec4 SunDir;
    mat4 WorldToCamera;
    mat4 ViewProj;
} uFragment;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;       // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    float _RMTime;     // @default = 0.0      seconds of the real clock
    float _Strength;   // @default = 1.0      the strength of the effect times the master strength
} uMaterial;

// 1 where the globe is dark, 0 in daylight; the same two numbers as the night of the ground.
float fxNight()
{
    vec3 l = uFragment.SunDir.xyz;
    if (dot(l, l) < 1e-6) return 0.0;
    float light = 0.5 - 0.5 * dot(normalize(vWorldPos), normalize(l));
    return 1.0 - smoothstep(DayNightStart - 0.01, DayNightEnd - 0.01, light);
}

// Tile widths in one pixel. Detail leaves before it flickers.
float fxPixel(vec2 q)
{
    return max(length(dFdx(q)), length(dFdy(q)));
}

vec3 fxCamera()
{
    mat3 r = mat3(uFragment.WorldToCamera);
    return -(uFragment.WorldToCamera[3].xyz * r);
}

// The place on the wind that blows along the arcs from the point under the sun to the point of midnight.
// x = the way from the sun in tile widths, y = the turn about the sun line, -pi to pi, z = the length of one turn in tile widths.
vec3 fxWind()
{
    vec3 n = normalize(vWorldPos), s = -normalize(uFragment.SunDir.xyz + vec3(0.0, 0.0, 1e-9));
    vec3 e = normalize(cross(abs(s.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0), s)), o = cross(s, e);
    float c = clamp(dot(n, s), -1.0, 1.0);
    return vec3(acos(c) / 0.02576, atan(dot(n, o), dot(n, e)), 6.2832 * sqrt(max(1.0 - c * c, 1e-6)) / 0.02576);
}

// Noise on a belt round the sun line: y closes on itself after `round` steps, so no seam stands where the turn begins again.
float fxBelt(vec2 p, float round_)
{
    vec2 i = floor(p), f = fract(p);
    f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float a = mod(i.y, round_), b = mod(i.y + 1.0, round_);
    return mix(mix(seaHash(vec2(i.x, a)), seaHash(vec2(i.x + 1.0, a)), f.x), mix(seaHash(vec2(i.x, b)), seaHash(vec2(i.x + 1.0, b)), f.x), f.y);
}

// Long threads of noise along the wind. wide = the width of one thread, stretch = its length over its width. The number of threads
// round the planet halves near the sun, so their width stays, and two counts melt into each other.
float fxThreads(vec3 wind, float wide, float stretch, float run, float bend)
{
    float want = log2(max(wind.z / wide, 4.0)), low = floor(want), mixed = smoothstep(0.25, 0.75, want - low);
    float s = (wind.x - run) / (wide * stretch), turn = wind.y / 6.2832 + 0.5 + bend / wind.z;
    vec2 own = vec2(31.7, 5.0);                                                   // each count has its own place, or the threads are cut where low steps
    float a = fxBelt(vec2(s, turn * exp2(low)) + own * low, exp2(low)), b = fxBelt(vec2(s, turn * exp2(low + 1.0)) + own * (low + 1.0), exp2(low + 1.0));
    return mix(a, b, mixed);
}

// A cloud that drifts on the wind and boils as it goes: two copies ride for `ride` seconds each and melt into each other.
float fxDrift(vec2 q, vec2 wind, float t, float speed, float ride, float scale)
{
    float v = 0.0;
    for (int k = 0; k < 2; k++)
    {
        float a = t / ride + 0.5 * float(k), n = floor(a), f = a - n;
        vec2 p = (q - wind * (f - 0.5) * ride * speed) * scale + n * 7.3 + float(k) * 3.1;
        vec2 b = vec2(seaRough(p * 0.8 + 11.0), seaRough(p * 0.8 + 47.0)) - 0.5;
        v += seaFbm(p + b * 1.5) * (1.0 - abs(2.0 * f - 1.0));
    }
    return v;
}

void fxOut(vec3 light, vec3 cover, float alpha)
{
    float s = uMaterial._Strength * uMaterial._Color.a;
    alpha = clamp(alpha * s, 0.0, 1.0);
    outColor = vec4(max(light, vec3(0.0)) * s + cover * alpha, alpha);
}
