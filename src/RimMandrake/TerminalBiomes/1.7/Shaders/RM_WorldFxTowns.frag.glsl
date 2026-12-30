#version 450
#include "RM_WorldFx.glsl"

// The lights of a town on the dark side: small warm windows round the mark of the town, tinted by its faction. xy = place on the patch in
// tile widths from the middle of the town, z = 1 on land and 0 on water, w = a number of the town. The mark and the name are drawn later, over the light.
// The mark of a town keeps its size on the screen, so from far off the lights reach wider over the land and still show round the mark.
void main()
{
    float dark = fxNight(), t = uMaterial._RMTime, px = fxPixel(vPlace.xy);
    float size = clamp(112.0 * px, 0.95, 2.5), r = length(vPlace.xy) / size;
    if (dark * step(r, 1.02) <= 0.002) { outColor = vec4(0.0); return; }
    vec2 q = vPlace.xy / size;                                                                      // 1 = the last houses
    float seed = vPlace.w * 911.0;
    float town = 1.0 - smoothstep(0.50, 1.0, r + 0.60 * (seaNoise(q * 2.2 + seed) - 0.5));
    float land = smoothstep(0.50, 0.62, vPlace.z);                                                  // no house stands in the sea
    town *= land;
    vec3 warm = mix(vec3(1.0, 0.58, 0.20), vTint.rgb * 1.3 + 0.12, 0.42);
    vec2 p = q * 9.0 + seed, i = floor(p), f = fract(p);
    vec3 sum = vec3(0.0);
    float wide = 0.17 + max(px / size * 9.0 - 0.10, 0.0) * 0.6, faint = 0.17 * 0.17 / (wide * wide);
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y), h = seaHash2(i + g);
            float k = seaHash(i + g + 5.5);
            vec2 at = (i + g + 0.25 + 0.5 * h - seed) / 9.0;                                       // streets: the windows stand in bent rows
            float street = smoothstep(0.20, 0.60, abs(sin(dot(at, vec2(cos(seed), sin(seed))) * 9.0 + 3.0 * seaNoise(at * 2.0 + seed))));
            if (k > 0.78 * street + 0.10) continue;
            float d = length(g + 0.25 + 0.5 * h - f);
            float lit = smoothstep(0.02, 0.10, seaNoise(vec2(t * 0.03 + 50.0 * k, k * 90.0)) - 0.18);     // now and then a window goes out
            float flick = 0.92 + 0.08 * sin(t * (2.0 + 3.0 * h.x) + 60.0 * k);
            sum += mix(warm, vec3(1.0, 0.76, 0.44), 0.4 * h.y) * exp(-d * d / (wide * wide)) * lit * flick * (0.30 + 1.0 * h.x * h.x);
        }
    vec3 light = sum * faint * town * 2.1 + warm * exp(-r * r * 3.0) * (1.0 - smoothstep(0.8, 1.02, r)) * mix(0.05, 0.30, land);
    fxOut(light * dark, vec3(0.0), 0.0);
}
