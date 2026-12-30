#version 450

// One vertex shader for every living effect of the world map (design/specs/2026-12-30-world-map-effects/boundary.md).
// RM_WorldEffects.cs fills the channels.
layout(location = 0) in vec3 inPosition; // @vertex Position required
layout(location = 2) in vec4 inColor;    // @vertex Color optional @default = vec4(1.0, 1.0, 1.0, 1.0)
layout(location = 3) in vec4 inUv0;      // @vertex TexCoord0 optional @default = vec4(0.0, 0.0, 0.0, 0.0)
layout(location = 4) in vec4 inUv1;      // @vertex TexCoord1 optional @default = vec4(0.0, 0.0, 0.0, 0.0)

layout(push_constant) uniform Push { mat4 modelMatrix; } push;

layout(location = 0) out vec4 vPlace;    // xy = place on the patch in tile widths, z = share (1 inside, 0 outside), w = tiles inward from the border, negative outside
layout(location = 1) out vec4 vWind;     // xy = the wind on the patch, length 1 (a town: the way to its dry land); z = way along a stream, 0 at its source and 1 at its goal; w = share of the mirror (a town: 1 at a shore)
layout(location = 2) out vec4 vTint;     // the colour of this biome or faction; a = a number of the effect
layout(location = 3) out vec3 vWorldPos;

layout(set = 0, binding = 0) uniform VertexUniforms
{
    mat4 ViewProj;
} uVertex;

void main()
{
    vec4 world = push.modelMatrix * vec4(inPosition, 1.0);
    gl_Position = uVertex.ViewProj * world;
    vPlace = inUv0;
    vWind = inUv1;
    vTint = inColor;
    vWorldPos = world.xyz;
}
