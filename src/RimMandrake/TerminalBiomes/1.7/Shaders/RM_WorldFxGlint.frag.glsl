#version 450
#include "RM_WorldFx.glsl"

// Glints on the Rust Cathedral: bare edges of old metal catch the sun. A spark swells and fades within about a second, somewhere, and no
// place keeps a beat. It needs no turning of the globe; a slope that agrees with the sun and the eye only makes its spark brighter.
float sparks(vec2 q, vec3 n, vec3 look, float scale, float often, float px, float t, float seed)
{
    vec2 p = q * scale + seed, i = floor(p), f = fract(p);
    vec3 e = normalize(cross(vec3(0.0, 1.0, 0.0), n) + vec3(1e-5, 0.0, 0.0)), o = cross(n, e);
    float sum = 0.0, wide = 0.036 + px * scale * 1.35;
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y);
            float h = seaHash(i + g + 7.0), round_ = 5.0 + 6.0 * h, clock = t / round_ + h * 53.0, turn = floor(clock);
            vec2 k = seaHash2(i + g + turn * 3.7);                                                   // what this round brings: another place, another moment
            if (k.x > often) continue;
            float last = 0.8 + 0.7 * k.y, age = fract(clock) * round_ - seaHash(i + g + turn * 1.9 + 11.0) * (round_ - last);
            if (age < 0.0 || age > last) continue;
            float swell = sin(3.14159 * age / last);
            vec2 d = g + 0.15 + 0.7 * seaHash2(i + g + turn * 2.3 + 37.0) - f, slope = (seaHash2(i + g + 91.0) - 0.5) * 0.62;
            float agree = pow(max(dot(normalize(n + e * slope.x + o * slope.y), look), 0.0), 300.0);
            float r = length(d), cross_ = exp(-abs(d.x + d.y * 0.4) / wide * 2.2) * exp(-abs(d.y - d.x * 0.4) / wide * 0.42);
            sum += swell * swell * (exp(-r * r / (wide * wide)) + 0.40 * cross_) * (0.55 + 0.65 * k.y + 0.6 * agree);
        }
    return sum;
}

void main()
{
    vec3 n = normalize(vWorldPos), toSun = -normalize(uFragment.SunDir.xyz + vec3(0.0, 0.0, 1e-9)), toEye = normalize(fxCamera() - vWorldPos);
    vec2 q = vPlace.xy;
    float inside = smoothstep(0.5, 0.8, vPlace.z) * smoothstep(0.02, 0.25, dot(n, toSun)), px = fxPixel(q), t = uMaterial._RMTime;
    if (inside <= 0.002) { outColor = vec4(0.0); return; }
    vec3 look = normalize(toSun + toEye);
    float s = sparks(q, n, look, 0.85, 0.30, px, t, 0.0) + sparks(q, n, look, 2.3, 0.12, px, t, 40.0) * 0.6 * (1.0 - smoothstep(0.06, 0.16, px));
    fxOut(vec3(1.0, 0.86, 0.62) * s * inside * 1.5, vec3(0.0), 0.0);
}
