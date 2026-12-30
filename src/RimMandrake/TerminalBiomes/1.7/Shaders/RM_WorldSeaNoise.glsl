// Shared by the planet looks of the seas (RM_WorldScaldBoil, RM_WorldScaldSteam, RM_WorldGreyMilk). Everything is computed from the
// place on the planet, never read from a picture, so no look repeats across a sea.
const vec3 NightColor = vec3(0.482, 0.603, 0.682);   // the three light numbers are the game's own (WorldOcean.frag.glsl)
const float DayNightStart = 0.45;
const float DayNightEnd   = 0.55;

vec3 seaSunLight(vec3 normal, vec3 lightDir)
{
    if (dot(lightDir, lightDir) < 1e-6)
        return vec3(1.0);
    float light = 1.0 - (dot(normal, normalize(lightDir)) * 0.5 + 0.5);
    return mix(NightColor, vec3(1.0), clamp((light - DayNightStart) / (DayNightEnd - DayNightStart), 0.0, 1.0));
}

// Whole-number arithmetic: the same place gives the same number wherever the compiler puts the call. A hash of fractions does not: where
// its value lies at the wrap from 1 to 0 two calls disagree, and the noise is cut there in a straight line that never moves.
vec2 seaHash2(vec2 p)
{
    uvec2 v = uvec2(ivec2(floor(p * 256.0 + 0.5)));
    v = v * 1664525u + 1013904223u;
    v.x += v.y * 1664525u; v.y += v.x * 1664525u;
    v ^= v >> 16u;
    v.x += v.y * 1664525u; v.y += v.x * 1664525u;
    v ^= v >> 16u;
    return vec2(v >> 8u) / 16777216.0;
}

float seaHash(vec2 p)
{
    return seaHash2(p).x;
}

float seaNoise(vec2 p)
{
    vec2 i = floor(p), f = fract(p);
    f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(seaHash(i), seaHash(i + vec2(1.0, 0.0)), f.x),
               mix(seaHash(i + vec2(0.0, 1.0)), seaHash(i + vec2(1.0, 1.0)), f.x), f.y);
}

// Two octaves: enough to bend another noise.
float seaRough(vec2 p)
{
    return (seaNoise(p) * 2.0 + seaNoise(mat2(1.6, 1.2, -1.2, 1.6) * p + 17.3)) / 3.0;
}

float seaFbm(vec2 p)
{
    float v = 0.0, a = 0.5;
    for (int o = 0; o < 4; o++)
    {
        v += a * seaNoise(p);
        p = mat2(1.6, 1.2, -1.2, 1.6) * p + 17.3;
        a *= 0.5;
    }
    return v / 0.9375;
}
