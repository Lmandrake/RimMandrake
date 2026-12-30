#version 450
#include "RM_WorldLookShared.glsl"

layout(location = 0) in vec4 vColor;     // colour of the water or of the track; it slides from tile to tile
layout(location = 1) in vec4 vPlace;     // x = place across the path, y = half width of the path, both in tile widths; z = strength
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
    vec4 _Tile;     // @default = vec4(2.62, 0.0, 0.75, 0.45)     width of a tile; 1 = this mesh is the bank, 0 = the path itself; least half width in pixels; how much a path fades that is thinner
    vec4 _Bank;     // @default = vec4(0.5, 0.5, 0.35, 0.55)      w = strength
    vec4 _Body;     // @default = vec4(0.94, 0.14, 0.16, 0.22)    strength; edge that wanders; light and dark along the way; darker middle
    vec4 _Wear;     // @default = vec4(0.0, 0.006, 0.05, 0.0)     worn stretches; softness of the edge; width of the bank, both in tiles
    vec4 _Grade;    // @default = vec4(1.0, 1.0, 0.0, 1.0)
    vec4 _Cast;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Dark;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
} uMaterial;

void main()
{
    vec3 p = vWorldPos / uMaterial._Tile.x;
    float d = abs(vPlace.x), pix = max(fwidth(vPlace.x), 1e-5);
    float wide = vPlace.y * (1.0 + uMaterial._Body.y * (lookNoise(p * 3.3 + 5.0) + 0.7 * lookNoise(p * 9.0)));
    float seen = max(wide, pix * uMaterial._Tile.z);                      // never thinner than that: thinner lines break up
    float thin = mix(1.0, wide / seen, uMaterial._Tile.w);
    vec3 c; float a;
    if (uMaterial._Tile.y > 0.5)
    {
        float reach = uMaterial._Wear.z;
        a = (1.0 - smoothstep(seen, seen + max(reach, pix), d)) * uMaterial._Bank.w;
        a *= 0.75 + 0.25 * lookNoise(p * 5.0 + 21.0);
        c = uMaterial._Bank.rgb;
    }
    else
    {
        float soft = max(uMaterial._Wear.y, pix * 0.7);
        a = 1.0 - smoothstep(max(seen - soft, 0.0), seen + soft, d);
        c = vColor.rgb * (1.0 + uMaterial._Body.z * lookNoise(p * 2.2 + 9.0));
        c *= 1.0 - uMaterial._Body.w * (1.0 - smoothstep(0.0, 0.8, d / max(seen, 1e-4)));
        a *= uMaterial._Body.x * (1.0 - uMaterial._Wear.x * smoothstep(-0.1, 0.6, lookNoise(p * 4.1 + 2.0) + 0.5 * lookNoise(p * 14.0)));
    }
    a *= thin * vPlace.z;
    if (a < 0.004) discard;
    c = lookGrade(c, uMaterial._Grade, uMaterial._Cast.rgb, uMaterial._Dark);
    outColor = vec4(c * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), a * uMaterial._Color.a);
}
