#version 450
#include "RM_WorldFx.glsl"

// Glints on the Rust Cathedral: bare edges of old metal that flash for a moment as the globe turns. Each place has its own slope, and it
// flashes when the sun, that slope and the eye agree. A globe that stands still gives a few steady sparks.
float glints(vec2 q, vec3 n, vec3 toSun, vec3 toEye, float scale, float often, float px, float seed)
{
    vec2 p = q * scale + seed, i = floor(p), f = fract(p);
    vec3 e = normalize(cross(vec3(0.0, 1.0, 0.0), n) + vec3(1e-5, 0.0, 0.0)), o = cross(n, e);
    float sum = 0.0;
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y), h = seaHash2(i + g), k = seaHash2(i + g + 37.0);
            if (k.x > often) continue;
            vec2 d = g + 0.2 + 0.6 * h - f;
            vec2 slope = (seaHash2(i + g + 91.0) - 0.5) * 0.62;
            vec3 m = normalize(n + e * slope.x + o * slope.y);
            float shine = pow(max(dot(m, normalize(toSun + toEye)), 0.0), 900.0);
            float r = length(d), wide = 0.085 + px * scale * 1.3;
            float star = exp(-r * r / (wide * wide)) + 0.30 * exp(-abs(d.x + d.y * 0.4) / wide * 2.4) * exp(-abs(d.y - d.x * 0.4) / wide * 0.45);
            sum += shine * star * (0.5 + 0.8 * k.y);
        }
    return sum;
}

void main()
{
    vec3 n = normalize(vWorldPos), toSun = -normalize(uFragment.SunDir.xyz + vec3(0.0, 0.0, 1e-9)), toEye = normalize(fxCamera() - vWorldPos);
    vec2 q = vPlace.xy;
    float inside = smoothstep(0.5, 0.8, vPlace.z) * smoothstep(0.02, 0.25, dot(n, toSun)), px = fxPixel(q);
    float s = glints(q, n, toSun, toEye, 1.3, 0.75, px, 0.0) + glints(q, n, toSun, toEye, 3.1, 0.7, px, 40.0) * 0.6 * (1.0 - smoothstep(0.06, 0.16, px));
    fxOut(vec3(1.0, 0.86, 0.62) * s * inside * 1.7, vec3(0.0), 0.0);
}
