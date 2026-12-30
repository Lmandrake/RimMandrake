#version 450
#include "RM_WorldLookShared.glsl"

layout(location = 0) in vec4 vPlaceAB;
layout(location = 1) in vec4 vPlaceC;
layout(location = 2) in vec4 vShare;     // x = the sea here boils, w = share of the sea
layout(location = 3) in vec4 vHigh;      // x = distance to the coast, 1 = 6 tiles and more; yzw = the colour of this sea far out
layout(location = 4) in vec3 vWorldPos;

layout(location = 0) out vec4 outColor;

layout(set = 0, binding = 1) uniform FragmentUniforms
{
    vec4 SunDir;
    mat4 WorldToCamera;
    mat4 ViewProj;
} uFragment;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;    // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Tile;     // @default = vec4(2.62, 0.0, 0.0, 0.0)
    vec4 _Near;     // @default = vec4(0.2, 0.4, 0.45, 0.6)       the water at the coast; w = how much of the painted face it covers
    vec4 _Deep;     // @default = vec4(0.05, 0.12, 0.2, 0.6)      the water far out
    vec4 _Surf;     // @default = vec4(0.8, 0.85, 0.8, 0.0)       w = strength of the bright line along the coast
    vec4 _Lines;    // @default = vec4(0.1, 0.15, 0.2, 0.0)       wave strokes of a pen; w = strength
    vec4 _Glint;    // @default = vec4(1.0, 0.75, 0.45, 0.0)      light of a low sun on the water; w = strength
    vec4 _Shape;    // @default = vec4(7.0, 0.5, 0.55, 0.0)       strokes in one tile; swell of light and dark; how far the coast water reaches; small waves
    vec4 _Coast;    // @default = vec4(0.24, 0.075, 0.16, 0.0)    the same as for the ground
    vec4 _Grade;    // @default = vec4(1.0, 1.0, 0.0, 1.0)
    vec4 _Cast;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Dark;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    float _RMTime;  // @default = 0.0                             only a sea that boils moves by it
} uMaterial;

vec2 onChart()      // the chart with the greatest share: the strokes of two charts are never laid over each other
{
    vec3 w = vec3(1.0 - vPlaceC.z - vPlaceC.w, vPlaceC.zw);
    return w.x >= w.y && w.x >= w.z ? vPlaceAB.xy : w.y >= w.z ? vPlaceAB.zw : vPlaceC.xy;
}

void main()
{
    vec3 p = vWorldPos / uMaterial._Tile.x;
    float px = max(length(dFdx(p)), length(dFdy(p)));
    float land = 1.0 - vShare.w, out_ = vHigh.x;
    float shore = lookShore(p, uMaterial._Coast, px);
    float boil = clamp(vShare.x, 0.0, 1.0), t = uMaterial._RMTime;
    float off = shore - land;                                                   // 0 at the coast, about 0.2 where the land ends altogether

    float deep = smoothstep(0.02, uMaterial._Shape.z, out_ + 0.10 * lookNoise(p * 0.7 + 3.0) * smoothstep(0.0, 0.1, out_));
    vec3 far = vHigh.yzw, ratio = uMaterial._Near.rgb / max(uMaterial._Deep.rgb, vec3(0.02));
    vec3 near = far * ratio / (1.0 + far * max(ratio - 1.0, 0.0));                // a pale sea grows paler at its coast, and never white
    vec4 water = mix(vec4(near, uMaterial._Near.w), vec4(far, uMaterial._Deep.w), deep);
    water.rgb *= 1.0 + uMaterial._Shape.y * 0.5 * (lookNoise(p * 0.5) * 0.6 + lookNoise(p * 1.9 + 8.0) * 0.4);

    vec2 q = onChart();
    if (uMaterial._Shape.w > 0.0)                                               // small broken crests, gone from far away
    {
        vec2 w = vec2(q.x * 0.88 + q.y * 0.47, q.y * 0.88 - q.x * 0.47) + 0.10 * vec2(lookNoise(p * 1.3), lookNoise(p * 1.3 + 7.0));      // the wind comes from one side
        float crest = seaNoise(vec2(w.x * 5.0 - t * 0.35 * boil, w.y * 21.0)) * 0.55 + seaNoise(vec2(w.x * 11.0 + 3.0 - t * 0.80 * boil, w.y * 43.0)) * 0.45;
        water.rgb *= 1.0 + uMaterial._Shape.w * (smoothstep(0.30, 0.80, crest) - 0.45) * clamp(0.45 + 0.9 * lookNoise(p * 0.35 + 21.0) + 0.5 * lookNoise(p * 1.1 + 2.0), 0.08, 1.3) * (1.0 - smoothstep(0.03, 0.10, px));
    }
    if (uMaterial._Lines.w > 0.0)                                               // strokes run from side to side of the screen and bend round the coast
    {
        float bend = lookNoise(p * 0.9) * 0.55 + lookNoise(p * 2.7 + 4.0) * 0.16;
        float x = (q.y + bend) * uMaterial._Shape.x, w = fwidth(x);
        float d = abs(fract(x) - 0.5) * 2.0;
        float broken = smoothstep(-0.25, 0.35, lookNoise(p * 2.2 + 40.0) + 0.5 * lookNoise(p * 6.5));
        float stroke = smoothstep(0.62, 0.92, d) * mix(0.35, 1.0, broken);
        stroke = mix(stroke, 0.22, smoothstep(0.35, 0.8, w));                   // from far away the strokes sink into an even tone, or they would flicker
        // lines that follow the coast, each one farther from the last and fainter, as an engraver draws a sea
        float ring = sqrt(max(out_ * 9.0 + max(off, 0.0) * 1.6 + 0.10 * lookNoise(p * 1.7 + 14.0), 0.0)) * 3.4, rw = max(fwidth(ring), 1e-4);
        float line = (1.0 - smoothstep(0.6, 1.5, abs(fract(ring) - 0.5) / rw)) * step(0.5, ring) * (1.0 - smoothstep(1.5, 6.5, ring)) * (1.0 - smoothstep(0.25, 0.5, rw));
        stroke = max(stroke * mix(1.0, 0.35, 1.0 - smoothstep(2.0, 6.0, ring)), line * 1.5);
        water = mix(water, vec4(uMaterial._Lines.rgb, 1.0), min(stroke * uMaterial._Lines.w, 1.0));
    }
    if (uMaterial._Surf.w > 0.0)
    {
        float torn = 0.55 + 0.45 * lookNoise(p * 3.1 + 12.0 + vec3(0.0, t * 0.55 * boil, 0.0));
        torn += boil * 0.40 * lookNoise(p * 8.0 + vec3(t * 0.9, 0.0, -t * 0.7));                       // it seethes
        torn = max(torn, 0.0);
        off += boil * 0.045 * sin(t * 1.1 + 5.0 * lookNoise(p * 0.9 + 2.0)) * smoothstep(0.0, 0.05, land);        // and laps at the rocks
        float surf = pow(1.0 - smoothstep(0.0, 0.16 + 0.10 * torn, off), 1.6) * (0.35 + 0.65 * torn);
        surf = max(surf, 0.5 * (1.0 - smoothstep(0.0, 0.03, abs(off - 0.13 - 0.03 * torn))) * torn * (1.0 - smoothstep(0.05, 0.12, px)));
        water = mix(water, vec4(uMaterial._Surf.rgb, 1.0), clamp(surf, 0.0, 1.0) * uMaterial._Surf.w * smoothstep(0.0, 0.05, land));
    }
    if (uMaterial._Glint.w > 0.0)
    {
        float path = smoothstep(-0.20, 0.95, lookNoise(vec3(p.x, p.y * 1.8, p.z) * 0.30 + 17.0) + 0.55 * lookNoise(vec3(p.x, p.y * 2.2, p.z) * 0.85 + 2.0)) * smoothstep(0.04, 0.35, out_);   // where the light lies
        float ripple = seaNoise(vec2(q.x * 7.0 + lookNoise(p * 2.0), q.y * 34.0)) * 0.55 + seaNoise(vec2(q.x * 17.0 + 5.0, q.y * 78.0)) * 0.45;
        float shine = path * mix(smoothstep(0.84 - 0.30 * path, 1.04 - 0.20 * path, ripple), 0.25, smoothstep(0.03, 0.09, px));
        water.rgb += uMaterial._Glint.rgb * path * path * 0.15 * uMaterial._Glint.w;                                  // the glow under the glints
        water = mix(water, vec4(uMaterial._Glint.rgb, 1.0), shine * uMaterial._Glint.w);
    }
    vec3 c = lookGrade(water.rgb, uMaterial._Grade, uMaterial._Cast.rgb, uMaterial._Dark);
    float a = mix(water.a, 1.0, smoothstep(0.02, 0.30, land));                  // near the coast it hides the old hex of the land tile as well
    outColor = vec4(c * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), a * uMaterial._Color.a);
}
