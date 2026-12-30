#version 450
#include "RM_WorldLookShared.glsl"

layout(location = 0) in vec4 vColor;     // mean colour of the ground of this biome in this look
layout(location = 1) in vec4 vPlace;     // xy = place on the sheet; z = mean light of the cell; w = strength
layout(location = 2) in vec4 vMore;      // x = share of its colour taken from the ground, y = tint by the ground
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
    vec4 _Cut;      // @default = vec4(0.25, 0.85, 1.0, 0.0)      the edge of the picture fades between these two; z = gain; w = width of a tile
    vec4 _Grade;    // @default = vec4(1.0, 1.0, 0.0, 1.0)
    vec4 _Cast;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Dark;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _MainTex;

void main()
{
    vec4 t = texture(_MainTex, vPlace.xy);
    float a = smoothstep(uMaterial._Cut.x, uMaterial._Cut.y, t.a) * vPlace.w;
    if (uMaterial._Cut.w > 0.0)                                              // from orbit a form is a dot, and dots on every tile make rows: it is left out, as the game leaves its marks out
        a *= 1.0 - smoothstep(0.016, 0.032, max(length(dFdx(vWorldPos)), length(dFdy(vWorldPos))) / uMaterial._Cut.w);
    if (a < 0.004) discard;
    vec3 ground = vColor.rgb, c = t.rgb;
    c *= mix(vec3(1.0), ground / max(lookLum(ground), 0.02) * clamp(lookLum(ground) / 0.41, 0.6, 1.25), vMore.y);
    c = mix(c, lookLum(c) / max(vPlace.z, 0.05) * ground, vMore.x) * uMaterial._Cut.z;
    c = lookGrade(c, uMaterial._Grade, uMaterial._Cast.rgb, uMaterial._Dark);
    outColor = vec4(c * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), a * uMaterial._Color.a);
}
