#version 450

// A piece of the belt round the terminator (design/specs/2026-12-30-asteroid-line/belt.md): a square that turns to the camera here, so that the mesh never
// changes. RM_WorldBelt.cs fills the channels. The rocks go on to RM_WorldAsteroid.frag.glsl, the dust to RM_WorldAsteroidDust.frag.glsl.
layout(location = 0) in vec3 inPosition; // @vertex Position required
layout(location = 2) in vec4 inColor;    // @vertex Color optional @default = vec4(0.0, 0.0, 0.0, 0.0)
layout(location = 3) in vec4 inUv0;      // @vertex TexCoord0 optional @default = vec4(0.0, 0.0, 0.0, 1.0)
layout(location = 4) in vec4 inUv1;      // @vertex TexCoord1 optional @default = vec4(0.0, 0.0, 0.0, 1.0)
layout(location = 5) in vec4 inUv2;      // @vertex TexCoord2 optional @default = vec4(0.3, 0.3, 0.3, 0.0)
layout(location = 6) in vec4 inUv3;      // @vertex TexCoord3 optional @default = vec4(0.3, 0.3, 0.3, 0.0)

layout(push_constant) uniform Push { mat4 modelMatrix; } push;

layout(location = 0) out vec3 vWorldPos;     // the same channels as RM_WorldAsteroid.vert.glsl
layout(location = 1) flat out vec4 vHalo;
layout(location = 2) flat out vec4 vBall;
layout(location = 3) flat out vec4 vTurn;
layout(location = 4) flat out vec4 vStone;
layout(location = 5) flat out vec4 vOre;

layout(set = 0, binding = 0) uniform VertexUniforms
{
    mat4 ViewProj;
} uVertex;

const float Lines = 900.0;                   // a piece is never drawn thinner than a line of a screen with this many: it grows and thins out instead
const float Near = 6.0, Clear = 45.0;        // so close to the camera a piece is gone, and so far it is whole

void main()
{
    mat4 m = transpose(uVertex.ViewProj);
    vec3 across = m[0].xyz, upward = m[1].xyz;                    // the ways across and up the screen, each as long as the lens makes it
    vec3 mid = (push.modelMatrix * vec4(inPosition, 1.0)).xyz;
    float depth = (uVertex.ViewProj * vec4(mid, 1.0)).w, line = max(depth, 0.0) * 2.0 / (Lines * length(upward));
    float size = max(inUv0.z, 0.62 * line), thin = inUv0.z / size;
    vec2 corner = inUv0.xy * (size * 1.10 + line);
    vec4 world = vec4(mid + normalize(across) * corner.x + normalize(upward) * corner.y, 1.0);
    gl_Position = uVertex.ViewProj * world;
    vWorldPos = world.xyz;
    vHalo = inColor;
    vBall = vec4(mid, size);
    vTurn = vec4(inUv1.xyz, inUv0.w * thin * thin * smoothstep(Near, Clear, depth));
    vStone = inUv2;
    vOre = inUv3;
}
