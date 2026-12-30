#version 450
#include "RM_WorldFx.glsl"
#include "RM_WorldFxLightning.glsl"

// The clouds of a planet that keeps one face to its sun, seen from far away: white streams that rise off the Scald and fan out toward the edge
// of night, the Stormwall that stands there as a ring and never leaves, faint dust over the sun desert, and a clear night.
// The shapes come from one picture (World/RM_Clouds/Clouds, made by TerminalBiomes/Tools/bake_world_clouds.py): across = the turn about the
// sun line, up = the arc from the sun, 0 to 130 degrees; red = streams, green = Stormwall. vPlace.x = the turn where the Scald lies.
layout(set = 2, binding = 1) uniform sampler2D _Clouds;

vec2 dx, dy;

vec2 cloudAt(vec2 m, float soft)                                                                          // soft = how many times wider it looks
{
    return textureGrad(_Clouds, vec2(m.x, 1.0 - m.y), dx * soft, dy * soft).rg;                           // the game reads a picture from its top row
}

// The streams flow outward: two copies ride for `ride` seconds each and melt into each other.
float streams(vec2 m, float t, float soft)
{
    const float ride = 90.0, way = 0.030;
    float v = 0.0;
    for (int k = 0; k < 2; k++)
    {
        float f = fract(t / ride + 0.5 * float(k));
        v += cloudAt(m - vec2(0.0, (f - 0.5) * way), soft).r * (1.0 - abs(2.0 * f - 1.0));
    }
    return v;
}

// The Stormwall turns about the sun line, and a second wind passes over it the other way, so its heads swell and sink.
float wall(vec2 m, float t, float soft)
{
    float a = cloudAt(m + vec2(t * 0.00030, 0.0), soft).g, b = cloudAt(vec2(0.37 - m.x + t * 0.00042, m.y + 0.004), soft).g;
    return clamp(a * (0.70 + 0.55 * b) + 0.35 * b * (1.0 - a), 0.0, 1.0);
}

void main()
{
    float t = uMaterial._RMTime;
    vec3 wind = fxWind();
    float arc = wind.x * 0.02576 * 57.29578;                                                              // degrees from the point under the sun
    vec2 m = vec2((wind.y - vPlace.x) / 6.2832 + 0.25, arc / 130.0);
    vec2 other = vec2(fract(wind.y / 6.2832), m.y);                                                       // its step lies elsewhere than that of m
    dx = dFdx(m); dy = dFdy(m);
    vec2 ox = dFdx(other), oy = dFdy(other);
    if (abs(ox.x) < abs(dx.x)) dx = ox;
    if (abs(oy.x) < abs(dy.x)) dy = oy;

    float night = smoothstep(86.0, 97.0, arc), open = 1.0 - smoothstep(96.0, 108.0, arc);
    float high = streams(m, t, 1.0) * open, storm = wall(m, t, 1.0);
    high = clamp(high * (0.38 + 1.05 * fxThreads(wind, 2.2, 4.5, t * 0.006, 2.0 * seaRough(wind.xx * 0.2 + wind.y * 9.0))), 0.0, 1.0);     // long threads on the wind

    // The sun stands at arc 0 and its light comes along the ground here, so what lies toward a smaller arc takes light away, more so near the edge of night.
    float inHigh = 0.0, inStorm = 0.0, reach = 0.0035;
    for (int k = 0; k < 3; k++)
    {
        vec2 to = m - vec2(0.0, reach);
        inHigh += streams(to, t, 2.0 + 2.0 * float(k)) * open;
        inStorm += wall(to, t, 2.0 + 2.0 * float(k));
        reach *= 2.1;
    }
    float litHigh = exp(-inHigh * mix(0.18, 0.55, smoothstep(30.0, 88.0, arc))), litStorm = exp(-inStorm * 1.15);
    float shade = 1.0 - exp(-(inHigh + inStorm) * 0.55);                                                   // the shadow on the ground

    float a = smoothstep(0.02, 0.72, high) * 0.88;
    vec3 white = mix(vec3(0.97, 0.98, 1.0), vec3(1.0, 0.85, 0.68), smoothstep(58.0, 88.0, arc));          // the low sun is warm
    vec3 cover = mix(vec3(0.60, 0.62, 0.67), white, litHigh) * mix(1.0, 0.10, night);

    float b = smoothstep(0.05, 0.62, storm) * 0.95;
    vec3 slate = mix(vec3(0.165, 0.170, 0.195), vec3(0.052, 0.062, 0.088), night) * (0.55 + 0.80 * storm);
    vec3 dark = slate + vec3(0.80, 0.56, 0.38) * litStorm * (1.0 - smoothstep(84.0, 95.0, arc)) * (0.45 + 0.55 * storm)
        + vec3(0.040, 0.052, 0.080) * litStorm;                                                            // the last light on its heads

    vec2 low = vec2(cos(wind.y), sin(wind.y)) * wind.x * 0.055;                                           // dust: a flat place round the point under the sun
    float dust = smoothstep(0.44, 0.80, fxDrift(low, vec2(0.8, 0.5), t, 0.02, 80.0, 1.0)) * (1.0 - smoothstep(12.0, 34.0, arc)) * 0.16;

    // cover over cover: dust, then shadow, then streams, then the Stormwall on top
    float alpha = dust;
    vec3 c = vec3(0.86, 0.70, 0.50) * dust;
    float s = 0.42 * shade * (1.0 - night);
    c *= 1.0 - s; alpha = alpha + s * (1.0 - alpha);
    c = mix(c, cover, a); alpha = mix(alpha, 1.0, a);
    c = mix(c, dark, b); alpha = mix(alpha, 1.0, b);

    vec3 light = vec3(0.0);
    if (storm > 0.02)
    {
        vec2 q = vec2(fract(m.x) * 44.0 * 5.5, wind.x);
        vec2 bend = vec2(seaRough(q * 0.7), seaRough(q * 0.7 + 21.0)) - 0.5;
        light = fxLightning(q, bend, 0.30 + 0.45 * storm, t, 0.07, 44.0) * storm;
    }
    fxOut(light, c / max(alpha, 1e-4), alpha);
}
