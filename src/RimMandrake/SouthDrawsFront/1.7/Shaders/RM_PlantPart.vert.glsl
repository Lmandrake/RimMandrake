#version 450

// A part of a printed plant quad, for the fog mask, the relight and the veil over a copy.
#include "RM_PlantSway.glsl"

layout(location = 0) in vec3 inPosition; // @vertex Position required
layout(location = 2) in vec4 inColor;    // @vertex Color optional @default = vec4(1.0, 1.0, 1.0, 1.0) - wanted light, or veil
layout(location = 3) in vec4 inUv0;      // @vertex TexCoord0 optional @default = vec4(0.0, 0.0, 0.0, 0.0) - uv, lift, fall seed
layout(location = 4) in vec4 inUv1;      // @vertex TexCoord1 optional @default = vec4(0.0, 0.0, 0.0, 0.0) - the quad: x0, x1, z0, z1
layout(location = 5) in vec4 inUv2;      // @vertex TexCoord2 optional @default = vec4(0.0, 0.0, 0.0, 0.0) - corner weight * wind: BL, TL, TR, BR
layout(location = 6) in vec4 inUv3;      // @vertex TexCoord3 optional @default = vec4(0.0, 0.0, 0.0, 0.0) - the light that lies there

layout(push_constant) uniform Push { mat4 modelMatrix; } push;

layout(location = 0) out vec4 vColor;
layout(location = 1) out vec2 vUv;
layout(location = 2) out vec4 vHere;

layout(set = 0, binding = 0) uniform VertexUniforms
{
    mat4 ViewProj;
} uVertex;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;      // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _MainTex_ST; // @default = vec4(0.0, 0.0, 1.0, 1.0)
    float _SwayHead;  // @default = 0.0
} uMaterial;

void main()
{
    vec3 pos = inPosition + plantSway(uMaterial._SwayHead, inUv1, inUv2);
    pos.y += inUv0.z;
    gl_Position = uVertex.ViewProj * push.modelMatrix * vec4(pos, 1.0);
    vColor = inColor;
    vUv = inUv0.xy;
    vHere = inUv3;
}
