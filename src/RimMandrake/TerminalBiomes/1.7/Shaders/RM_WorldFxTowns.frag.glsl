#version 450
#include "RM_WorldFx.glsl"

// The lights of a town on the dark side: a few warm windows beneath and beside the mark of the town, in two or three uneven groups, tinted
// a little by its faction. xy = place on the patch in tile widths from the middle of the town, z = 1 on land and 0 on water, w = a number
// of the town; vWind.xy = the way to its land. The mark and the name are drawn later, over the light.
// The mark of a town keeps its size on the screen, so from far off the lights reach wider over the land and still show beside the mark.
const int Windows = 18;

void main()
{
    float dark = fxNight(), t = uMaterial._RMTime, px = fxPixel(vPlace.xy);
    float size = clamp(112.0 * px, 0.95, 2.5), r = length(vPlace.xy) / size;
    if (dark * step(r, 1.02) <= 0.002) { outColor = vec4(0.0); return; }
    vec2 q = vPlace.xy / size;
    float seed = floor(vPlace.w * 9973.0 + 0.5), land = smoothstep(0.50, 0.62, vPlace.z);              // no house stands in the sea
    vec3 warm = mix(vec3(1.0, 0.56, 0.18), vTint.rgb * 1.2 + 0.12, 0.22);
    float thin = px / size;                                                                         // one pixel
    vec3 sum = vec3(0.0);
    float haze = 0.0, toLand = atan(vWind.y, vWind.x);
    for (int k = 0; k < Windows; k++)
    {
        vec2 a = seaHash2(vec2(seed, float(k) * 3.7 + 1.0)), b = seaHash2(vec2(float(k) * 5.3 + 2.0, seed + 0.5));
        if (b.x > 0.80) continue;                                                                   // towns differ in how many lights they show
        float group = floor(a.x * a.x * 3.0), side = seaHash(vec2(seed, group + 60.0));
        float turn = toLand + (group < 0.5 ? (side - 0.5) * 1.0 : (side < 0.5 ? -1.0 : 1.0) * (1.0 + 0.6 * side));   // beneath the mark or on its land side, then beside it
        vec2 mid = vec2(cos(turn), sin(turn)) * (0.46 + 0.16 * seaHash(vec2(group + 80.0, seed)));
        vec2 off = (seaHash2(vec2(float(k) + 0.5, seed * 1.3)) - 0.5) * vec2(0.44, 0.26);
        vec2 d = q - mid - off * (0.45 + 0.9 * a.y);
        float wide = mix(0.007, 0.017, b.y * b.y) + thin * 0.9;
        float lit = smoothstep(0.02, 0.10, seaNoise(vec2(t * 0.03 + 50.0 * a.y, a.x * 90.0)) - 0.18);     // now and then a window goes out
        float flick = 0.93 + 0.07 * sin(t * (2.0 + 3.0 * a.x) + 60.0 * b.y);
        sum += mix(warm, vec3(1.0, 0.74, 0.40), 0.6 * a.y) * exp(-dot(d, d) / (wide * wide)) * lit * flick * (0.55 + 0.75 * b.y);
        haze += exp(-dot(d, d) / 0.022) * lit;
    }
    vec3 light = sum * 1.0 + warm * haze * 0.070;
    fxOut(light * dark * land * (1.0 - smoothstep(0.85, 1.02, r)), vec3(0.0), 0.0);
}
