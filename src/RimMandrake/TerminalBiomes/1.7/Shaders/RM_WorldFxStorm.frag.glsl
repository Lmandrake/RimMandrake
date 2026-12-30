#version 450
#include "RM_WorldFx.glsl"

// Lightning inside the storm clouds over the Abyss, at the edge of night: silent, soft and seldom. A flash lights one bank of cloud from
// within; the clouds themselves are only a thin dark haze.
void main()
{
    vec2 q = vPlace.xy;
    float t = uMaterial._RMTime;
    float sun = dot(normalize(vWorldPos), -normalize(uFragment.SunDir.xyz + vec3(0.0, 0.0, 1e-9)));
    float edge = smoothstep(-0.62, -0.30, sun) * (1.0 - smoothstep(0.02, 0.20, sun));                    // the band where night begins
    float inside = smoothstep(0.25, 0.85, vPlace.z) * edge;
    if (inside <= 0.002) { outColor = vec4(0.0); return; }
    vec2 p = q * 0.42;
    vec2 bend = vec2(seaRough(p * 1.6 + t * 0.01), seaRough(p * 1.6 + 21.0)) - 0.5;
    float cloud = fxDrift(q, vec2(0.8, 0.6), t, 0.030, 90.0, 0.42);
    float bank = smoothstep(0.34, 0.60, cloud);
    float top = clamp(0.30 + (cloud - fxDrift(q + vec2(-0.35, 0.40), vec2(0.8, 0.6), t, 0.030, 90.0, 0.42)) * 3.2 + (cloud - 0.5) * 0.9, 0.0, 1.0);   // the last light on the heads of the clouds

    vec3 light = vec3(0.0);
    vec2 c = q / 5.5, i = floor(c), f = fract(c);
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y);
            float h = seaHash(i + g + 3.0), slow = 9.0 + 14.0 * h, clock = t / slow + h * 47.0, turn = floor(clock);
            if (seaHash(i + g + turn * 5.1) > 0.16) continue;
            float age = fract(clock) * slow;                                                              // seconds since this flash began
            if (age > 1.5) continue;
            float beat = exp(-age * 5.0) * smoothstep(0.0, 0.07, age) + 0.75 * exp(-max(age - 0.32, 0.0) * 4.0) * smoothstep(0.30, 0.38, age);
            vec2 at = (f - g - 0.2 - 0.6 * seaHash2(i + g + turn * 2.3)) * 5.5;
            float r = length(at + bend * 2.5);
            float shape = (exp(-r * r * 0.25) * 0.6 + exp(-r * r * 1.6) * 0.8) * (0.10 + 1.25 * smoothstep(0.34, 0.72, cloud));
            light += mix(vec3(0.60, 0.70, 1.0), vec3(0.86, 0.82, 1.0), h) * shape * beat;
        }
    fxOut(light * 0.75 * inside, mix(vec3(0.035, 0.040, 0.058), vec3(0.235, 0.255, 0.300), top), bank * inside * 0.72);
}
