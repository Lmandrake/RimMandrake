#version 450

// A part of a printed plant quad drawn once more over an animal: PlantWindSway.vert's outputs, for the game's CutoutPlant.frag.
#include "RM_PlantSway.glsl"

layout(location = 0) in vec3 inPosition; // @vertex Position required
layout(location = 3) in vec4 inUv0;      // @vertex TexCoord0 optional @default = vec4(0.0, 0.0, 0.0, 0.0) - uv, lift, fall seed
layout(location = 4) in vec4 inUv1;      // @vertex TexCoord1 optional @default = vec4(0.0, 0.0, 0.0, 0.0) - the quad: x0, x1, z0, z1
layout(location = 5) in vec4 inUv2;      // @vertex TexCoord2 optional @default = vec4(0.0, 0.0, 0.0, 0.0) - corner weight * wind: BL, TL, TR, BR

layout(push_constant) uniform Push { mat4 modelMatrix; } push;

layout(location = 1) out vec2 vUv;
layout(location = 2) flat out float vFallSeed;

layout(set = 0, binding = 0) uniform VertexUniforms
{
    mat4 ViewProj;
} uVertex;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;
    vec4 _MainTex_ST;
    float _SwayHead;
} uMaterial;

void main()
{
    vec3 pos = inPosition + plantSway(uMaterial._SwayHead, inUv1, inUv2);
    gl_Position = uVertex.ViewProj * push.modelMatrix * vec4(pos, 1.0);
    vUv = inUv0.xy;
    vFallSeed = inUv0.w;
}
