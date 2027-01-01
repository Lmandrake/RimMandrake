#version 450
#include "RM_WorldLookShared.glsl"

// The city that covers a land, seen from orbit: the plan of it round its hub, and the great mount in the middle. BuildCity of RM_WorldLooks.cs fills the channels.
layout(location = 0) in vec4 vColor;
layout(location = 1) in vec4 vPlace;     // xy = place on the plan; z = share of the city; w = strength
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
    vec4 _Edge;     // @default = vec4(0.47, 0.34, 0.3, 1.0)      x = the share at which the plan ends; y = how slowly it sinks into the land there; z = how far that line wanders; w = gain
    vec4 _Dust;     // @default = vec4(0.77, 0.63, 0.46, 0.3)     the colour of the dust that is blown over the city, and how much of it
    vec4 _Far;      // @default = vec4(2.6, 0.0075, 0.0145, 6.9)  x = width of a tile; y, z = tile widths in one pixel at which the plan is gone and whole; w = how many mounts wide the plan is
    vec4 _Grade;    // @default = vec4(1.0, 1.0, 0.0, 1.0)
    vec4 _Cast;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Dark;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _MainTex;
layout(set = 2, binding = 2) uniform sampler2D _Mount;

void main()
{
    vec3 c = texture(_MainTex, vPlace.xy).rgb;
    vec2 at = (vPlace.xy - 0.5) * uMaterial._Far.w + 0.5;                                 // the place on the picture of the mount
    vec4 mount = texture(_Mount, at);
    float px = max(length(dFdx(vWorldPos)), length(dFdy(vWorldPos))) / uMaterial._Far.x;
    vec2 off = abs(vPlace.xy - 0.5), out2 = abs(at - 0.5);
    vec3 p = vWorldPos / uMaterial._Far.x;                                                // a place, in tile widths
    float blown = lookNoise(p * 0.45 + 11.0) * 0.5 + lookNoise(p * 1.3 + 5.0) * 0.3 + lookNoise(p * 3.7) * 0.2;
    float inside = vPlace.z + (lookLum(c) - 0.36) * 0.22 + blown * uMaterial._Edge.z;     // the line wanders, and takes whole blocks with it
    float a = smoothstep(uMaterial._Edge.x, uMaterial._Edge.x + uMaterial._Edge.y, inside)
            * (1.0 - smoothstep(0.47, 0.5, max(off.x, off.y)))                            // past the edge of the plan the streets go on
            * smoothstep(uMaterial._Far.y, uMaterial._Far.z, px);
    float m = mount.a * (1.0 - step(0.5, max(out2.x, out2.y)));
    float bury = uMaterial._Dust.w * smoothstep(-0.15, 0.55, blown + 0.9 * (0.85 - vPlace.z));       // most of it lies at the border
    c = mix(mix(c, uMaterial._Dust.rgb, bury), mount.rgb, m) * uMaterial._Edge.w;
    a = max(a, m * smoothstep(0.35, 0.6, vPlace.z)) * vPlace.w;
    if (a < 0.004) discard;
    c = lookGrade(c, uMaterial._Grade, uMaterial._Cast.rgb, uMaterial._Dark);
    outColor = vec4(c * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), a * uMaterial._Color.a);
}
