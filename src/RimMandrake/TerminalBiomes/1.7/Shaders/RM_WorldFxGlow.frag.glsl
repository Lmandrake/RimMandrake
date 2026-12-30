#version 450
#include "RM_WorldFx.glsl"

// Life that glows on the night side. tint = the colour of the light of this biome; its a says how it lies: 1 = moss, soft light over the
// whole floor; 0 = single plants, faint points far apart. It breathes slowly, and it is seen only where the globe is dark.
const vec3 Lilac = vec3(0.60, 0.44, 0.92);

float points(vec2 p, float t, float px, float often)
{
    vec2 i = floor(p), f = fract(p);
    float sum = 0.0;
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y), h = seaHash2(i + g);
            float k = seaHash(i * 1.0 + g + 71.0);
            if (k > often) continue;
            float r = length(g + 0.2 + 0.6 * h - f), size = 0.045 + 0.05 * h.x;
            float wide = size + px * 0.8;                                             // from far away a point is wider and weaker
            float breath = 0.55 + 0.45 * sin(t * (0.25 + 0.35 * h.y) + 40.0 * k);
            sum += (exp(-r * r / (wide * wide)) + 0.22 * exp(-r * r / (wide * wide * 9.0))) * breath * (size * size) / (wide * wide);
        }
    return sum;
}

void main()
{
    float dark = fxNight(), t = uMaterial._RMTime;
    vec2 q = vPlace.xy;
    float inside = smoothstep(0.40, 0.75, vPlace.z + 0.6 * (seaRough(q * 1.4) - 0.5));
    if (dark * inside <= 0.002) { outColor = vec4(0.0); return; }
    float px = fxPixel(q), moss = clamp(vTint.a, 0.0, 1.0);
    vec3 light = vec3(0.0);
    if (moss > 0.01)
    {
        vec2 bend = vec2(seaNoise(q * 0.7), seaNoise(q * 0.7 + 33.0)) - 0.5;
        float beds = seaFbm(q * 0.62 + bend * 1.4);
        float breath = 0.72 + 0.28 * sin(t * 0.33 + 9.0 * seaNoise(q * 0.18 + 5.0));
        float bed = smoothstep(0.46, 0.74, beds);
        float speck = smoothstep(0.42, 0.85, seaFbm(q * 5.2 + bend * 3.0));
        float fine = 1.0 - smoothstep(0.03, 0.12, px);
        vec3 hue = mix(vTint.rgb, Lilac, smoothstep(0.52, 0.70, seaNoise(q * 0.21 + 60.0)));
        light += hue * bed * breath * mix(0.34, 0.16 + 0.62 * speck, fine) * 0.52 * moss;
        light += mix(hue, vec3(0.75, 0.95, 1.0), 0.4) * points(q * 2.4, t, px * 2.4, 0.5) * bed * 0.42 * moss;
    }
    if (moss < 0.99)
    {
        float grove = smoothstep(0.42, 0.68, seaNoise(q * 0.45 + 12.0));               // they stand in groves
        light += vTint.rgb * (points(q * 1.55, t, px * 1.55, 0.55) * grove + points(q * 0.8 + 20.0, t, px * 0.8, 0.35) * 0.8) * 0.95 * (1.0 - moss);
    }
    fxOut(light * inside * dark, vec3(0.0), 0.0);
}
