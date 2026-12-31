#version 450
#include "RM_WorldSeaNoise.glsl"
#include "RM_WorldFxRings.glsl"

// Dust that hangs between the rocks of the belt (design/specs/2026-12-30-asteroid-line/belt.md): a soft ball, torn by a noise that stands in space.
layout(location = 0) in vec3 vWorldPos;      // the channels stand in RM_WorldAsteroidBelt.vert.glsl
layout(location = 1) flat in vec4 vHalo;
layout(location = 2) flat in vec4 vBall;
layout(location = 3) flat in vec4 vTurn;
layout(location = 4) flat in vec4 vStone;
layout(location = 5) flat in vec4 vOre;

layout(location = 0) out vec4 outColor;

layout(set = 0, binding = 1) uniform FragmentUniforms
{
    vec4 SunDir;
    mat4 WorldToCamera;
    mat4 ViewProj;
} uFragment;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;       // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Rings;       // @default = vec4(0.0, 1.0, 0.0, 0.0)       as in RM_WorldAsteroid.frag.glsl
    vec4 _Veil;        // @default = vec4(1.0, 1.0, 0.0, 0.0)       as in RM_WorldAsteroid.frag.glsl
    float _RMTime;     // @default = 0.0
} uMaterial;

const float Planet = 100.0;

float puff(vec3 p)
{
    float z = floor(p.z), f = p.z - z;
    vec2 a = p.xy + seaHash2(vec2(z, 3.0)) * 40.0, b = p.xy + seaHash2(vec2(z + 1.0, 3.0)) * 40.0;
    return mix(seaNoise(a), seaNoise(b), f * f * (3.0 - 2.0 * f));
}

void main()
{
    vec3 eye = -(uFragment.WorldToCamera[3].xyz * mat3(uFragment.WorldToCamera)), see = normalize(vWorldPos - eye), sun = -normalize(uFragment.SunDir.xyz + vec3(0.0, 0.0, 1e-9));
    float along = dot(vBall.xyz - eye, see);
    vec3 at = eye + see * along;
    float off = length(at - vBall.xyz) / vBall.w, soft = max(1.0 - off * off, 0.0);
    float toMid = -dot(eye, see), miss = length(eye + see * toMid), before = 1.0 - smoothstep(Planet, Planet + 0.6, miss);
    float seen = vTurn.w * uMaterial._Veil.x * soft * soft;
    seen *= along > toMid ? 1.0 - before : mix(1.0, uMaterial._Veil.y, before);
    if (seen < 0.002) { outColor = vec4(0.0); return; }

    float torn = 0.62 * puff(at * 0.42) + 0.38 * puff(at * 1.30 + 9.0);
    seen *= smoothstep(0.22, 0.80, torn);

    float day = dot(at, sun) / Planet, far = length(at / Planet - sun * day), lit = max(smoothstep(0.975, 1.035, far), step(0.0, day));
    float through = max(dot(see, sun), 0.0);
    vec3 light = vStone.rgb * vStone.rgb * (vec3(1.30, 1.22, 1.10) * lit * (0.55 + 1.6 * through * through * through) + vec3(0.020, 0.026, 0.036));
    light = pow(min(light, vec3(1.0)), vec3(1.0 / 2.2));

    if (uMaterial._Rings.w > 0.003)
    {
        float slope = dot(uMaterial._Rings.xyz, see), way = abs(slope) > 1e-4 ? -dot(uMaterial._Rings.xyz, eye) / slope : -1.0;
        if (way > 0.0 && way < along) seen *= 1.0 - ringDust(length(eye + see * way) / Planet, 0.01) * smoothstep(4.6, 8.6, length(eye) / Planet) * 0.92 * uMaterial._Rings.w;
    }
    outColor = vec4(light * uMaterial._Color.rgb, 1.0) * clamp(seen, 0.0, 1.0);
}
