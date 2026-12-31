#version 450
#include "RM_WorldSettle.glsl"

// The painted sign of a marked place (design/specs/2026-12-30-marked-places/boundary.md): a small thing that lies in the land, lit as the land is.
// xy = place on the picture, its upper left is 0,0; z = how much of it shows; w = 1 under the mouse.
// vWind.x = 1: a spent place; vWind.y = 1 from afar, 0 close by; vWind.z = how much of its colour it has from its land; vTint = the colour of the land round it. The picture carries its own shadow.
layout(set = 2, binding = 1) uniform sampler2D _MainTex;

void main()
{
    vec2 uv = vPlace.xy, dx = dFdx(uv), dy = dFdy(uv);
    vec4 t = textureGrad(_MainTex, uv, dx * 0.75, dy * 0.75);                                         // a small picture keeps its edges
    float night = settleNight(), spent = vWind.x, afar = vWind.y;
    vec4 land = settleLand();
    vec3 c = t.rgb;
    float own = max(lookLum(land.rgb), 0.02);
    c *= mix(1.0, clamp(own / 0.36, 0.42, 1.0), smoothstep(0.3, 0.6, vWind.z) * land.w);     // a thing of rock is as dark as dark rock round it
    c = mix(c, lookLum(c) / own * land.rgb, max(mix(0.17, 0.62, spent), vWind.z) * land.w);     // dust of its land lies on it
    c = mix(c, land.rgb, 0.20 * spent * land.w);                                            // and a dead one is half filled with it
    c = mix(c, lookLum(c) * vec3(0.93, 0.98, 1.06), 0.12 * spent);                          // a dead one is cold and grey
    c = mix(c, lookLum(c) * vec3(0.76, 0.96, 1.16), 0.42 * night);                          // no sun on it in the dark: the light of the sky
    c = max((c - 0.34) * (1.06 + 0.26 * afar) + 0.35, 0.0) * mix(1.05, 0.94, spent);
    c *= settleSun() * uMaterial._Color.rgb * (1.0 + 0.22 * vPlace.w + night * mix(0.20, 0.95, spent));      // in the dark it keeps a little light of its own, or nobody finds it

    // the air round it: from afar a breath of shade parts it from bright land, and in the dark a breath of light from dark land
    vec2 rim = smoothstep(vec2(0.0), vec2(0.10), uv) * smoothstep(vec2(0.0), vec2(0.10), 1.0 - uv);
    float round_ = textureGrad(_MainTex, uv, vec2(0.11, 0.0), vec2(0.0, 0.11)).a * rim.x * rim.y;
    float shade = (0.56 * afar + 0.16 * spent) * round_ * (1.0 - night);
    float glow = night * round_ * mix(0.30, 0.34, spent) + 0.22 * vPlace.w * round_;

    float a = t.a + (1.0 - t.a) * shade;
    vec3 light = c * t.a + (1.0 - t.a) * glow * mix(vec3(0.62, 0.74, 0.86), vec3(1.0, 0.90, 0.72), 1.0 - night);
    outColor = vec4(light, a) * vPlace.z * uMaterial._Show.x;
}
