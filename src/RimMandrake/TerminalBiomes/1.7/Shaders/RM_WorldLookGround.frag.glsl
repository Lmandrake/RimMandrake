#version 450
#include "RM_WorldLookShared.glsl"

layout(location = 0) in vec4 vPlaceAB;
layout(location = 1) in vec4 vPlaceC;
layout(location = 2) in vec4 vShare;
layout(location = 3) in vec4 vHigh;
layout(location = 4) in vec3 vWorldPos;

layout(location = 0) out vec4 outColor;

layout(set = 0, binding = 1) uniform FragmentUniforms
{
    vec4 SunDir;
    mat4 WorldToCamera;
    mat4 ViewProj;
} uFragment;

// All colours are 0 to 1. The numbers come from WorldLooks/looks.xml through RM_WorldLooks.cs.
layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;    // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Tile;     // @default = vec4(2.62, 12.0, 14.5, 0.0)       width of a tile; tiles in one repeat of Hills, of Mountains; sharper pictures
    vec4 _Edge;     // @default = vec4(1.6, 0.95, 2.1, 0.11)        ragged borders; the picture decides at a border; crisp; great light and dark patches
    vec4 _Relief;   // @default = vec4(0.75, 0.97, 0.10, 0.62)      height share of the picture; strength; from, to
    vec4 _Slope;    // @default = vec4(0.95, 0.0, 1.0, 0.45)        shade on woods; bare rock in woods on hills, on mountains; pale crests
    vec4 _RockEdge; // @default = vec4(1.6, 2.2, 0.0, 0.0)          the slope decides where rock colours meet; crisp; from orbit: how much of the drawing of flat ground fades, how much its light and dark patches grow
    vec4 _Foot;     // @default = vec4(0.0, 0.0, 0.0, 0.42)         shade at the foot of high ground; w = strength
    vec4 _FootAt;   // @default = vec4(0.11, 5.0, 0.0, 1.0)         how far it falls, in tiles; how soft (mip level); fine detail drawn stronger; from far away the ranges are drawn so many times larger
    vec4 _Dust;     // @default = vec4(0.87, 0.62, 0.39, 0.0)       w = strength
    vec4 _Beach;    // @default = vec4(0.77, 0.71, 0.56, 0.5)       w = strength
    vec4 _Coast;    // @default = vec4(0.24, 0.075, 0.16, 0.0)      land begins at this share; how ragged; width of the beach; w = how much snow lies on flat ground
    vec4 _Grade;    // @default = vec4(1.0, 1.0, 0.0, 1.0)
    vec4 _Cast;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Dark;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _HillsMean;     // @default = vec4(0.5, 0.5, 0.5, 0.88)    w = how white the snow is where it lies best
    vec4 _MountainsMean; // @default = vec4(0.5, 0.5, 0.5, 0.46)    w = how much land the snow leaves bare
    vec4 _Mean0;    // @default = vec4(0.5, 0.5, 0.5, 0.1)          mean colour of the ground picture; w = how far its light varies
    vec4 _Mean1;    // @default = vec4(0.5, 0.5, 0.5, 0.1)
    vec4 _Mean2;    // @default = vec4(0.5, 0.5, 0.5, 0.1)
    vec4 _Tint0;    // @default = vec4(1.0, 1.0, 1.0, 0.0)          w = how much of the picture's own hue is taken away
    vec4 _Tint1;    // @default = vec4(1.0, 1.0, 1.0, 0.0)
    vec4 _Tint2;    // @default = vec4(1.0, 1.0, 1.0, 0.0)
    vec4 _HillTone0;     // @default = vec4(1.0, 1.0, 1.0, 1.0)     colour of the rock over this biome
    vec4 _HillTone1;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _HillTone2;     // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _MountainTone0; // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _MountainTone1; // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _MountainTone2; // @default = vec4(1.0, 1.0, 1.0, 1.0)
    vec4 _Kind0;    // @default = vec4(9.5, 0.0, 0.0, 0.0)          tiles in one repeat; share of woods; a number of its own for the borders; from orbit: how much of the drawing fades (streets on a grid read as cloth)
    vec4 _Kind1;    // @default = vec4(9.5, 0.0, 0.0, 0.0)
    vec4 _Kind2;    // @default = vec4(9.5, 0.0, 0.0, 0.0)
    vec4 _Snow;     // @default = vec4(0.88, 0.92, 0.96, 0.0)       the thin dust of snow on cold land; w = how much (0 = none, 1 = thin). No room for a 33rd: the game draws a material of over 32 numbers pink
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _Ground0;
layout(set = 2, binding = 2) uniform sampler2D _Ground1;
layout(set = 2, binding = 3) uniform sampler2D _Ground2;
layout(set = 2, binding = 4) uniform sampler2D _Hills;
layout(set = 2, binding = 5) uniform sampler2D _Mountains;

vec3 chart;            // share of the three charts at this pixel
vec2 dxA, dyA, dxB, dyB, dxC, dyC;

float orbit;                                                                                 // 0 near the ground, 1 seen from orbit
vec2 moveA, moveB;                                                                           // from orbit: which part of a picture lies here, and the next one
float toB;

// A picture at this place, read from each chart that has a share here. move = the part of the picture, in repeats.
vec4 partAt(sampler2D t, float tiles, vec2 move)
{
    float k = 1.0 / tiles, g = k * uMaterial._Tile.w;
    vec2 a = vPlaceAB.xy * k + move, b = vPlaceAB.zw * k + move, d = vPlaceC.xy * k + move;
    vec4 c = vec4(0.0);
    if (chart.x > 0.004) c += chart.x * textureGrad(t, a, dxA * g, dyA * g);
    if (chart.y > 0.004) c += chart.y * textureGrad(t, b, dxB * g, dyB * g);
    if (chart.z > 0.004) c += chart.z * textureGrad(t, d, dxC * g, dyC * g);
    if (uMaterial._FootAt.z > 0.0)                                                           // against the same picture out of focus
    {
        float o = 6.0 * g;
        vec3 far = vec3(0.0);
        if (chart.x > 0.004) far += chart.x * textureGrad(t, a, dxA * o, dyA * o).rgb;
        if (chart.y > 0.004) far += chart.y * textureGrad(t, b, dxB * o, dyB * o).rgb;
        if (chart.z > 0.004) far += chart.z * textureGrad(t, d, dxC * o, dyC * o).rgb;
        c.rgb *= clamp(1.0 + uMaterial._FootAt.z * (lookLum(c.rgb) / max(lookLum(far), 0.02) - 1.0), 0.4, 1.8);
    }
    return c;
}

// From orbit a hundred repeats of a picture are in view at once. There each stretch of land takes another part of it, so no row shows.
vec4 pictureAt(sampler2D t, float tiles)
{
    if (orbit <= 0.0) return partAt(t, tiles, vec2(0.0));
    vec4 c = toB <= 0.0 ? partAt(t, tiles, moveA) : toB >= 1.0 ? partAt(t, tiles, moveB) : mix(partAt(t, tiles, moveA), partAt(t, tiles, moveB), toB);
    return orbit >= 1.0 ? c : mix(partAt(t, tiles, vec2(0.0)), c, orbit);
}

vec4 farther(sampler2D t, float tiles, float away)
{
    if (away <= 0.0) return pictureAt(t, tiles);
    vec4 far = pictureAt(t, tiles * uMaterial._FootAt.w);
    return away >= 1.0 ? far : mix(pictureAt(t, tiles), far, away);
}

float heightPart(sampler2D t, float tiles, vec2 shift, vec2 move, float level)
{
    float k = 1.0 / tiles;
    return chart.x * textureLod(t, (vPlaceAB.xy + shift) * k + move, level).a + chart.y * textureLod(t, (vPlaceAB.zw + shift) * k + move, level).a
         + chart.z * textureLod(t, (vPlaceC.xy + shift) * k + move, level).a;
}

// The height of a range a little way toward the light (the left of the screen), out of focus: what stands there throws its shade here.
float heightAt(sampler2D t, float tiles, vec2 shift, float level)
{
    return heightPart(t, tiles, shift, orbit < 0.5 ? vec2(0.0) : toB < 0.5 ? moveA : moveB, level);
}

// The height that pictureAt shows a little way off, sharp: the same parts of the picture in the same shares, or a step stands where they change.
float heightBeside(sampler2D t, float tiles, vec2 shift, float px)
{
    float level = max(0.5, log2(px * 2048.0 / tiles));
    if (orbit <= 0.0) return heightPart(t, tiles, shift, vec2(0.0), level);
    float h = toB <= 0.0 ? heightPart(t, tiles, shift, moveA, level) : toB >= 1.0 ? heightPart(t, tiles, shift, moveB, level)
            : mix(heightPart(t, tiles, shift, moveA, level), heightPart(t, tiles, shift, moveB, level), toB);
    return orbit >= 1.0 ? h : mix(heightPart(t, tiles, shift, vec2(0.0), level), h, orbit);
}

float upwindOf(sampler2D t, float tiles, float away, vec2 shift, float px)
{
    if (away <= 0.0) return heightBeside(t, tiles, shift, px);
    float far = heightBeside(t, tiles * uMaterial._FootAt.w, shift, px);
    return away >= 1.0 ? far : mix(heightBeside(t, tiles, shift, px), far, away);
}

vec3 groundColour(sampler2D t, vec4 kind, vec4 mean, vec4 tint, out float light)
{
    vec3 c = pictureAt(t, kind.x).rgb;
    c = mix(c, mean.rgb, orbit * kind.w);
    float y = lookLum(c), m = lookLum(mean.rgb);
    light = clamp((y - m) / max(mean.w, 0.01), -1.5, 1.5);
    c = mix(c, y / max(m, 0.01) * mean.rgb, tint.w);
    return c * tint.rgb;
}

float borderNoise(vec3 p, float seed)
{
    vec3 o = vec3(seed * 17.31, seed * -9.77, seed * 5.13);
    return lookNoise(p * 0.625 + o) + 0.55 * lookNoise(p * 1.61 + o.yzx) + 0.30 * lookNoise(p * 4.3 + o.zxy);
}

const vec3 UNDER_SUN = vec3(0.0, 0.0, -1.0);                                                 // RM_WorldPeaks.SubstellarDir: the wind of the night blows to it along the ground
float frost;                                                                                 // 0 = no snow here ... 1 = the coldest land
vec2 upwind;                                                                                 // a little way against the wind, the same on every chart
float drift = 0.0, slab = 0.0, lit = 1.0;                                                    // how well snow lies on the high ground here; how much of the ground that is; the light on it

float relief(float amount, float height)
{
    return smoothstep(uMaterial._Relief.z, uMaterial._Relief.w, amount * (1.0 + uMaterial._Relief.x * (height - 0.5) * 2.0)) * uMaterial._Relief.y;
}

// Dry snow is blown off the slopes that face the wind. It stays behind each ridge, on the heights and in the hollows. before = the height a little way upwind.
void drifts(vec4 pic, float amount, float before)
{
    float al = smoothstep(0.15, 0.75, relief(amount, pic.a)), rise = pic.a - before;
    float here = 1.05 * smoothstep(0.0, 0.22, -rise) + 0.50 * smoothstep(0.55, 0.95, pic.a) + 0.30 * (1.0 - smoothstep(0.08, 0.32, pic.a)) - 0.55 * smoothstep(0.0, 0.18, rise);
    drift = mix(drift, clamp(here, 0.0, 1.0), al);
    slab = mix(slab, 1.0, al);
}

void range(inout vec3 img, vec4 pic, float amount, float below, vec3 mean, float bare, vec3 q, float woods, vec3 t0, vec3 t1, vec3 t2)
{
    float al = relief(amount, pic.a);
    float sh = clamp(lookLum(pic.rgb) / max(lookLum(mean), 0.01), 0.25, 1.9);
    float shade = max(relief(amount, below) - al * 0.7, 0.0) * uMaterial._Foot.w * smoothstep(0.30, 0.85, amount);     // no blot of shade on ground that is nearly flat
    float rock = smoothstep(0.40, 0.72, amount);
    img *= 1.0 + (sh - 1.0) * al * max(woods, 1.0 - rock) * uMaterial._Slope.x * (1.0 - orbit * uMaterial._RockEdge.z * (1.0 - rock));             // on woods and on nearly flat ground only light and shade lie
    al *= rock;
    al *= 1.0 - woods * (1.0 - bare * smoothstep(0.75, 1.15, amount * (0.35 + pic.a)));
    vec3 r = pow(max(q * exp(uMaterial._RockEdge.x * (sh - 1.0) * (1.0 - abs(2.0 * q - 1.0))), 1e-5), vec3(uMaterial._RockEdge.y));
    r /= r.x + r.y + r.z;
    vec3 tone = r.x * t0 + r.y * t1 + r.z * t2;
    tone = mix(tone, vec3(lookLum(tone) * 1.15), uMaterial._Slope.w * smoothstep(1.05, 1.7, sh));
    img = mix(img, uMaterial._Foot.rgb, shade);
    img = mix(img, pic.rgb * tone, al);
    lit = mix(lit, sh, al);
}

// The share of the ground that the snow hides. ground = the light of the flat ground: its cracks hold the snow.
float dusting(vec3 p, float px, float ground)
{
    vec3 w = p + 0.7 * vec3(lookNoise(p * 0.7 + 5.0), lookNoise(p * 0.7 + 15.0), lookNoise(p * 0.7 + 25.0));                      // no straight side of the noise is left
    float patches = 0.5 + 0.5 * (0.60 * lookNoise(w * 0.31 + 71.0) + 0.45 * lookNoise(w * 0.83 + 83.0) + 0.25 * lookNoise(w * 2.1 + 97.0));
    float where = smoothstep(uMaterial._MountainsMean.w - 0.3, uMaterial._MountainsMean.w + 0.3, patches + 0.45 * (sqrt(frost) - 1.0) + 0.16 * (uMaterial._Snow.w - 1.0));
    float fine = lookNoise(w * 5.3 + 13.0) + 0.6 * lookNoise(w * 12.7 + 29.0) * (1.0 - smoothstep(0.02, 0.06, px));
    float plain = uMaterial._Coast.w * clamp(0.5 + 0.45 * fine - 0.35 * ground, 0.0, 1.0);
    float much = min(mix(plain, 0.7 * drift, slab) * where * uMaterial._HillsMean.w * uMaterial._Snow.w, 0.92);
    vec3 along = vec3(p.xy, 0.2 * p.z) / max(length(p.xy) / length(p), 0.35) + 0.12 * (w - p);                             // long streaks to UNDER_SUN, as the wind blows
    float grain = 2.6 * slab * (lit - 1.0) + (0.9 * lookNoise(along * 13.0 + 37.0) + 0.8 * lookNoise(along * 37.0 + 43.0)) * (1.0 - smoothstep(0.008, 0.035, px));
    return clamp(much + 2.8 * much * (1.0 - much) * grain, 0.0, 0.92) * smoothstep(0.0, 0.12, frost);                       // it thins out along the drawn ridges and in streaks, never as a blot
}

// Thin haze in long torn banks.
float mist(vec3 p)
{
    vec3 w = p + 0.9 * vec3(lookNoise(p * 0.45), lookNoise(p * 0.45 + 9.0), lookNoise(p * 0.45 + 18.0));
    float b = lookNoise(w * 0.32 + 11.0) + 0.6 * lookNoise(w * 0.77 + 5.0) + 0.3 * lookNoise(w * 1.9 + 2.0);
    return smoothstep(-0.25, 0.95, b);
}

void main()
{
    vec3 p = vWorldPos / uMaterial._Tile.x;                                                  // the place, in tile widths
    float px = max(length(dFdx(p)), length(dFdy(p)));                                        // tile widths in one pixel
    dxA = dFdx(vPlaceAB.xy); dyA = dFdy(vPlaceAB.xy); dxB = dFdx(vPlaceAB.zw); dyB = dFdy(vPlaceAB.zw); dxC = dFdx(vPlaceC.xy); dyC = dFdy(vPlaceC.xy);
    float land = 1.0 - vShare.w, wide = fwidth(land);

    float shore = lookShore(p, uMaterial._Coast, px), soft = clamp(wide * 0.75, 0.008, 0.02);
    float cover = smoothstep(shore - soft, shore + soft, land);
    if (vShare.w > 0.0 && cover <= 0.0) discard;

    chart = vec3(1.0 - vPlaceC.z - vPlaceC.w, vPlaceC.zw);
    if (chart.x < 0.999)
    {
        vec3 n = vec3(seaNoise(vPlaceAB.xy * 1.9), seaNoise(vPlaceAB.zw * 1.9), seaNoise(vPlaceC.xy * 1.9));
        chart = pow(max(chart, 0.0) * exp(1.8 * n), vec3(3.0));
        chart /= chart.x + chart.y + chart.z;
    }

    orbit = smoothstep(0.014, 0.027, px);
    if (orbit > 0.0)
    {
        float l = 9.0 * (0.5 + 0.5 * lookNoise(p * 0.11 + 57.0)), i = floor(l);
        moveA = fract(vec2(0.754, 0.569) * i); moveB = fract(vec2(0.754, 0.569) * (i + 1.0));
        toB = smoothstep(0.35, 0.65, l - i);
    }

    vec3 q = max(vShare.xyz, 0.0);
    q /= max(q.x + q.y + q.z, 1e-4);
    bool one = max(q.x, max(q.y, q.z)) > 0.999;
    if (!one)
    {
        vec3 n = vec3(q.x > 0.0 ? borderNoise(p, uMaterial._Kind0.z) : 0.0, q.y > 0.0 ? borderNoise(p, uMaterial._Kind1.z) : 0.0, q.z > 0.0 ? borderNoise(p, uMaterial._Kind2.z) : 0.0);
        q = pow(q * exp(uMaterial._Edge.x * n), vec3(2.75));
        q /= max(q.x + q.y + q.z, 1e-6);
    }
    vec3 c0 = vec3(0.0), c1 = vec3(0.0), c2 = vec3(0.0), light = vec3(0.0);
    if (q.x > 0.002) c0 = groundColour(_Ground0, uMaterial._Kind0, uMaterial._Mean0, uMaterial._Tint0, light.x);
    if (q.y > 0.002) c1 = groundColour(_Ground1, uMaterial._Kind1, uMaterial._Mean1, uMaterial._Tint1, light.y);
    if (q.z > 0.002) c2 = groundColour(_Ground2, uMaterial._Kind2, uMaterial._Mean2, uMaterial._Tint2, light.z);
    vec3 s = q;
    if (!one)
    {
        s = pow(q * exp(uMaterial._Edge.y * light * (1.0 - abs(2.0 * q - 1.0))), vec3(uMaterial._Edge.z)) * step(0.002, q);
        s /= max(s.x + s.y + s.z, 1e-6);
    }
    vec3 img = c0 * s.x + c1 * s.y + c2 * s.z;
    img *= 1.0 + uMaterial._Edge.w * (1.0 + orbit * uMaterial._RockEdge.w) * (lookNoise(p * 0.18 + 3.0) + 0.6 * lookNoise(p * 0.43 + 19.0));

    float woods = dot(q, vec3(uMaterial._Kind0.y, uMaterial._Kind1.y, uMaterial._Kind2.y));
    vec2 shift = vec2(-uMaterial._FootAt.x, 0.0);
    frost = uMaterial._Snow.w > 0.0 ? vHigh.w : 0.0;
    if (frost > 0.0)
    {
        vec3 n = normalize(vWorldPos), wind = UNDER_SUN - n * dot(n, UNDER_SUN), east = cross(n, vec3(0.0, 1.0, 0.0));
        east /= max(length(east), 1e-3);
        upwind = -max(0.07, 1.6 * px) * vec2(dot(wind, east), -dot(wind, cross(east, n))) / max(length(wind), 0.05);          // v runs south
    }
    float away = uMaterial._FootAt.w > 1.0 ? smoothstep(0.018, 0.032, px) : 0.0;              // from far away the strokes of a pen are lost: larger ranges keep them
    if (vHigh.x > 0.02)
    {
        vec4 pic = farther(_Hills, uMaterial._Tile.y, away);
        float below = heightAt(_Hills, uMaterial._Tile.y, shift, uMaterial._FootAt.y);
        range(img, pic, vHigh.x, below, uMaterial._HillsMean.rgb, uMaterial._Slope.y, q, woods, uMaterial._HillTone0.rgb, uMaterial._HillTone1.rgb, uMaterial._HillTone2.rgb);
        if (frost > 0.0) drifts(pic, vHigh.x, upwindOf(_Hills, uMaterial._Tile.y, away, upwind, px));
    }
    if (vHigh.y > 0.02)
    {
        vec4 pic = farther(_Mountains, uMaterial._Tile.z, away);
        float below = heightAt(_Mountains, uMaterial._Tile.z, shift, uMaterial._FootAt.y);
        range(img, pic, vHigh.y, below, uMaterial._MountainsMean.rgb, uMaterial._Slope.z, q, woods, uMaterial._MountainTone0.rgb, uMaterial._MountainTone1.rgb, uMaterial._MountainTone2.rgb);
        if (frost > 0.0) drifts(pic, vHigh.y, upwindOf(_Mountains, uMaterial._Tile.z, away, upwind, px));
    }
    if (frost > 0.0)
        img = mix(img, uMaterial._Snow.rgb * clamp(0.35 + 0.65 * lit, 0.35, 1.15), dusting(p, px, dot(light, s)));

    if (vShare.w > 0.0)
        img = mix(img, uMaterial._Beach.rgb, uMaterial._Beach.w * (1.0 - smoothstep(0.0, max(uMaterial._Coast.z, wide * 2.2), land - shore)));

    vec4 dark = vec4(mix(uMaterial._Dark.rgb, vec3(1.0), 0.65 * woods), uMaterial._Dark.w);   // the shade of a wood stays green, the shade of rock takes the sky
    img = lookGrade(img, uMaterial._Grade, uMaterial._Cast.rgb, dark);
    if (uMaterial._Dust.w > 0.0)                                                            // haze lies in the light, over all, and thickest over the shade
        img = mix(img, uMaterial._Dust.rgb, uMaterial._Dust.w * vHigh.z * mist(p) * (1.0 - 0.8 * woods));
    outColor = vec4(img * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), (vShare.w > 0.0 ? cover : 1.0) * uMaterial._Color.a);
}
