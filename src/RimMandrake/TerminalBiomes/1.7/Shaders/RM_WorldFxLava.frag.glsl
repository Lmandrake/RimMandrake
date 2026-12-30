#version 450
#include "RM_WorldFx.glsl"

// The Forge: a dark crust over lava. Bright veins crawl under it, dim, and break open again. Now and then a burst of burning gas
// flares. The light of the veins lies on the ground beside them.
const vec3 Crust = vec3(0.070, 0.048, 0.044);

vec3 heatColour(float h)
{
    return mix(mix(vec3(0.42, 0.030, 0.010), vec3(0.98, 0.26, 0.030), smoothstep(0.10, 0.55, h)), vec3(1.0, 0.80, 0.36), smoothstep(0.55, 1.0, h));
}

// The seams between the plates of the crust. x = distance to the nearest seam, y = a number of the plate
vec2 plates(vec2 p, float t)
{
    vec2 i = floor(p), f = fract(p);
    float a = 9.0, b = 9.0, id = 0.0;
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y), h = seaHash2(i + g);
            vec2 d = g + 0.5 + 0.40 * sin(t * (0.03 + 0.05 * h.yx) + 6.283 * h) - f;
            float r = dot(d, d);
            if (r < a) { b = a; a = r; id = h.x; } else if (r < b) b = r;
        }
    return vec2(sqrt(b) - sqrt(a), id);
}

// A burst of burning gas: x = the fire itself, y = its light on the ground, z = its age
vec3 burst(vec2 q, float t)
{
    vec2 p = q / 2.6, i = floor(p), f = fract(p);
    vec3 o = vec3(0.0);
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y);
            float h = seaHash(i + g + 11.3), clock = t / (15.0 + 12.0 * h) + h * 31.0, turn = floor(clock);
            float age = fract(clock) * (15.0 + 12.0 * h) / 2.6;                      // one burst lasts 2.6 seconds
            if (age > 1.0 || seaHash(i + g + turn * 3.7) > 0.62) continue;
            vec2 d = (f - g - 0.25 - 0.5 * seaHash2(i + g + turn)) * 2.6;
            float r = length(d), up = 1.0 - exp(-age * 9.0), out_ = pow(1.0 - age, 1.6);
            float tongue = seaNoise(d * 5.0 / (0.35 + up) + vec2(turn, -t * 1.6)) * 0.7 + 0.45;
            float ball = 1.0 - smoothstep(0.25, 1.0, r / (0.50 * up * tongue + 0.02));
            o.x = max(o.x, ball * out_);
            o.y += exp(-r * r * 1.1) * out_ * smoothstep(0.0, 0.04, age);
            o.z = max(o.z, step(0.01, ball) * age);
        }
    return o;
}

void main()
{
    float t = uMaterial._RMTime, px = fxPixel(vPlace.xy), share = vPlace.z, far = smoothstep(0.012, 0.045, px);
    vec2 q = vPlace.xy;
    float rough = seaFbm(q * 1.7 + 4.0) - 0.5;
    float body = smoothstep(0.42, 0.62, share + 0.75 * rough);                       // the crust ends as raggedly as the ground does

    vec2 bend = vec2(seaRough(q * 1.2 + 9.0), seaRough(q * 1.2 + 51.0)) - 0.5;
    float broad = seaNoise(q * 0.42 + vec2(t * 0.011, -t * 0.008));                  // where the fire below is strong now
    float wake = seaNoise(q * 0.95 + vec2(-t * 0.020, t * 0.026) + 30.0);
    float hot = smoothstep(0.30, 0.72, broad * 0.62 + wake * 0.50);                  // a vein dims and breaks open again
    vec2 big = plates(q * 1.15 + bend * 0.9, t);
    float crawl = 0.62 + 0.38 * sin(6.283 * (seaNoise(q * 2.3 + bend) * 1.6 - t * 0.10));   // brighter lava runs along the seam

    float wide = mix(0.020, 0.150, hot * hot) + far * 0.05;
    float vein = 1.0 - smoothstep(wide * 0.25, wide, big.x + 0.05 * (seaNoise(q * 9.0) - 0.5) * (1.0 - far));
    float fine = 0.0;
    if (px < 0.03)                                                                   // hair cracks in the plates, close by only
    {
        vec2 small = plates(q * 3.7 + bend * 1.8 + 7.0, t);
        fine = (1.0 - smoothstep(0.015, 0.07, small.x)) * smoothstep(0.42, 0.85, hot * 0.6 + 0.55 * seaNoise(q * 3.1 + 60.0)) * (1.0 - smoothstep(0.012, 0.03, px));
    }
    float near = exp(-big.x * 7.5) * (0.25 + 0.75 * hot);                            // the rock beside a seam glows
    float heat = max(vein * (0.30 + 0.70 * hot) * crawl, fine * 0.50 * crawl);

    vec3 light = heatColour(heat) * smoothstep(0.03, 0.30, heat) * 1.05 + vec3(0.75, 0.13, 0.015) * near * 0.42;
    float cover = body * mix(0.86, 0.60, smoothstep(0.55, 0.95, big.y));
    vec3 crust = Crust * (0.75 + 0.7 * seaNoise(q * 6.0)) + vec3(0.035, 0.020, 0.016) * (big.y - 0.5);

    // the light on the land beside the works, and over them
    float reach = exp(-max(0.0, -vPlace.w) * 1.15) * smoothstep(-3.4, -2.0, vPlace.w);
    float glow = reach * (0.30 + 0.70 * smoothstep(0.30, 0.70, broad)) * (0.92 + 0.08 * sin(t * 1.7 + broad * 20.0));
    vec3 b = burst(q, t) * smoothstep(0.35, 0.65, share);
    vec3 fire = mix(vec3(0.72, 0.86, 1.0), vec3(1.0, 0.55, 0.16), smoothstep(0.02, 0.32, b.z)) * b.x * 1.25 + vec3(1.0, 0.46, 0.14) * b.y * 0.34;

    fxOut(light * body + vec3(1.0, 0.30, 0.06) * glow * mix(0.30, 0.12, body) + fire, crust, cover);
}
