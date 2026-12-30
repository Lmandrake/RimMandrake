#version 450
#include "RM_WorldFx.glsl"

// The steam of the Scald: a plume drifts over the crater rim on the wet high wind, from the sea to the red mountains that it feeds.
void main()
{
    float t = uMaterial._RMTime, way = vWind.z;
    vec2 q = vPlace.xy, wind = normalize(vWind.xy + vec2(1e-6, 0.0));
    vec2 across = vec2(-wind.y, wind.x);
    vec2 long_ = q + across * dot(q, across) * 0.45;                                   // the wind draws the banks out along its way
    float along = smoothstep(-5.5, -0.5, vPlace.w) * (1.0 - smoothstep(0.30, 1.0, way));      // it rises from the sea before the rim
    float here = fxDrift(long_, wind, t, 0.16, 46.0, 0.50);
    float ahead = fxDrift(long_ + vec2(-0.16, 0.20), wind, t, 0.16, 46.0, 0.50);
    float thick = smoothstep(0.50 - 0.20 * along, 0.92 - 0.12 * along, here + 0.10 * along);
    float lit = clamp(0.62 + (here - ahead) * 4.0, 0.0, 1.0);
    float a = thick * along * smoothstep(0.05, 0.70, vPlace.z) * 0.78;
    vec3 day = mix(vec3(1.0), vec3(0.45, 0.55, 0.66), fxNight());
    fxOut(vec3(0.0), mix(vec3(0.62, 0.65, 0.67), vec3(0.97, 0.96, 0.94), lit) * day, a);
}
