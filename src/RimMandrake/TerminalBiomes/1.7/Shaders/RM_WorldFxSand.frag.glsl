#version 450
#include "RM_WorldFx.glsl"

// Blowing sand: long thin veils run over the sun desert toward the point under the sun, as its ground wind does. Near that point the hot
// air wavers a little.
void main()
{
    float t = uMaterial._RMTime, px = fxPixel(vPlace.xy);
    vec2 q = vPlace.xy;
    vec3 w = fxWind();
    float inside = smoothstep(0.35, 0.80, vPlace.z);
    float bend = (seaNoise(q * 0.15) - 0.5) * 2.6 + (seaNoise(q * 0.7 + vec2(t * 0.05, 0.0)) - 0.5) * 0.4;
    w.x += (seaRough(q * 0.55 + 90.0) - 0.5) * 7.0;                                                        // a veil ends in rags, not on a straight line
    float gust = smoothstep(0.38, 0.80, fxThreads(w, 5.5, 3.0, -t * 0.45, bend));                       // the veils come in gusts, with quiet between
    float veil = fxThreads(w, 0.62, 11.0, -t * 0.95, bend);
    float grain = mix(fxThreads(w, 0.17, 22.0, -t * 1.5, bend), 0.5, smoothstep(0.05, 0.14, px));
    float a = gust * smoothstep(0.44, 0.80, veil * 0.70 + grain * 0.32);
    float shade = gust * smoothstep(0.44, 0.80, fxThreads(w + vec3(0.35, 0.0, 0.0), 0.62, 11.0, -t * 0.95, bend + 0.22)) * 0.25;
    float day = 1.0 - fxNight();
    float arc = w.x * 0.02576;                                                                            // the way from the point under the sun, in radians
    float hot = 1.0 - smoothstep(0.30, 0.62, arc);
    float shimmer = 0.0;
    if (hot > 0.0)
    {
        vec2 s = q * 1.9 + (vec2(seaNoise(q * 3.1 + vec2(0.0, t * 0.8)), seaNoise(q * 3.1 + vec2(9.0, -t * 0.7))) - 0.5) * 0.9;
        shimmer = (seaNoise(s * vec2(1.0, 2.6) + vec2(0.0, -t * 0.9)) - 0.5) * hot * (1.0 - 0.6 * smoothstep(0.10, 0.4, px));
    }
    vec3 cover = mix(vec3(1.0, 0.91, 0.73), vec3(0.42, 0.30, 0.18), clamp(shade * (1.0 - a), 0.0, 1.0)) * mix(0.5, 1.0, day);
    float alpha = max(a * 0.54, shade * 0.85) * inside;
    fxOut(vec3(1.0, 0.92, 0.74) * max(shimmer, 0.0) * 0.14 * inside * day, cover, alpha + max(-shimmer, 0.0) * 0.10 * inside * day);
}
