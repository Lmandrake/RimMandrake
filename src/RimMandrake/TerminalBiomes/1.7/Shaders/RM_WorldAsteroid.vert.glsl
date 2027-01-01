#version 450

// An asteroid of the world map (design/specs/2026-12-30-asteroid-line/look.md): a square that faces the camera. RM_WorldAsteroids.cs fills the channels.
layout(location = 0) in vec3 inPosition; // @vertex Position required
layout(location = 2) in vec4 inColor;    // @vertex Color optional @default = vec4(0.0, 0.0, 0.0, 0.0)
layout(location = 3) in vec4 inUv0;      // @vertex TexCoord0 optional @default = vec4(0.0, 0.0, 0.0, 1.0)
layout(location = 4) in vec4 inUv1;      // @vertex TexCoord1 optional @default = vec4(0.0, 0.0, 0.0, 1.0)
layout(location = 5) in vec4 inUv2;      // @vertex TexCoord2 optional @default = vec4(0.3, 0.3, 0.3, 0.0)
layout(location = 6) in vec4 inUv3;      // @vertex TexCoord3 optional @default = vec4(0.3, 0.3, 0.3, 0.0)

layout(push_constant) uniform Push { mat4 modelMatrix; } push;

layout(location = 0) out vec3 vWorldPos;
layout(location = 1) flat out vec4 vHalo;    // the light round one that is chosen or searched for; a = its strength
layout(location = 2) flat out vec4 vBall;    // its middle and its farthest point from there, in units of the planet
layout(location = 3) flat out vec4 vTurn;    // xyz of the quaternion that turns the rock (w is not less than 0); w = how much of it shows
layout(location = 4) flat out vec4 vStone;   // the colour of the stone; w = number of the rock on the sheet, and its shine in the fraction
layout(location = 5) flat out vec4 vOre;     // the colour of the ore; w = how much of it shows, 2 more when a lamp stands on it, 4 more when the halo colour lies on the stone itself, 8 more for one that throws a shadow on the ground

layout(set = 0, binding = 0) uniform VertexUniforms
{
    mat4 ViewProj;
} uVertex;

void main()
{
    vec4 world = push.modelMatrix * vec4(inPosition, 1.0);
    gl_Position = uVertex.ViewProj * world;
    vWorldPos = world.xyz;
    vHalo = inColor;
    vBall = inUv0;
    vTurn = inUv1;
    vStone = inUv2;
    vOre = inUv3;
}
