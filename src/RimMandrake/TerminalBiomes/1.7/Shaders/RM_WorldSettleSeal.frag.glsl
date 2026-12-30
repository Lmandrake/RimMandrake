#version 450
#include "RM_WorldSettle.glsl"

// A seal of worn metal that faces the camera. xy = place on it, 1 at its rim; z = how much of it shows; w = how dark it is where its town stands.
// vWind: x = 1 the player's own, or a settlement whose map is open; yz = the middle of the planet, w = its radius, both in places of this seal; vTint = the colour of the faction.
// _Show.w = 1: a faction with no picture. The seal is blank then, and _Sign is the icon of the faction.
layout(set = 2, binding = 1) uniform sampler2D _MainTex;
layout(set = 2, binding = 2) uniform sampler2D _Sign;

float iconAt(vec2 uv, vec2 dx, vec2 dy)
{
    vec4 s = textureGrad(_Sign, uv, dx, dy);
    return s.a * mix(0.30, 1.0, smoothstep(0.10, 0.55, lookLum(s.rgb))) * step(max(abs(uv.x - 0.5), abs(uv.y - 0.5)), 0.5);
}

void main()
{
    vec2 q = vPlace.xy;
    float r = length(q), show = vPlace.z * uMaterial._Show.x, night = vPlace.w, px = max(length(dFdx(q)), length(dFdy(q)));
    vec2 uv = vec2(0.5 + 0.5 * q.x, 0.5 - 0.5 * q.y), dx = dFdx(uv), dy = dFdy(uv);
    vec4 t = textureGrad(_MainTex, uv, dx * 0.8, dy * 0.8);
    t.a *= step(max(abs(q.x), abs(q.y)), 1.0);
    vec3 c = t.rgb;
    if (uMaterial._Show.w > 0.5)
    {
        float field = 1.0 - smoothstep(0.80, 0.86, r);
        vec3 dye = vTint.rgb / max(max(vTint.r, max(vTint.g, vTint.b)), 0.05);
        dye = mix(dye, vec3(lookLum(dye)), 0.25);
        c = mix(c, c * dye * 1.05, field);
        vec2 iv = (uv - 0.5) / 0.60 + 0.5, ix = dx / 0.60, iy = dy / 0.60;                            // the icon fills most of the field
        float m = iconAt(iv, ix, iy), up = iconAt(iv + vec2(0.025, 0.025), ix, iy), down = iconAt(iv - vec2(0.030, 0.030), ix, iy);
        c *= 1.0 - 0.55 * down * (1.0 - m) * field;                                                   // the raised sign throws a shadow
        vec3 metal = mix(vec3(0.70, 0.67, 0.61), dye, 0.22) * (0.80 + 0.9 * (t.r - 0.30));
        metal *= 1.0 + 0.45 * (m - down) - 0.35 * (m - up);                                           // its upper left edge is lit
        c = mix(c, metal, m * field);
    }
    c = (c - 0.36) * 1.08 + 0.38;
    float edge = exp(-pow((r - 0.945) / max(0.028, 0.6 * px), 2.0));                                 // light on the worn rim, most at the upper left: it parts the seal from dark land
    c += edge * vec3(0.34, 0.31, 0.26) * (0.62 + 0.38 * dot(normalize(q + vec2(1e-4)), vec2(-0.71, 0.71)));
    c = max(c, 0.0) * mix(vec3(1.0), vec3(0.80, 0.86, 0.95), night) * uMaterial._Color.rgb;           // it stays readable in the dark

    float drop = (1.0 - smoothstep(0.80, 1.28, length(q - vec2(0.07, -0.09)))) * 0.72;                // its shadow, a little to the lower right
    float a = t.a + (1.0 - t.a) * drop;
    vec3 light = c * t.a;

    float out_ = max(r - 1.0, 0.0), on = 1.0 - smoothstep(vWind.w - 0.20, vWind.w + 0.05, length(q - vWind.yz));       // the glow ends with the planet
    light += on * (1.0 - t.a) * uMaterial._Light.rgb * night * uMaterial._Show.z * 0.44 * exp(-out_ * out_ / 0.10) * (1.0 - smoothstep(1.35, 1.75, r));
    if (vWind.x > 0.5)                                                                                // the ring of the player's own
    {
        float w = max(0.055, 1.2 * px), pulse = 0.88 + 0.12 * sin(uMaterial._Show.y * 2.0);
        float d = (r - 1.17) / w, line = exp(-d * d), halo = exp(-(r - 1.17) * (r - 1.17) / 0.030) * 0.45;
        float back = (1.0 - smoothstep(1.24, 1.62, r)) * 0.55;                                        // dark behind it, so it shows on bright sand too
        vec3 green = vec3(0.42, 1.0, 0.50) * pulse;
        light *= 1.0 - back * (1.0 - t.a);
        a = a + (1.0 - a) * back;
        light = light * (1.0 - line * 0.8) + green * (line + halo) ;
        a = max(a, line * 0.8);
    }
    outColor = vec4(light, a) * show;
}
