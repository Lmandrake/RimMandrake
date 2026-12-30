// Shared by the settlements of the world map (design/specs/2026-12-30-world-map-settlements/boundary.md). RM_WorldSettlements.cs sets every
// field. The vertices are those of RM_WorldFx.vert.glsl. Every pass gives colour = light + ground * (1 - alpha).
#include "RM_WorldLookShared.glsl"

layout(location = 0) in vec4 vPlace;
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
    vec4 _Color;     // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Show;      // @default = vec4(1.0, 0.0, 1.0, 0.0)         x = how much of it shows; y = seconds of the real clock; z = strength of the windows; w = 1: a seal made from an icon
    vec4 _Town;      // @default = vec4(0.8, 1.3, 1.0, 1.0)         width of the town and of its ground in tiles; light of the town, of the ground
    vec4 _Land;      // @default = vec4(0.22, 0.16, 0.0, 0.0)       how much of its colour the ground takes from the land, the town; z = 1: the colour of the land is known
    vec4 _Light;     // @default = vec4(1.0, 0.7, 0.4, 0.0)         the windows; w = fires that are seen by day
    vec4 _Smoke0;    // @default = vec4(0.0, 0.0, 0.0, 0.0)         a chimney: xy = place on the town, z = grey of its smoke, w = 1: it smokes
    vec4 _Smoke1;    // @default = vec4(0.0, 0.0, 0.0, 0.0)
    vec4 _Smoke2;    // @default = vec4(0.0, 0.0, 0.0, 0.0)
    vec4 _Coast;     // @default = vec4(0.29, 0.7, 0.12, 0.0)       as in RM_WorldLookGround
    vec4 _Grade;     // @default = vec4(1.0, 1.0, 0.0, 1.0)
    vec4 _Cast;      // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Dark;      // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Holo;      // @default = vec4(1.0, 0.8, 0.5, 1.0)         the light of the hologram
    vec4 _Name;      // @default = vec4(1.0, 0.2, 1.0, 0.0)         half the width and half the height of the name, in signs; z = 1: it stands over the town, -1: below it; w = how far the name stands to the side, so that it stays on the screen
} uMaterial;

vec3 settleSun()
{
    return seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz);
}

// 1 where the globe is dark. The windows are lit a little before the ground is dark, as in RM_WorldFx.
float settleNight()
{
    vec3 l = uFragment.SunDir.xyz;
    if (dot(l, l) < 1e-6) return 0.0;
    float light = 0.5 - 0.5 * dot(normalize(vWorldPos), normalize(l));
    return 1.0 - smoothstep(DayNightStart - 0.01, DayNightEnd - 0.01, light);
}

// The colour of the land round the town as the look draws it, without the sun; w = 1 when it is known.
vec4 settleLand()
{
    return vec4(lookGrade(vTint.rgb, uMaterial._Grade, uMaterial._Cast.rgb, uMaterial._Dark), uMaterial._Land.z);
}

// 1 on land, 0 in the sea: the same shore as the ground of the look has.
float settleDry()
{
    float px = max(length(dFdx(vPlace.xy)), length(dFdy(vPlace.xy)));
    float shore = lookShore(vWorldPos, uMaterial._Coast, px);
    return smoothstep(shore + 0.02, shore + 0.10, vPlace.z);
}
