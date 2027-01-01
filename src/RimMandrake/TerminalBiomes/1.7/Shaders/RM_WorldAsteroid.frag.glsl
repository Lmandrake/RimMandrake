#version 450
#include "RM_WorldSeaNoise.glsl"
#include "RM_WorldFxRings.glsl"

// An asteroid of the world map: a solid rock, not a picture of one. The ray of each pixel is followed to the ground of the rock, whose height over each
// direction lies in _Shape (Tools/bake_asteroids.py). The light is that of the real sun, and the way to the sun is followed over the same ground, so
// each crater throws its shadow. No outline: past the edge there is only the halo of one that is chosen.
layout(location = 0) in vec3 vWorldPos;      // the channels stand in RM_WorldAsteroid.vert.glsl
layout(location = 1) flat in vec4 vHalo;
layout(location = 2) flat in vec4 vBall;
layout(location = 3) flat in vec4 vTurn;
layout(location = 4) flat in vec4 vStone;
layout(location = 5) flat in vec4 vOre;

layout(location = 0) out vec4 outColor;

layout(set = 0, binding = 1) uniform FragmentUniforms
{
    vec4 SunDir;
    mat4 WorldToCamera;
    mat4 ViewProj;
} uFragment;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;       // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Rings;       // @default = vec4(0.0, 1.0, 0.0, 0.0)       xyz = the way that stands upright on the rings, w = their strength, 0 when they are not drawn
    vec4 _Veil;        // @default = vec4(1.0, 1.0, 0.0, 0.0)       x = how much of all is seen, y = how much of what stands before the globe
    float _RMTime;     // @default = 0.0                            seconds of the real clock
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _Shape;     // rgb = the way the ground faces, a = height
layout(set = 2, binding = 2) uniform sampler2D _Ground;    // r = open sky, g = dust, b = ore, a = grain

const float Cell = 512.0, Gutter = 8.0, Low = 0.15;        // the same numbers as in bake_asteroids.py
const vec2 Sheet = vec2(5.0, 2.0);
const float Planet = 100.0;                                // its radius in units of the world

vec3 turnBack(vec3 v, vec4 q) { return v + 2.0 * cross(-q.xyz, cross(-q.xyz, v) + q.w * v); }

vec2 placeOf(vec3 d)
{
    vec2 p = d.xy / (abs(d.x) + abs(d.y) + abs(d.z));
    vec2 s = vec2(p.x >= 0.0 ? 1.0 : -1.0, p.y >= 0.0 ? 1.0 : -1.0);
    if (d.z < 0.0) p = (1.0 - abs(p.yx)) * s;
    float which = floor(vStone.w);
    vec2 cell = vec2(mod(which, Sheet.x), floor(which / Sheet.x));
    return (cell * Cell + Gutter + (p * 0.5 + 0.5) * (Cell - 2.0 * Gutter)) / (Sheet * Cell);
}

// How far a point lies over the ground, straight up from the middle of the rock; less than 0 = inside.
float over(vec3 p, float level)
{
    float l = length(p);
    return l - mix(Low, 1.0, textureLod(_Shape, placeOf(p / max(l, 1e-4)), level).a);
}

// Light on dusty stone: it does not fade toward the edge of the ball as it does on plaster.
float dusty(float nl, float nv) { return nl * mix(1.0, 1.45 / (nl + nv + 0.30), 0.38); }

float glint(vec3 n, vec3 l, vec3 v, float rough)
{
    float nh = max(dot(n, normalize(l + v)), 0.0), a = rough * rough, k = nh * nh * (a * a - 1.0) + 1.0;
    return a * a / (3.1416 * k * k) * max(dot(n, l), 0.0);
}

void main()
{
    mat3 r = mat3(uFragment.WorldToCamera);
    vec3 eye = -(uFragment.WorldToCamera[3].xyz * r), see = normalize(vWorldPos - eye), sun = -normalize(uFragment.SunDir.xyz + vec3(0.0, 0.0, 1e-9));
    vec3 mid = vBall.xyz;
    float size = vBall.w, along = dot(mid - eye, see);
    vec3 nearest = eye + see * along - mid;                                                  // where the ray passes the middle; small numbers from here on
    vec4 turn = vec4(vTurn.xyz, sqrt(max(1.0 - dot(vTurn.xyz, vTurn.xyz), 0.0)));
    vec3 o = turnBack(nearest, turn) / size, d = turnBack(see, turn), s = turnBack(sun, turn);
    float px = max(length(dFdx(nearest)), length(dFdy(nearest))) / size;                     // one pixel, on a rock whose farthest point is 1
    float level = clamp(log2(px / 0.0057), 0.0, 3.5);

    // the planet before it, with the soft edge of one pixel
    float toMid = -dot(eye, see), miss = length(eye + see * toMid), seen = vTurn.w;
    seen *= uMaterial._Veil.x;
    if (along > toMid) seen *= smoothstep(Planet, Planet + max(px * size, 0.15), miss);
    else seen *= mix(uMaterial._Veil.y, 1.0, smoothstep(Planet, Planet + max(px * size, 0.15), miss));
    if (seen < 0.003) { outColor = vec4(0.0); return; }

    // A large rock that one can fly to, before the globe: a black one looked like a hole in the land and a red one over the sea like an island. So it throws a soft
    // shadow away from the sun, and its dark side gets a little light. `land` is 0 beside the globe, for small rocks and for the rubble of the belt.
    float land = step(8.0, vOre.w) * smoothstep(10.0, 26.0, 1.0 / px) * (1.0 - smoothstep(Planet - 1.0, Planet, miss)) * step(along, toMid);
    vec3 aside = sun - see * dot(sun, see);                                                  // where the sun stands beside the rock, as the camera sees it

    // follow the ray to the ground
    float half_ = 1.0 - dot(o, o), t = -sqrt(max(half_, 0.0)), end = -t, last = t, close = 9.0, where_ = 0.0;
    bool hit = false;
    if (half_ > 0.0)
        for (int i = 0; i < 72; i++)                                                           // a ray along a ridge needs many short steps; when they ran out there, the light behind the rock shone through it
        {
            float f = over(o + d * t, level);
            if (f < close) { close = f; where_ = t; }
            if (f <= 0.0) { hit = true; break; }
            last = t;
            t += max(f * 0.55, 0.004 + 0.25 * px + 0.0016 * max(float(i) - 20.0, 0.0));
            if (t > end) break;
        }
    if (hit)
    {
        for (int i = 0; i < 5; i++) { float m = 0.5 * (last + t); if (over(o + d * m, level) > 0.0) last = m; else t = m; }
        where_ = t;
    }
    float away = half_ > 0.0 ? max(close, 0.0) * 0.85 : sqrt(1.0 - half_) - 0.80;
    float whole = hit ? 1.0 : half_ > 0.0 ? clamp(1.0 - away / px, 0.0, 1.0) : 0.0;

    vec3 light = vec3(0.0);
    if (whole > 0.0)
    {
        vec3 p = o + d * where_, at = mid + nearest + see * (where_ * size);
        vec2 uv = placeOf(normalize(p));
        vec3 n = normalize(textureLod(_Shape, uv, level).rgb * 2.0 - 1.0);
        vec4 g = textureLod(_Ground, uv, level);
        float nl = dot(n, s), nv = max(dot(n, -d), 0.0);

        // the way to the sun over the ground of the rock; it is read a little blurred, or the edge of the shadow is black and white noise on a large rock
        float calm = max(level, 1.5), open;
        vec3 wide = normalize(textureLod(_Shape, uv, calm).rgb * 2.0 - 1.0);
        open = smoothstep(-0.02, 0.09, dot(wide, s));
        if (open > 0.0)
        {
            float w = 0.012 + px * 0.5, narrow = 1.0;
            for (int i = 0; i < 18; i++)
            {
                float f = over(p + n * (0.010 + 0.4 * px) + s * w, calm);
                narrow = min(narrow, f / w);
                if (narrow < -0.02 || w > 1.5) break;
                w += clamp(f * 0.7, 0.012 + 0.10 * w, 0.22);
            }
            open *= smoothstep(-0.015, 0.075, narrow);
        }

        // the shadow of the planet: a soft edge, and red light from its air inside
        float day = dot(at, sun) / Planet, off = length(at / Planet - sun * day);
        float lit = max(smoothstep(0.975, 1.035, off), step(0.0, day));                          // no `name < number` in a list of names: the game's compiler reads a template there
        vec3 sunlight = mix(vec3(0.055, 0.024, 0.012), vec3(3.10, 2.92, 2.66), lit) * open;

        // light from the planet: warm from its day side, a breath of cold from its night
        vec3 up = normalize(mid);
        float phase = 0.5 + 0.5 * dot(up, sun);
        vec3 down = turnBack(normalize(-up + sun * 0.55 * (1.0 - abs(2.0 * phase - 1.0))), turn);
        float below = 0.5 + 0.5 * dot(n, down); below *= below;
        vec3 shine = (vec3(0.170, 0.118, 0.070) * phase * phase * 2.6 + vec3(0.006, 0.010, 0.014)) * below + vec3(0.0100, 0.0128, 0.0175);

        // the night: a rock between the camera and the sun turns its dark face to us. A cold glow from the edge of the planet shows its form on one side, so that
        // it is a solid stone and not a hole in the stars; the edge light below goes round that side alone, for a line all the way round looked like an empty ring
        float against = smoothstep(0.45, 0.90, dot(see, sun));                              // nothing while a part of the lit side can be seen: there the sun alone shows the form
        vec3 glowWay = turnBack(normalize(-up * 0.95 - see * 0.30), turn);
        float side = smoothstep(-0.15, 0.95, dot(n, glowWay));
        vec3 night = vec3(0.115, 0.140, 0.180) * against * (0.08 + 1.05 * side * side);
        float mark = step(4.0, mod(vOre.w, 8.0)) * vHalo.a;                                              // one that can be flown to, among the rubble of the belt: it takes more of it, in its colour
        night += mix(vHalo.rgb * vHalo.rgb, vec3(0.5), 0.35) * mark * (0.012 + 0.15 * side * side);

        // the stone
        float metal = fract(vStone.w) * 1.25, much = min(fract(vOre.w * 0.5) * 2.0, 1.0);
        vec3 stone = vStone.rgb * vStone.rgb, oreHue = vOre.rgb * vOre.rgb;
        float blotch = smoothstep(0.38, 0.62, textureLod(_Ground, uv, max(level, 3.0)).a);     // wide patches: warm and dark, or cold and light
        stone *= mix(vec3(0.97, 0.83, 0.69), vec3(1.03, 1.06, 1.12), blotch);
        float grey = dot(stone, vec3(0.3, 0.5, 0.2));
        float grain = smoothstep(0.12, 0.88, g.a);
        vec3 base = stone * (0.30 + 1.35 * grain * grain);
        base = mix(base, mix(stone, vec3(grey), 0.30) * (0.62 + 0.95 * grain), g.g * 0.60);
        float ore = smoothstep(0.10, 0.55, g.b * much * 1.6);
        base = mix(base, oreHue * (0.45 + 0.5 * grain), ore);
        float rough = mix(mix(0.72, 0.50, metal), 0.36, ore), gloss = mix(metal * 0.55 * (1.0 - 0.8 * g.g), 1.0, ore);
        vec3 shiny = mix(vec3(0.04), mix(stone * 1.3 + 0.10, oreHue, ore), gloss);

        float hollow = mix(g.r, 1.0, 0.25);
        light = base * sunlight * dusty(max(nl, 0.0), nv) * 0.62 * mix(hollow, 1.0, 0.6);
        light += shiny * sunlight * min(glint(n, s, -d, rough), 6.0) * 0.55;
        light += (base * 0.8 + 0.035) * night * hollow * 2.6;
        light += base * shine * hollow * 1.9 + shiny * shine * glint(n, down, -d, max(rough, 0.45)) * 0.6;
        float fill = max(dot(n, turnBack(normalize(-see * 0.45 - aside * 0.9 + 1e-5), turn)), 0.0);
        light += (base * 0.8 + 0.09) * vec3(0.165, 0.175, 0.19) * fill * fill * hollow * land * (1.0 + 1.8 * against * against);      // more from the night side, where the land is lighter than the rock
        float brink = 1.0 - max(dot(wide, -d), 0.0), rim = pow(brink, 3.0);              // of the blurred ground too, or the edge breaks into white specks
        light += vec3(0.030, 0.040, 0.056) * rim * mix(1.0, 0.15 + 0.85 * side, against) * (0.35 + 0.9 * (1.0 - lit)) * (0.5 + base * 2.0);
        float through = max(dot(see, sun), 0.0);                                              // against the sun the dust on the edge lights up
        light += (0.10 + base) * vec3(0.62, 0.55, 0.46) * lit * through * through * 0.6 * pow(brink, 4.0) * smoothstep(-0.45, 0.10, nl) * (1.0 - open) * mix(1.0, 0.12 + 0.88 * side, against);

        light *= 0.80;                                                                         // the film curve: deep dark, soft white
        light = clamp(light * (2.51 * light + 0.03) / (light * (2.43 * light + 0.59) + 0.14), 0.0, 1.0);
        light = pow(max(light, vec3(0.0)), vec3(1.0 / 2.2));
    }

    // a lamp on the rock of a quest: a short warm blink that is seen from each side
    float lamp = step(2.0, mod(vOre.w, 4.0));
    if (lamp > 0.5)
    {
        float beat = fract(uMaterial._RMTime / 2.6 + mid.x * 0.13), blink = smoothstep(0.0, 0.05, beat) * (1.0 - smoothstep(0.10, 0.42, beat));
        mat3 back = transpose(r);
        vec2 q = vec2(dot(nearest, back[0]), dot(nearest, back[1])) / size - vec2(0.18, 0.34);
        float far = length(q), body = max(0.030, 0.9 * px);
        light += vec3(1.0, 0.56, 0.20) * (exp(-far * far / (body * body)) * (0.35 + 1.0 * blink) + exp(-far / 0.10) * 0.42 * blink) * whole;
    }

    float alpha = whole;
    light *= whole;
    if (vHalo.a > 0.003 && step(4.0, mod(vOre.w, 8.0)) < 0.5)
    {
        float glow = exp(-away / 0.085) * (1.0 - smoothstep(1.25, 1.62, 1.0 + away)) * vHalo.a;
        light += (1.0 - whole) * vHalo.rgb * glow * 0.95;
        alpha += (1.0 - whole) * glow * 0.45;
    }

    alpha += (1.0 - alpha) * land * 0.62 * (1.0 - smoothstep(0.25, 1.25, length(nearest / size + aside * 0.42)));      // its shadow on the ground

    // the rings that lie before it: they are drawn already
    if (uMaterial._Rings.w > 0.003)
    {
        float slope = dot(uMaterial._Rings.xyz, see), way = abs(slope) > 1e-4 ? -dot(uMaterial._Rings.xyz, eye) / slope : -1.0;
        if (way > 0.0 && way < along)
        {
            float globe = 1.0 - 0.34 * step(miss, Planet) * step(way, toMid);
            seen *= 1.0 - ringDust(length(eye + see * way) / Planet, 0.01) * smoothstep(4.6, 8.6, length(eye) / Planet) * 0.92 * globe * uMaterial._Rings.w;
        }
    }
    outColor = vec4(light * uMaterial._Color.rgb, alpha) * seen;
}
