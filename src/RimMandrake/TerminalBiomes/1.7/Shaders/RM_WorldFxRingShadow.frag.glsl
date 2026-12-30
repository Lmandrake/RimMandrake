#version 450
#include "RM_WorldFx.glsl"
#include "RM_WorldFxRings.glsl"

// The thin shadow that the rings throw on the day side. The bands are round, so it stands still. vWind.xyz = the way that stands upright on the plane of the rings.
void main()
{
    vec3 at = normalize(vWorldPos), sun = -normalize(uFragment.SunDir.xyz + vec3(0.0, 0.0, 1e-9));
    float up = dot(vWind.xyz, sun), day = dot(at, sun), way = -dot(vWind.xyz, at) / (abs(up) < 1e-3 ? 1e-3 : up);
    float r = length(at + sun * way), pixel = fwidth(r);
    float near = smoothstep(4.6, 8.6, length(fxCamera()) / length(vWorldPos));
    float dark = way > 0.0 ? ringDust(r, max(pixel, 0.004)) * smoothstep(0.02, 0.25, day) * near : 0.0;
    fxOut(vec3(0.0), vec3(0.045, 0.040, 0.050), dark * 0.50);
}
