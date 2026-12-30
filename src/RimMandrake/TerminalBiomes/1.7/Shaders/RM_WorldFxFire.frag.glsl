#version 450
#include "RM_WorldFx.glsl"

// The Pyrelands burn: thin lines of grass fire walk the land with the wind. Behind each lies black ground that heals; before it goes smoke.
// One slow sheet of noise says when the fire comes to a place, so a line is where that hour is now, and the scar is where it was lately.
const float Turn = 260.0;                 // seconds until the fire comes back to a place
const float Gap = 5.0;                    // tile widths between two fires on the wind

float hour(vec2 q, vec2 wind)             // how late the fire comes to this place, in turns
{
    float bend = (seaNoise(q * 0.32 + 7.0) - 0.5) * 0.55 + (seaNoise(q * 1.1) - 0.5) * 0.14 + (seaNoise(q * 3.6 + 2.0) - 0.5) * 0.030;
    return dot(q, wind) / Gap + bend;
}

void main()
{
    vec2 q = vPlace.xy, wind = normalize(vWind.xy);
    float t = uMaterial._RMTime, px = fxPixel(q);
    float land = smoothstep(0.62, 0.82, vPlace.z + 0.35 * (seaRough(q * 1.7) - 0.5));
    float s = t / Turn - hour(q, wind), one = floor(s), age = fract(s);              // age 0 = the fire is here now; it grows behind the line
    vec2 side = vec2(-wind.y, wind.x);
    float ragged = (seaRough(q * 1.3 + 71.0) - 0.5) * 2.2;                                                                       // no line ends on a straight side
    float runs = smoothstep(0.40, 0.58, seaNoise(vec2((dot(q, side) + ragged) * 0.42 + one * 13.0, one * 5.0 + dot(q, wind) * 0.07)));   // a line has ends
    float wide = (0.040 + px * 1.0) / Gap;
    float flick = 0.55 + 0.45 * seaNoise(q * 7.0 + vec2(t * 1.9, -t * 1.3));
    float fire = (1.0 - smoothstep(wide * 0.4, wide, age)) * flick;
    fire += (1.0 - smoothstep(wide * 0.3, wide * 1.2, 1.0 - age)) * 0.6;              // the front of the line, soft
    float embers = exp(-age * 34.0) * smoothstep(0.62, 0.85, seaNoise(q * 9.0 + 4.0)) * (0.6 + 0.4 * sin(t * 2.0 + q.x * 9.0)) * (1.0 - smoothstep(0.02, 0.07, px));
    float burnt = smoothstep(0.0, 0.004, age) * (1.0 - smoothstep(0.05, 0.42, age + 0.10 * (seaNoise(q * 1.9 + 20.0) - 0.5)));

    // the smoke goes before the line, on the wind
    vec2 p = q - wind * t * 0.10;
    float ahead = 1.0 - age;                                                         // in turns; one turn is Gap tiles
    float puff = seaFbm(p * 1.25 + (vec2(seaNoise(p * 0.9), seaNoise(p * 0.9 + 9.0)) - 0.5) * 1.3);
    float smoke = smoothstep(0.40, 0.75, puff) * smoothstep(0.0, 0.015, ahead) * exp(-ahead * Gap * 0.60);
    float runsNext = smoothstep(0.40, 0.58, seaNoise(vec2((dot(q, side) + ragged) * 0.42 + (one + 1.0) * 13.0, (one + 1.0) * 5.0 + dot(q, wind) * 0.07)));

    float line = clamp(fire * runs, 0.0, 1.0);
    float black = burnt * runs * land * 0.66;
    float grey = smoke * runsNext * smoothstep(0.2, 0.8, vPlace.z) * 0.85;
    vec3 day = mix(vec3(0.45, 0.50, 0.58), vec3(1.0), 1.0 - fxNight());
    vec3 cover = mix(vec3(0.055, 0.048, 0.044), vec3(0.60, 0.555, 0.50), grey / max(black + grey, 1e-3)) * day;
    vec3 light = (mix(vec3(1.0, 0.22, 0.02), vec3(1.0, 0.58, 0.14), flick) * line * 0.95 + vec3(1.0, 0.30, 0.05) * embers * runs * 0.8) * land;
    light += vec3(1.0, 0.38, 0.08) * exp(-min(age, 1.0 - age) * Gap * 3.0) * max(runs * step(age, 0.5), runsNext * step(0.5, age)) * land * 0.20;
    fxOut(light, cover, 1.0 - (1.0 - black) * (1.0 - grey));
}
