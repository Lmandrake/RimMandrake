#version 450
#include "RM_WorldLookShared.glsl"

layout(location = 0) in vec4 vPlaceAB;
layout(location = 1) in vec4 vPlaceC;
layout(location = 2) in vec4 vShare;
layout(location = 3) in vec4 vHigh;
layout(location = 4) in vec3 vWorldPos;

layout(location = 0) out vec4 outColor;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;    // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Paper;    // @default = vec4(0.85, 0.8, 0.7, 14.0)      mean colour of the paper picture; tiles in one repeat
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _MainTex;

// The paper lies over the whole globe and multiplies what is under it. Its own mean is taken out, so it stains and does not darken.
void main()
{
    float k = 1.0 / uMaterial._Paper.w;
    vec3 w = pow(max(vec3(1.0 - vPlaceC.z - vPlaceC.w, vPlaceC.zw), 0.0), vec3(3.0));
    w /= w.x + w.y + w.z;
    vec3 c = w.x * texture(_MainTex, vPlaceAB.xy * k).rgb + w.y * texture(_MainTex, vPlaceAB.zw * k).rgb + w.z * texture(_MainTex, vPlaceC.xy * k).rgb;
    vec3 stain = w.x * texture(_MainTex, vPlaceAB.xy * k * 0.17).rgb + w.y * texture(_MainTex, vPlaceAB.zw * k * 0.17).rgb + w.z * texture(_MainTex, vPlaceC.xy * k * 0.17).rgb;
    c *= mix(vec3(1.0), min(stain / max(uMaterial._Paper.rgb, vec3(0.05)), vec3(1.15)), 0.9);               // the same paper far larger: its stains are seen from the globe
    c = mix(vec3(1.0), min(c / max(uMaterial._Paper.rgb, vec3(0.05)), vec3(1.0)), uMaterial._Color.a);
    outColor = vec4(c, 1.0);
}
