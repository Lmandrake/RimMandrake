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
    vec4 _Panes;      // @default = vec4(7.2, 0.050, 0.12, 1.8)   from the middle of one pane to the next, in tiles; half the width of a lead; share of places that hold a light well and no pane; width of one piece of glass
    vec4 _Glass;      // @default = vec4(1.4, 0.75, 1.22, 0.0)      how deep the glass lies under the water; how much of the sea it hides; strength of the colours
    float _RMTime;    // @default = 0.0
} uMaterial;

// The Twilight Sea: the living glass that floats just under its water, from coast to coast. Each pane is a sheet of its own, cut into leaded
// pieces, and each piece has its own colour. The panes lie side by side with narrow channels of dark water between them, or slide over each
// other; where they do, light passes through both. A pane that lies deeper is dimmer and bluer. The water lies over all of it: it takes
// the red out of the light first, it bends the light with slow small waves, and it lets no line be sharp.
const vec3 Sea = vec3(0.016, 0.040, 0.082);
const vec2 Lay = vec2(53.6, 62.2);            // where the panes lie on the sea: chosen by eye, so that whole panes and two or three light wells show between the islands
const float Turn = 6.2831853 / 7200.0;      // every motion ends where it began when the clock of the C# starts again (7200 s)

const vec3 Glass[7] = vec3[7](               // neighbours in a pane are 1, 2 or 3 steps from each other in this ring, never 0
    vec3(0.80, 0.030, 0.050),                // ruby
    vec3(0.035, 0.15, 0.58),                  // cobalt
    vec3(1.00, 0.45, 0.035),                 // amber
    vec3(0.02, 0.56, 0.20),                  // emerald
    vec3(0.42, 0.09, 0.76),                  // violet
    vec3(0.02, 0.56, 0.62),                  // teal
    vec3(0.88, 0.20, 0.42));                 // rose

vec3 pieceColour(ivec2 at, int first)        // the eight places round a piece all get another colour than the piece
{
    int n = (at.x + 3 * at.y + first) % 7;
    return Glass[n < 0 ? n + 7 : n];
}

vec2 middle[25];                             // the middles of the panes round this place, in widths of a pane
float grown[25];                             // how far a pane reaches over its share of the sea; below 0 = it leaves a channel. -9 = a light well, no pane

float blunt(float a, float b, float k)       // the smaller of two, with the corner between them rounded off
{
    float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);
    return mix(b, a, h) - k * h * (1.0 - h);
}

float wellAt(int j, vec2 g)                  // the distance to the ragged rim of a light well
{
    vec2 o = g - middle[j];
    return length(o * vec2(1.25, 0.85)) - 0.06 - 0.13 * seaNoise(o * 9.0 + middle[j]);
}

// How far a place lies inside the rim of a pane, in widths of a pane; below 0 = outside. A pane ends half way to each of its neighbours.
float inside(int i, vec2 g)
{
    vec2 o = g - middle[i];
    float d = 9.0, well = 0.98 - length(o);                                    // no farther: main() looks for panes one place round, and beyond that a rim would be cut
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            int j = i + x + 5 * y;
            if (grown[j] < -8.0) well = min(well, wellAt(j, g));
            if (j == i || grown[j] < -8.0) continue;
            vec2 to = middle[j] - middle[i];
            float far = length(to);
            d = blunt(d, 0.5 * far - dot(o, to) / far, 0.24);
        }
    return blunt(d + grown[i], well, 0.06);
}

// Slow small waves on the water. x and y = how far they push the picture under them aside, z = their height.
vec3 waves(vec2 q, float t)
{
    vec2 w = q + 0.9 * vec2(seaNoise(q * 0.45), seaNoise(q * 0.45 + 31.0));   // no two crests run the same way
    const vec2 k1 = vec2(5.1, 2.3), k2 = vec2(-2.7, 6.4), k3 = vec2(8.9, -5.2), k4 = vec2(3.3, 11.7);
    float a = dot(w, k1) + t * Turn * (611.0), b = dot(w, k2) + t * Turn * (787.0), c = dot(w, k3) - t * Turn * (1013.0), e = dot(w, k4) + t * Turn * (1201.0);
    vec2 push = (k1 * cos(a) * 0.36 + k2 * cos(b) * 0.30 + k3 * cos(c) * 0.12 + k4 * cos(e) * 0.09) / 6.0;
    return vec3(push, 0.36 * sin(a) + 0.30 * sin(b) + 0.20 * sin(c) + 0.14 * sin(e));
}

float web(vec2 p)                            // thin bright lines round dark meshes, as sunlight on the bed of clear water
{
    float a = 1.0 - abs(2.0 * seaNoise(p) - 1.0), b = 1.0 - abs(2.0 * seaNoise(mat2(0.8, 0.6, -0.6, 0.8) * p * 1.37 + 13.0) - 1.0);
    return pow(max(a, 0.0), 5.0) * 0.5 + pow(max(b, 0.0), 5.0) * 0.5;
}

vec3 under(vec3 light, float depth)          // light that comes up through water of this depth: the red goes first, and the water adds its own blue
{
    vec3 pass = exp(-depth * vec3(0.95, 0.46, 0.34));
    return light * pass + vec3(0.030, 0.085, 0.140) * (1.0 - pass.g);
}

void main()
{
    float t = uMaterial._RMTime;
    float wide = uMaterial._Panes.x, lead = uMaterial._Panes.y, piece = max(uMaterial._Panes.w, 0.2), deep = uMaterial._Glass.x;
    float px = max(length(dFdx(vUv)), length(dFdy(vUv)));
    float close_ = 1.0 - smoothstep(0.002, 0.008, px);                       // from the closest the grain of the glass shows
    lead *= 1.0 - 0.35 * close_;
    vec3 wave = waves(vUv, t);
    vec2 q = vUv + wave.xy * 0.080 * deep;                                    // the water bends the light
    vec2 g = q / wide + Lay + 0.055 * (vec2(seaNoise(q * 0.55), seaNoise(q * 0.55 + 71.0)) - 0.5) + 0.016 * (vec2(seaNoise(q * 2.3), seaNoise(q * 2.3 + 11.0)) - 0.5);   // no rim is straight

    vec2 cell = floor(g);
    for (int i = 0; i < 25; i++)
    {
        vec2 id = cell + vec2(i % 5 - 2, i / 5 - 2);
        vec2 h = seaHash2(id + 0.5), k = seaHash2(id + 171.0);
        middle[i] = id + 0.5 + (h - 0.5) * 0.66 + 0.045 * vec2(sin(t * Turn * floor(7.0 + 8.0 * h.y) + k.x * 6.28), cos(t * Turn * floor(6.0 + 8.0 * k.y) + h.y * 6.28));
        grown[i] = k.x < uMaterial._Panes.z ? -9.0 : k.y < 0.62 ? mix(-0.030, -0.016, k.y / 0.62) : mix(0.17, 0.36, (k.y - 0.62) / 0.38);
    }

    // the panes at this place, from the deepest to the highest
    vec3 light = Sea;
    float cover = 0.0, last = -1.0, over = 1.1 * deep;                        // over = how much water lies over what is drawn so far
    vec2 fall = vec2(-0.075, 0.068);                                         // the shade of a pane falls a little to the lower right
    for (int n = 0; n < 9; n++)
    {
        int i = -1; float high = 2.0;
        for (int m = 0; m < 9; m++)
        {
            int j = 6 + m % 3 + 5 * (m / 3);
            float r = seaHash(cell + vec2(j % 5 - 2, j / 5 - 2) + 409.0);
            if (grown[j] > -8.0 && r > last && r < high) { high = r; i = j; }
        }
        if (i < 0) break;
        last = high;
        if (length(g - middle[i]) > 1.16) continue;                           // farther than a pane and its shade can reach
        float d = inside(i, g) * wide;
        float shade = smoothstep(-0.45, 0.25, inside(i, g + fall) * wide);
        if (d < -0.6 && shade <= 0.0) continue;

        vec2 id = cell + vec2(i % 5 - 2, i / 5 - 2), h = seaHash2(id + 53.0);
        vec2 p = (g - middle[i]) * wide;                                      // the place in the pane
        float an = h.x * 6.2831853;
        p = mat2(cos(an), sin(an), -sin(an), cos(an)) * p;
        // each pane hangs a little askew: one side of it lies deeper
        float depth = deep * clamp(mix(0.92, 0.30, high) + 0.30 * p.x / wide + 0.10 * wave.z, 0.20, 1.6);
        light *= 1.0 - 0.80 * shade;
        float soft = max((0.022 + 0.034 * depth) * (1.0 - 0.72 * close_), px);                          // the water lets no line be sharp, and less so the deeper it lies
        float body = smoothstep(-soft, soft, d);
        if (body <= 0.0) continue;                                            // only its shade falls here
        light = mix(light, under(light, max(over - depth, 0.0)), body);       // the water between this pane and the one below

        // the pieces of the pane
        float size = piece * mix(0.72, 1.45, h.y * h.y);                     // small pieces in one pane, large ones in the next
        vec2 w = p / size + (vec2(seaNoise(p * 0.6 / size + h * 9.0), seaNoise(p * 0.6 / size + h * 9.0 + 23.0)) - 0.5) * 0.7;
        vec2 wi = floor(w), wf = fract(w), who = wi, next = wi;
        float f1 = 9.0, f2 = 9.0;
        for (int v = -1; v <= 1; v++)
            for (int u = -1; u <= 1; u++)
            {
                vec2 c = vec2(u, v);
                float e = length(c + 0.14 + 0.72 * seaHash2(wi + c + h * 64.0) - wf);
                if (e < f1) { f2 = f1; next = who; f1 = e; who = wi + c; } else if (e < f2) { f2 = e; next = wi + c; }
            }
        float edge = min(d, (f2 - f1) * 0.62 * size);
        int first = int(h.x * 6.99);
        vec3 tint = pieceColour(ivec2(who), first) * (0.72 + 0.50 * seaHash(who + h * 64.0 + 5.0));
        vec3 beside = pieceColour(ivec2(next), first) * (0.72 + 0.50 * seaHash(next + h * 64.0 + 5.0));
        tint = mix(tint, beside, 0.5 * (1.0 - smoothstep(0.0, lead + 0.5 * soft, (f2 - f1) * 0.62 * size)));      // under the lead the two colours run into each other: no seam

        // the light in the glass: cloudy and streaked, as living glass is, and sunk at its lead
        float cloud = 0.6 * seaRough(p * 1.3 + h * 20.0) + 0.4 * mix(seaNoise(vec2(p.x * 2.0 + p.y, p.y * 6.0 - p.x * 2.4) + h * 40.0), 0.5, smoothstep(0.03, 0.12, px));
        float glow = (0.78 + 0.24 * smoothstep(0.0, 0.42, edge)) * (0.55 + 0.85 * cloud);
        vec3 alone = (tint + 0.030) * glow * 1.25;
        vec3 both = light * (tint * 1.5 + 0.22) + alone * 0.56;               // through both panes: the colours mix, darker and richer
        float grain = 0.5;
        if (close_ > 0.0)                                                     // seeds, ropes and scum, as old glass and living skin have them
        {
            float rope = seaNoise(vec2(p.x * 9.0 + p.y * 3.0, p.y * 24.0 - p.x * 8.0) + 3.0 * seaNoise(p * 2.6 + h * 5.0)), scum = seaFbm(p * 7.0 + h * 30.0);
            grain = mix(0.5, 0.25 * rope + 0.75 * scum, close_);
            alone *= 1.0 + 1.15 * (grain - 0.5); both *= 1.0 + 0.9 * (grain - 0.5);
            edge += (scum - 0.5) * 0.085 * close_; d += (scum - 0.5) * 0.05 * close_;      // the lead is eaten away and overgrown, thick here and thin there
        }
        float line = max(0.62 * (1.0 - smoothstep(lead * 0.4, lead * 0.8 + soft, edge)), 1.0 - smoothstep(lead * 1.4, lead * 2.6 + soft, d));      // the lead: a dark soft line, widest and darkest at the rim
        both = both / (1.0 + 0.45 * both);
        vec3 face = mix(mix(alone, both, cover), Sea * 0.75, line * 0.90 * min(1.0, 2.2 * lead / max(px, 1e-4)));
        // the thick rim of the sheet gathers the light: a soft pale band inside it, stronger on the side of the light
        float lip = smoothstep(lead * 2.2, lead * 3.2 + soft, d) * (1.0 - smoothstep(lead * 3.8 + soft, lead * 7.0 + 2.6 * soft, d));
        float lean = clamp(0.5 + (d - inside(i, g + fall * 0.5) * wide) * 2.2, 0.0, 1.0);
        face += (tint * 0.30 + vec3(0.10, 0.14, 0.15)) * lip * (1.3 * grain) * (0.10 + 1.25 * lean) * min(1.0, 4.0 * lead / max(px, 1e-4));
        light = mix(light, face, body);
        cover = max(cover, body);
        over = mix(over, depth, body);
    }

    light = under(light, over);
    float high_ = smoothstep(0.003, 0.014, px);                              // seen from high up the waves are too small to show, so the water itself must dull the glass more
    light = mix(vec3(dot(light, vec3(0.30, 0.59, 0.11))), light, 1.0 - (0.12 + 0.08 * high_) * deep);
    // the surface itself: a pale sheen that comes and goes, and the net of light that the waves throw on what lies under them
    float murk = seaFbm(vUv * vec2(0.30, 0.42) + 7.0);
    float fine = 1.0 - smoothstep(0.03, 0.12, px), broad = 1.0 - smoothstep(0.14, 0.60, px);
    float net = (web(vUv * 0.62 + wave.xy * 0.16) * broad * 0.5 + web(vUv * 1.7 + wave.yx * 0.30 + 40.0) * fine * 0.4) * max(1.2 - 0.6 * over, 0.2) * cover;
    light = light * (0.92 + 0.75 * net) + vec3(0.025, 0.045, 0.055) * net;
    vec2 s = mat2(0.88, 0.47, -0.47, 0.88) * (vUv + wave.xy * 0.12);         // crests of small waves, short and broken, all with the wind: they hide what lies under them
    float gust = smoothstep(0.35, 0.70, seaNoise(s * vec2(0.35, 0.60) + 5.0));
    float crest = smoothstep(0.52, 0.90, seaNoise(s * vec2(0.8, 3.6) + 60.0)) * broad + 0.8 * smoothstep(0.50, 0.90, seaNoise(s * vec2(2.3, 10.0) + 90.0)) * fine;
    float veil = deep * (0.20 + 0.10 * high_ + 0.17 * smoothstep(0.38, 0.72, murk));
    light = mix(light, vec3(0.070, 0.150, 0.215), clamp(veil, 0.0, 0.8));
    float swell = smoothstep(0.50, 0.92, seaNoise(s * vec2(0.24, 1.25) + 30.0)) * (0.35 + 0.65 * high_);     // long swells catch the sky: they show from orbit too
    float orbit = smoothstep(0.018, 0.032, px);                               // the whole globe in view: only the sheen of the sky on the water can say that the glass lies under it
    light = mix(light, vec3(0.15, 0.24, 0.32), (0.46 + 0.20 * orbit) * swell);
    light = mix(light, vec3(0.17, 0.27, 0.35), clamp(crest * (0.12 + 0.44 * gust), 0.0, 0.7));
    // The sun on the surface: a broad soft sheen where the water throws it to the eye, broken up by the waves. It lies over the glass.
    if (dot(uFragment.SunDir.xyz, uFragment.SunDir.xyz) > 1e-6)
    {
        vec3 up = normalize(vWorldPos), toSun = -normalize(uFragment.SunDir.xyz);
        float lit = smoothstep(0.0, 0.15, dot(up, toSun));
        if (lit > 0.0)
        {
            vec3 eye = -(uFragment.WorldToCamera[3].xyz * mat3(uFragment.WorldToCamera));
            vec3 half_ = normalize(normalize(eye - vWorldPos) + toSun);
            float lay = pow(max(dot(up, half_), 0.0), 7.0);
            float rough_ = 0.55 * seaNoise(s * vec2(0.55, 1.7) + 12.0) + 0.45 * mix(0.5, seaNoise(s * vec2(1.6, 6.4) + 3.0), broad);
            light += vec3(0.27, 0.31, 0.31) * lay * lit * smoothstep(0.30, 0.85, rough_);
        }
    }

    light *= uMaterial._Glass.z;
    float a = mix(0.55, uMaterial._Glass.y, cover);
    // On the dark side of the globe the glass glows from below; the sea between the panes goes black.
    vec3 sun = seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz);
    float night = 1.0 - smoothstep(0.50, 0.98, sun.r);
    vec3 day = mix(sun, vec3(1.0 + 0.10 * night), cover * mix(0.4, 1.0, night));
    outColor = vec4(light * uMaterial._Color.rgb * day, a * smoothstep(0.0, 0.13, vColor.r) * vColor.a * uMaterial._Color.a);
}
