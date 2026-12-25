#version 450

layout(location = 0) in vec4 vColor; // the light of the open ground: glow, and how much sky is kept off (alpha)
layout(location = 1) in vec2 vUv;
layout(location = 2) in vec4 vHere;   // the light the game laid here

layout(location = 0) out vec4 outColor;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;      // @color @default = vec4(1.0, 1.0, 1.0, 1.0) - sky light colour, as LightOverlay's
    vec4 _MainTex_ST; // @default = vec4(0.0, 0.0, 1.0, 1.0)
    float _SwayHead;  // @default = 0.0 (consumed by RM_PlantPart.vert, kept for layout)
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _MainTex;

// LightOverlay.frag.glsl, without its halving.
vec3 light(vec4 v)
{
    vec3 sky = uMaterial._Color.rgb * (1.0 - v.a);
    vec3 c = sky + v.rgb;
    float most = 1.5 - 0.5 * min(sky.r, sky.b);
    if (c.r > most) c *= most / c.r;
    if (c.g > most) c *= most / c.g;
    if (c.b > most) c *= most / c.b;
    return c;
}

void main()
{
    if (texture(_MainTex, vUv * uMaterial._MainTex_ST.zw + uMaterial._MainTex_ST.xy).a < 0.35)
        discard; // where CutoutPlant draws nothing
    // The blend is 2 * dst * src, so a half leaves the picture as it is and one doubles it.
    outColor = vec4(clamp(0.5 * light(vColor) / max(light(vHere), vec3(0.004)), 0.0, 1.0), 0.5);
}
