#version 450
#include "RM_WorldFx.glsl"

// Ash of the aurora: faint dark streams that drift from the Auroral Umbra to the Abyss, where they become the Dark.
void main()
{
    float t = uMaterial._RMTime;
    vec3 w = fxWind();
    vec2 q = vPlace.xy;
    float run = -t * 0.75;                                                        // toward the sun side, as the ground wind of the night blows
    float bend = (fxBelt(vec2(w.x * 0.10, (w.y / 6.2832 + 0.5) * 24.0), 24.0) - 0.5) * 4.4;
    float px = fxPixel(q);
    w.x += (seaRough(q * 0.40 + 90.0) - 0.5) * 6.0;
    float broad = fxThreads(w, 4.2, 9.0, run * 0.8, bend * 1.3);
    float thread = fxThreads(w, 1.15, 9.0, run, bend);
    float hair = mix(fxThreads(w, 0.36, 16.0, run * 1.3, bend), 0.5, smoothstep(0.10, 0.25, px));
    float body = smoothstep(0.24, 0.62, broad) * (0.35 + 0.65 * smoothstep(0.35, 0.75, thread * 0.72 + hair * 0.28));
    float along = smoothstep(-7.0, 6.0, vPlace.w) * (0.75 + 0.25 * vWind.z);        // it gathers on its way
    along *= 1.0 - 0.55 * smoothstep(0.70, 1.0, vWind.z);
    float a = body * along * smoothstep(0.05, 0.8, vPlace.z) * 0.95;
    fxOut(vec3(0.0), vec3(0.010, 0.012, 0.020), a);
}
