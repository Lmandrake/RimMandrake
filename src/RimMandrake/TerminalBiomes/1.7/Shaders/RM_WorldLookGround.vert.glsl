#version 450

// One triangle of the ground joins the centres of three tiles that touch. RM_WorldLooks.cs fills the channels.
layout(location = 0) in vec3 inPosition; // @vertex Position required
layout(location = 3) in vec4 inUv0;      // @vertex TexCoord0 optional @default = vec4(0.0, 0.0, 0.0, 0.0)
layout(location = 4) in vec4 inUv1;      // @vertex TexCoord1 optional @default = vec4(0.0, 0.0, 0.0, 0.0)
layout(location = 5) in vec4 inUv2;      // @vertex TexCoord2 optional @default = vec4(0.0, 0.0, 0.0, 0.0)
layout(location = 6) in vec4 inUv3;      // @vertex TexCoord3 optional @default = vec4(0.0, 0.0, 0.0, 0.0)

layout(push_constant) uniform Push { mat4 modelMatrix; } push;

layout(location = 0) out vec4 vPlaceAB;  // the place on chart A and on chart B, in tile widths; the sun stands on the side of small u
layout(location = 1) out vec4 vPlaceC;   // the place on chart C; z, w = share of chart B and of chart C
layout(location = 2) out vec4 vShare;    // share of the three biomes of this triangle; w = share of the sea
layout(location = 3) out vec4 vHigh;     // x = share of hills, y = of mountains, z = of dust
layout(location = 4) out vec3 vWorldPos;

layout(set = 0, binding = 0) uniform VertexUniforms
{
    mat4 ViewProj;
} uVertex;

void main()
{
    vec4 world = push.modelMatrix * vec4(inPosition, 1.0);
    gl_Position = uVertex.ViewProj * world;
    vPlaceAB = inUv0;
    vPlaceC = inUv1;
    vShare = inUv2;
    vHigh = inUv3;
    vWorldPos = world.xyz;
}
