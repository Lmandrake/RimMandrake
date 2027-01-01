#version 450
#include "RM_WorldLookShared.glsl"

// The rust ground of the looted city, laid over the ground of its biome. BuildRust of RM_WorldLookRuins.cs fills the channels.
layout(location = 0) in vec4 vColor;
layout(location = 1) in vec4 vPlace;     // xyz = the tone that the ground is multiplied by; w = share of the city
layout(location = 2) in vec4 vMore;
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
    vec4 _Color;    // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Land;     // @default = vec4(0.42, 0.26, 0.19, 2.576)  mean colour of the ground of the city in this look; w = width of a tile
    vec4 _Dust;     // @default = vec4(0.6, 0.34, 0.2, 0.34)     the colour of the blown dust, as it is seen; w = how thick it lies
    vec4 _Iron;     // @default = vec4(0.2, 0.35, 0.0, 0.0)      x = how dark the patches of bare iron are; y = how much of the fine drawing of the ground fades
    vec4 _Grade;    // @default = vec4(1.0, 1.0, 0.0, 1.0)
    vec4 _Cast;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Dark;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
} uMaterial;

float patches(vec3 p, float wide, float from)      // broad soft patches, 0 to 1
{
    p /= wide;
    float n = 0.5 + 0.5 * (0.55 * lookNoise(p + from) + 0.30 * lookNoise(p * 2.3 + from) + 0.15 * lookNoise(p * 5.1 + from));
    return clamp((n - 0.5) * 5.0, 0.0, 1.0);
}

void main()
{
    vec3 p = vWorldPos / uMaterial._Land.w;
    float share = smoothstep(0.55, 0.95, vPlace.w + 0.08 * lookNoise(p * 2.9 + 41.0));       // it sinks into the land before the border, which the ground draws
    if (share < 0.004) discard;
    float iron = patches(p, 2.8, 9.0), dust = patches(p, 2.2, 57.0) * uMaterial._Dust.w, calm = uMaterial._Iron.y;
    vec3 tone = vPlace.xyz * (1.0 - uMaterial._Iron.x * iron) * (1.0 - dust), land = lookGrade(uMaterial._Land.rgb, uMaterial._Grade, uMaterial._Cast.rgb, uMaterial._Dark);
    // wanted: ground * (1 - calm) * tone + land * calm * tone + dust. What the blending keeps of the ground is one number, so the rest of the tone goes into the colour.
    float keep = (1.0 - calm) * min(tone.r, min(tone.g, tone.b));
    vec3 c = land * (tone - keep) + dust * uMaterial._Dust.rgb * vPlace.xyz;
    c /= max(1.0 - keep, 0.05);
    outColor = vec4(c * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), (1.0 - keep) * share * uMaterial._Color.a);
}
