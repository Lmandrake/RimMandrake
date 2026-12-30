#version 450

// The game's own WorldOcean.frag.glsl (1.7) without its depth tint and coast glow: the sea shows its painted face.

layout(location = 0) in vec4 vColor;
layout(location = 2) in vec3 vWorldPos;

layout(location = 0) out vec4 outColor;

layout(set = 0, binding = 1) uniform FragmentUniforms
{
    vec4 SunDir;
    mat4 WorldToCamera;
    mat4 ViewProj;
} uFragment;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;      // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _MainTex_ST; // @default = vec4(0.0, 0.0, 1.0, 1.0)
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _MainTex;

layout(set = 2, binding = 2) uniform sampler2D _MacroTex; // global

layout(set = 2, binding = 3) uniform sampler2D _MaskTex; // never read. RimWorld logs a red error for each sea tile whose landmark has a mask when it is not here

const float BiomeTextureUVMultiplier = 40.0;
const float MacroTextureUVMultiplier = 3.0;

const vec3 NightColor = vec3(0.482, 0.603, 0.682);
const vec3 DayColor   = vec3(1.0, 1.0, 1.0);
const float DayNightStart = 0.45;
const float DayNightEnd   = 0.55;

const float WaterSpecularAttenuation = 0.15;
const float WaterShininess = 15.0;

vec2 sphereCoordsToUV(vec3 n)
{
    float ax = abs(n.x), ay = abs(n.y), az = abs(n.z);
    float maxAxis, uc, vc;
    if (ax >= ay && ax >= az) { maxAxis = ax; vc = n.y; uc = n.x > 0.0 ? -n.z : n.z; }
    else if (ay >= ax && ay >= az) { maxAxis = ay; uc = n.x; vc = n.y > 0.0 ? -n.z : n.z; }
    else { maxAxis = az; vc = n.y; uc = n.z > 0.0 ? n.x : -n.x; }
    return vec2(0.5 * (uc / maxAxis + 1.0), 0.5 * (vc / maxAxis + 1.0));
}

vec3 sunDiffuseLight(vec3 normal, vec3 lightDir)
{
    if (dot(lightDir, lightDir) < 1e-6)
        return DayColor;
    float light = 1.0 - (dot(normal, normalize(lightDir)) * 0.5 + 0.5);
    float t = (light - DayNightStart) / (DayNightEnd - DayNightStart);
    return mix(NightColor, DayColor, clamp(t, 0.0, 1.0));
}

vec4 oceanSpecularColor(vec3 normal, vec3 lightDir)
{
    vec3 viewDirection = -vec3(uFragment.WorldToCamera[0][2], uFragment.WorldToCamera[1][2], uFragment.WorldToCamera[2][2]); 
    return vec4(WaterSpecularAttenuation * pow(max(0.0, dot(reflect(-lightDir, normal), viewDirection)), WaterShininess));
}

void main()
{
    vec3 normal = normalize(vWorldPos);
    vec2 uv = sphereCoordsToUV(normal) * vec2(1.0, -1.0); // unity textures are bottom up, repeat wrap does the rest

    vec4 fin = texture(_MainTex, uv * BiomeTextureUVMultiplier);
    fin *= texture(_MacroTex, uv * MacroTextureUVMultiplier);   // macro overlay, before sea depth (per getOceanColor)

    fin.rgb *= sunDiffuseLight(normal, uFragment.SunDir.xyz);
    fin += oceanSpecularColor(normal, uFragment.SunDir.xyz);
    fin.a = 1.0;
    outColor = fin;
}
