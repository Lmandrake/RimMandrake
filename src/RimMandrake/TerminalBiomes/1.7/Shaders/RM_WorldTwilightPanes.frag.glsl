#version 450
#include "RM_WorldSeaNoise.glsl"

layout(location = 0) in vec4 vColor;     // r = distance to the coast (0 = coast, 1 = 4 tile widths or more), a = share of this sea
layout(location = 1) in vec2 vUv;        // place on the sea, in tile widths
layout(location = 2) in vec3 vWorldPos;

layout(location = 0) out vec4 outColor;

layout(set = 0, binding = 1) uniform FragmentUniforms
{
    vec4 SunDir;
    mat4 WorldToCamera;
    mat4 ViewProj;
} uFragment;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;      // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Panes;      // @default = vec4(7.5, 0.042, 0.52, 1.8)    width of a pane in tiles; half the width of its lead; share of places that hold a pane; width of one piece of glass, 0 = a pane is one sheet
    vec4 _Glass;      // @default = vec4(3.0, 0.55, 1.0, 0.0)      how many sheets of panes float over each other; share of the panes that are lit; strength of the colours
    float _RMTime;    // @default = 0.0
} uMaterial;

// The Twilight Sea: the living glass that floats on it, as huge panes of stained glass. Each pane is a sheet of its own with a dark leaded
// rim; it drifts and turns, so slowly that only minutes show it. Light comes up through the glass. Where two panes lie over each other the
// light passes through both. Between the panes the sea is dark.
const vec3 Sea = vec3(0.022, 0.050, 0.095);
const float Turn = 6.2831853 / 7200.0;      // every motion ends where it began when the clock of the C# starts again (7200 s)

vec3 glassColour(float h)       // what the glass lets through
{
    h = fract(h) * 6.0;
    if (h < 1.0) return vec3(0.90, 0.040, 0.055);      // ruby
    if (h < 2.0) return vec3(0.98, 0.40, 0.025);       // amber
    if (h < 3.0) return vec3(1.00, 0.72, 0.05);        // gold
    if (h < 4.0) return vec3(0.03, 0.62, 0.24);        // emerald
    if (h < 5.0) return vec3(0.03, 0.40, 0.88);        // azure
    return vec3(0.09, 0.12, 0.92);                     // cobalt; its neighbour in the ring is ruby, and between them lies violet
}

// How far a place lies inside the rim of a pane, in tile widths; below 0 = outside. p from the middle of the pane, turned with it.
float inside(vec2 p, float size, vec2 h)
{
    p.x *= 0.80 + 0.45 * h.x;
    float a = atan(p.y, p.x + 1e-5);
    float side = 6.2831853 / floor(5.0 + 2.99 * h.y);                       // five to seven long sides, bowed and drawn out of true: a cut sheet that grew
    float bow = mod(a + h.x * 17.0 + 0.22 * sin(2.0 * a + h.y * 31.0), side) - side * 0.5;
    float r = 0.89 * mix(1.0, cos(side * 0.5) / cos(bow), 0.30) + 0.15 * sin(2.0 * a + h.x * 40.0) + 0.105 * sin(3.0 * a + h.y * 40.0) + 0.006 * sin(9.0 * a + h.y * 90.0);
    return (size * r - length(p)) * 0.92;
}

void main()
{
    float t = uMaterial._RMTime;
    float wide = uMaterial._Panes.x, lead = uMaterial._Panes.y, piece = uMaterial._Panes.w;
    vec2 q = vUv;
    float px = max(length(dFdx(q)), length(dFdy(q)));
    float thin = min(1.0, 1.6 * lead / max(px, 1e-4));                       // from far away a lead is thinner than a pixel: it is drawn fainter, not wider
    float line = max(lead, px * 0.6);

    vec3 light = vec3(0.0), halo = vec3(0.0);
    float cover = 0.0, dark = 0.0, shine = 0.0, ink = 0.0;
    int sheets = clamp(int(uMaterial._Glass.x + 0.5), 1, 4);               // a wrong number must never keep the graphics card busy
    for (int s = 0; s < sheets; s++)
    {
        float fs = float(s), an = 0.6 + fs * 1.9;
        mat2 m = mat2(cos(an), sin(an), -sin(an), cos(an));
        vec2 off = vec2(fs * 7.31, fs * 3.77), g = m * q / wide + off + 0.35 * vec2(sin(t * Turn * (3.0 + fs)), cos(t * Turn * (4.0 - fs)));
        vec2 cell = floor(g);
        for (int y = -1; y <= 1; y++)
            for (int x = -1; x <= 1; x++)
            {
                vec2 id = cell + vec2(x, y);
                vec2 h = seaHash2(id + fs * 57.0 + 0.5), k = seaHash2(id + fs * 57.0 + 171.0);
                vec2 home = (id + 0.5 - off) * m;                                 // the same place for every sheet: panes float in groups, over each other
                if (h.x > uMaterial._Panes.z * smoothstep(0.42, 0.50, seaNoise(home * 0.62 + 3.0))) continue;
                vec2 at = id + 0.5 + (k - 0.5) * 0.40 + 0.16 * vec2(sin(t * Turn * floor(7.0 + 8.0 * h.y) + k.x * 6.28), cos(t * Turn * floor(6.0 + 8.0 * k.y) + h.y * 6.28));
                vec2 o = (g - at) * wide;
                float size = wide * (0.44 + 0.22 * k.x);
                if (dot(o, o) > size * size * 2.2) continue;
                float ta = h.y * 6.28 + t * Turn * (k.y < 0.5 ? -1.0 : 1.0) * floor(1.0 + 2.99 * k.x);
                mat2 turn = mat2(cos(ta), sin(ta), -sin(ta), cos(ta));
                vec2 p = turn * o;
                float d = inside(p, size, h);

                // the pane shades what floats under it, a little to the lower right
                float shade = smoothstep(-0.20, 0.16, inside(turn * (o + m * vec2(-0.38, 0.35)), size, h));
                light *= 1.0 - 0.50 * shade;
                dark = max(dark, shade);

                float lit = k.y < uMaterial._Glass.y ? 0.85 + 0.35 * fract(k.y * 37.0) : 0.40 + 0.14 * fract(k.y * 37.0);
                float hue = seaHash(id + fs * 57.0 + 856.0);                      // mostly red, gold and blue; the colours between them come where panes lie over each other
                hue = (hue < 0.28 ? 0.5 : hue < 0.36 ? 1.5 : hue < 0.58 ? 2.5 : hue < 0.66 ? 3.5 : hue < 0.80 ? 4.5 : 5.5) / 6.0;
                if (k.y >= uMaterial._Glass.y && hue > 0.13 && hue < 0.50) hue = fract(hue + 0.5);       // a dark yellow pane would be a brown one
                if (d < -0.02 - px)
                {
                    halo += glassColour(hue) * lit * (0.15 * exp(d * 1.9) + 0.22 * shade) * (0.45 + 1.1 * seaNoise(q * vec2(1.6, 5.0) + 0.5 * seaNoise(q * 3.0)));     // its colour falls on the water round it and in its shade
                    continue;
                }

                // the pieces of the pane, each in lead
                vec3 tint = glassColour(hue);
                float edge = d;
                if (piece > 0.0)
                {
                    vec2 w = p / piece + (vec2(seaNoise(p * 0.55 / piece + h * 9.0), seaNoise(p * 0.55 / piece + h * 9.0 + 23.0)) - 0.5) * 0.9;
                    vec2 wi = floor(w), wf = fract(w), who = wi;
                    float f1 = 9.0, f2 = 9.0;
                    for (int v = -1; v <= 1; v++)
                        for (int u = -1; u <= 1; u++)
                        {
                            vec2 c = vec2(u, v);
                            float e = length(c + 0.18 + 0.64 * seaHash2(wi + c + h * 64.0) - wf);
                            if (e < f1) { f2 = f1; f1 = e; who = wi + c; } else if (e < f2) f2 = e;
                        }
                    edge = min(d, (f2 - f1) * 0.62 * piece);
                    vec2 pick = seaHash2(who + h * 64.0 + 5.0);
                    float to = pick.x < 0.5 ? 1.0 : -1.0, far = abs(pick.x * 2.0 - 1.0);       // a pane has one colour; its pieces lean a little to a colour beside it, and a few take it whole
                    tint = mix(glassColour(hue), glassColour(hue + to / 6.0), far > 0.90 ? 1.0 : 0.38 * far) * (0.62 + 0.62 * pick.y);
                }
                else
                {
                    tint = mix(tint, glassColour(hue + 1.0 / 6.0), 0.55 * smoothstep(0.35, 0.75, seaRough(p * 0.32 + h * 31.0)));
                }

                // the light in the glass: strong in the middle of a piece, sunk at its lead, in streaks and seeds as old glass has them
                float streak = seaNoise(vec2(p.x * 1.1 + p.y * 0.5, p.y * 5.5 - p.x * 2.2) + h * 20.0) * 0.6 + seaNoise(p * 7.0 + h * 9.0) * 0.4;
                float glow = lit * (0.72 + 0.42 * smoothstep(0.0, 0.40, edge)) * (0.84 + 0.32 * mix(streak, 0.5, smoothstep(0.03, 0.12, px)));
                vec3 through = tint + 0.05;
                vec3 alone = through * glow * 0.92 + tint * tint * glow * 0.30;
                vec3 both = light * (tint * 0.86 + 0.20) * 2.15 + alone * 0.42;              // through both panes: the colours mix, darker and richer
                both = max(mix(vec3(dot(both, vec3(0.30, 0.59, 0.11))), both, 1.40), 0.0);
                float body = smoothstep(-px, px, d);
                light = mix(light, mix(alone, both, cover), body);
                cover = max(cover, body);
                shine = mix(shine, k.y < uMaterial._Glass.y ? 1.0 : 0.25 * shine, body);

                float rim = (1.0 - smoothstep(line * 1.2, line * 1.2 + max(px, 0.012), abs(d - line * 0.6)));            // the rim is the widest lead
                float bar = (1.0 - smoothstep(line * 0.36, line * 0.36 + max(px, 0.012), edge)) * body;
                float metal = max(rim, bar) * thin;
                // the polish of the sheet: a thin bright bevel inside the rim on the side of the light, and one broad soft gleam across it
                float lean = smoothstep(-0.02, 0.05, d - inside(turn * (o + m * vec2(-0.07, 0.07)), size, h));
                float bevel = smoothstep(line * 1.7, line * 2.1, d) * (1.0 - smoothstep(line * 2.5, line * 4.0, d)) * lean * thin;
                float gleam = smoothstep(0.80, 1.0, sin(dot(o, m * vec2(0.62, -0.78)) * 5.4 / wide + h.x * 6.28)) * body;
                light += (vec3(0.55, 0.62, 0.70) * bevel * 0.40 + vec3(0.30, 0.34, 0.40) * gleam * 0.30) * (0.35 + 0.65 * lit);
                ink = max(ink * (1.0 - 0.62 * body), metal);                       // the lead of a pane below is only a soft line through the glass above it
                cover = max(cover, rim * thin);
            }
    }
    light = mix(light, vec3(0.012, 0.016, 0.026), ink * 0.95);
    light *= uMaterial._Glass.z; halo *= uMaterial._Glass.z;
    halo = halo / (1.0 + halo);
    light = 1.0 - exp(-light * 1.25);
    float open_ = 1.0 - cover, dusk = min(0.55 + 0.35 * dark, 0.95) * open_;                                  // the plain sea between the panes is a little darker than its own face, and darker still in the shade of a pane
    float glowing = open_ * clamp(max(halo.r, max(halo.g, halo.b)), 0.0, 0.6);
    float a = cover * 0.985 + (1.0 - (1.0 - dusk) * (1.0 - glowing)) * open_;
    vec3 c = (light * cover * 0.985 + (Sea * max(1.0 - 0.7 * dark, 0.1) * dusk + halo * 0.9) * open_) / max(a, 1e-3);
    // On the dark side of the globe the lit panes glow from below and shine a little more; the plain sea between them goes black.
    vec3 sun = seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz);
    float night = 1.0 - smoothstep(0.50, 0.98, sun.r);
    vec3 day = mix(sun, vec3(1.0 + 0.18 * night), clamp(shine * cover + glowing * 1.2, 0.0, 1.0) * mix(0.4, 1.0, night));
    outColor = vec4(c * uMaterial._Color.rgb * day, a * smoothstep(0.0, 0.035, vColor.r) * vColor.a * uMaterial._Color.a);
}
