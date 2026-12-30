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
    vec4 _Lit;        // @default = vec4(0.935, 0.925, 0.895, 1.0)     w = strength
    vec4 _Shade;      // @default = vec4(0.555, 0.610, 0.620, 0.55)    w = share of the steam that stays at the coast
    float _RMTime;    // @default = 0.0
} uMaterial;

// The breath of the Scald: white steam that rises in banks, drifts and tears. Here vColor.a already falls to 0 one tile inland.
#define Lit   uMaterial._Lit.rgb
#define Shade uMaterial._Shade.rgb

float bank(vec2 q, float t)
{
    vec2 p = q * 0.30 + vec2(-t * 0.020, t * 0.012);
    vec2 bend = vec2(seaRough(p * 1.4 + vec2(0.0, t * 0.022)), seaRough(p * 1.4 + vec2(23.0, -t * 0.019))) - 0.5;
    float body = seaFbm(p + bend * 1.5);
    float gate = seaNoise(q * 0.21 + vec2(t * 0.015, 7.0));           // steam comes up in some places and not in others
    return smoothstep(0.48, 0.84, body * 0.80 + gate * 0.32);
}

void main()
{
    float t = uMaterial._RMTime;
    float here = bank(vUv, t);
    float toLight = bank(vUv + vec2(-0.28, 0.34), t);
    float lit = clamp(0.62 + (here - toLight) * 1.7, 0.0, 1.0);
    float high = smoothstep(0.05, 0.22, length(fwidth(vUv)));           // from high up the steam is what tells that the sea boils
    float a = here * mix(0.50, 0.78, high) * mix(uMaterial._Shade.w, 1.0, smoothstep(0.0, 0.5, vColor.r)) * uMaterial._Lit.w;
    outColor = vec4(mix(Shade, Lit, lit) * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), a * vColor.a * uMaterial._Color.a);
}
