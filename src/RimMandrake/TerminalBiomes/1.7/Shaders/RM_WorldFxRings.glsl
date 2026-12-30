// The rings of war debris round the planet, for RM_WorldFxRings and the shadow that they throw (RM_WorldFxRingShadow).
const float RingInner = 1.46, RingOuter = 2.36;   // in radii of the planet; RM_WorldEffects.cs draws the disc between them

float ringNoise(float x, float seed)
{
    float i = floor(x), f = fract(x);
    return mix(seaHash(vec2(i, seed)), seaHash(vec2(i + 1.0, seed)), f * f * (3.0 - 2.0 * f));
}

// How much dust lies at r radii, 0 to 1: three broad rings, sharp gaps, and fine bands that leave before they flicker. pixel = radii in one pixel.
float ringDust(float r, float pixel)
{
    float w = max(pixel, 0.002);
    float inner = smoothstep(1.47, 1.52, r) * (1.0 - smoothstep(1.700 - w, 1.700 + w, r)) * mix(0.25, 0.62, smoothstep(1.50, 1.69, r));
    float middle = smoothstep(1.735 - w, 1.735 + w, r) * (1.0 - smoothstep(2.020 - w, 2.020 + w, r));
    float outer = smoothstep(2.085 - w, 2.085 + w, r) * (1.0 - smoothstep(2.20, 2.34, r)) * 0.52;
    float gap = 1.0 - 0.92 * (1.0 - smoothstep(0.006, 0.006 + w, abs(r - 1.905))) - 0.80 * (1.0 - smoothstep(0.004, 0.004 + w, abs(r - 1.600)));
    float coarse = ringNoise(r * 34.0, 3.0), fine = ringNoise(r * 120.0, 9.0), finest = ringNoise(r * 310.0, 21.0);
    float bands = 0.30 + 0.75 * coarse + 0.70 * (fine - 0.5) * (1.0 - smoothstep(0.003, 0.008, pixel)) + 0.45 * (finest - 0.5) * (1.0 - smoothstep(0.0012, 0.0032, pixel));
    return clamp((inner + middle + outer) * max(gap, 0.0) * bands, 0.0, 1.0);
}
