#version 450
#include "RM_WorldSettle.glsl"

// The hologram of the settlement under the mouse: a ring round the town, a thin beam, the sign in light with lines that run over it. The name
// is written by the game's own font over it. The user, 2026-12-30: "Make sure the hologram text and symbol have some darkness behind them for
// contrast", so soft dark lies behind the sign and behind the name.
// xy = place in widths of the sign from the middle of the town, y toward the name; vWind.x = how much of the seal shows at its foot, vWind.y = half the width of that seal.
layout(set = 2, binding = 1) uniform sampler2D _Sign;

const float Up = 1.45, NameAt = 2.18;                    // the middle of the sign and of the name; the same numbers as in RM_WorldSettlements.cs
const float Back = 0.38, Edge = 0.78;                    // how dark it is behind them, and close round the lines of the sign; more looks like soot on bright sand

float signAt(vec2 uv, vec2 dx, vec2 dy)
{
    vec4 s = textureGrad(_Sign, uv, dx, dy);
    return s.a * mix(0.35, 1.0, smoothstep(0.10, 0.60, lookLum(s.rgb))) * step(max(abs(uv.x - 0.5), abs(uv.y - 0.5)), 0.5);
}

void main()
{
    vec2 q = vPlace.xy;
    float side = uMaterial._Name.z, t = uMaterial._Show.y, px = max(length(dFdx(q)), length(dFdy(q)));
    vec2 m = q - vec2(0.0, Up);
    vec2 uv = vec2(m.x + 0.5, 0.5 - m.y * side), dx = dFdx(uv), dy = dFdy(uv);

    // the dark: smoked glass, not soot. A soft round one behind the sign, a soft long oval behind the name; where the two meet they hardly
    // add up. The letters and the lines of the sign have a dark edge of their own, so this may stay light on bright sand. A little lies on the ground under the ring.
    float d2 = dot(m, m) / (0.66 * 0.66), back = Back * exp(-d2 * d2 * d2);
    vec2 n = (q - vec2(uMaterial._Name.w, NameAt)) / vec2(uMaterial._Name.x * 1.15 + 0.20, uMaterial._Name.y + 0.24);
    float oval = dot(n, n), behind = Back * exp(-oval * oval);
    float glass = pow(pow(back, 4.0) + pow(behind, 4.0), 0.25);
    float rr = length(vec2(q.x, q.y * 1.9));
    float dark = 1.0 - (1.0 - glass) * (1.0 - 0.30 * (1.0 - vWind.x) * exp(-rr * rr / 0.13));

    // its foot: a ring on the ground round the town, or a rim of light round the seal
    float line = max(0.014, 0.75 * px), sealed = vWind.x, foot = vWind.y * sealed, rim = length(q) - vWind.y * 1.10;
    float ring = exp(-pow((rr - 0.30) / line, 2.0)) + 0.6 * exp(-pow((rr - 0.17 - 0.012 * sin(t * 1.6)) / line, 2.0));
    ring = ring * (1.0 - sealed) + sealed * (exp(-pow(rim / (line * 1.3), 2.0)) + 0.40 * exp(-pow(rim / 0.07, 2.0)));
    float along = clamp(q.y / Up, 0.0, 1.0), beam = smoothstep(foot, foot + 0.02, q.y) * (1.0 - smoothstep(Up - 0.62, Up - 0.50, q.y));
    float shaft = beam * (0.80 * exp(-pow(q.x / max(0.011, 0.7 * px), 2.0)) + 0.17 * clamp(1.0 - abs(q.x) / (0.05 + 0.36 * along), 0.0, 1.0));

    float s = signAt(uv, dx, dy), wide = 0.0;
    for (int k = 0; k < 8; k++)                                                                      // the glow round the sign
    {
        float a = float(k) * 0.7854;
        wide += signAt(uv + vec2(cos(a), sin(a)) * 0.055, dx + vec2(0.05, 0.0), dy + vec2(0.0, 0.05)) * 0.125;
    }
    dark = 1.0 - (1.0 - dark) * (1.0 - Edge * smoothstep(0.02, 0.40, wide));                          // a dark edge close round the lines of the sign
    float fine = 1.0 - smoothstep(0.012, 0.030, px);                                                  // lines finer than two pixels would only flicker
    float scan = 1.0 - 0.24 * fine * (0.5 + 0.5 * cos(m.y * 163.0 + t * 5.0)) - 0.10 * smoothstep(0.90, 1.0, sin(m.y * 5.0 + t * 1.3));
    float flick = 0.96 + 0.04 * seaNoise(vec2(t * 9.0, 3.0));

    vec3 c = uMaterial._Holo.rgb;
    float core = clamp(s * scan * 1.05 + ring * 0.95 + shaft, 0.0, 1.35);
    vec3 light = c * core * 0.98 + vec3(0.30) * clamp(core - 0.70, 0.0, 1.0) + c * (wide * 0.30 * (1.0 - s) + 0.10 * ring + 0.04 * dark);
    float cover = 1.0 - (1.0 - dark) * (1.0 - 0.75 * clamp(core, 0.0, 1.0));
    outColor = vec4(light * flick, cover) * uMaterial._Show.x;
}
