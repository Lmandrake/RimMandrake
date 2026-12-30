// Shared by the shaders of the chosen look of the world map (design/specs/2026-12-29-world-map-look/boundary.md).
#include "RM_WorldSeaNoise.glsl"

// Whole-number arithmetic, as in RM_WorldSeaNoise: the same place gives the same number from every triangle.
float lookHash3(ivec3 p)
{
    uvec3 v = uvec3(p) * 1664525u + 1013904223u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    return float(v.x >> 8u) / 16777216.0;
}

// Smooth noise of a place on the planet, -1 to 1.
float lookNoise(vec3 p)
{
    ivec3 i = ivec3(floor(p));
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = mix(mix(lookHash3(i), lookHash3(i + ivec3(1, 0, 0)), f.x), mix(lookHash3(i + ivec3(0, 1, 0)), lookHash3(i + ivec3(1, 1, 0)), f.x), f.y);
    float b = mix(mix(lookHash3(i + ivec3(0, 0, 1)), lookHash3(i + ivec3(1, 0, 1)), f.x), mix(lookHash3(i + ivec3(0, 1, 1)), lookHash3(i + ivec3(1, 1, 1)), f.x), f.y);
    return mix(a, b, f.z) * 2.0 - 1.0;
}

float lookLum(vec3 c)
{
    return (c.r + c.g + c.b) / 3.0;
}

// grade: x = saturation, y = contrast, z = lift, w = gain. toned: a colour that the lit parts are multiplied by; dark: the same for the shade,
// w = how deep the middle tones sink (1 = not at all).
vec3 lookGrade(vec3 c, vec4 grade, vec3 toned, vec4 dark)
{
    float g = lookLum(c);
    c = max((g + (c - g) * grade.x - 0.5) * grade.y + 0.5, 0.0) * grade.w;
    c = c * pow(max(lookLum(c), 0.004), dark.w - 1.0) + grade.z;
    c *= mix(dark.rgb, toned, smoothstep(0.08, 0.52, lookLum(c)));
    float l = lookLum(c), k = 0.58;                                       // the lit slopes keep their drawing: light above k bends toward 0.92 and never bleaches
    if (l > k) c *= (k + (0.92 - k) * (1.0 - exp((k - l) / (0.92 - k)))) / l;
    return clamp(c, 0.0, 1.0);
}

// The coast lies where the share of land passes this number. It wanders between the centre of a sea tile and the edge of a land tile's
// middle, so no straight side of a hex is left. coast: x = the number, y = how far it wanders. px = tile widths in one pixel.
float lookShore(vec3 p, vec4 coast, float px)
{
    float rough = lookNoise(p * 1.15 + 31.0) * 0.55 + lookNoise(p * 2.9 + 7.0) * 0.30 + lookNoise(p * 7.7 + 3.0) * 0.15 * (1.0 - smoothstep(0.04, 0.14, px))
                + lookNoise(p * 21.0) * 0.07 * (1.0 - smoothstep(0.015, 0.05, px));
    return coast.x + 0.23 * tanh(coast.y * rough / 0.23);                 // a hard limit would draw the straight side of a hex wherever it is reached
}
