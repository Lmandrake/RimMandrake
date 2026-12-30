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
    float _RMTime;    // @default = 0.0
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _SaltMounds;      // two seamless pictures of the crust: rgb = salt, a = how high it stands
layout(set = 2, binding = 2) uniform sampler2D _SaltCrystals;

// The Grey Sea: water so full of salt that it is milk. Banks of white hang in it. Its bed is one crust of salt crystals from shore to
// shore: it shows where the milk is thin, pale in the shallows, and sinks into dark blue-green water in the deep. Along the shore the same
// crust lies dry, white and cracked. The sea is nearly still.
const vec3 MilkLit  = vec3(0.735, 0.780, 0.772);
const vec3 MilkDim  = vec3(0.535, 0.612, 0.628);
const vec3 Deep     = vec3(0.105, 0.280, 0.305);      // the water itself, where no bed is seen
const vec3 SaltMean  = vec3(0.73, 0.715, 0.66);          // the mean colour of _SaltMounds
const vec3 GrainMean = vec3(0.70, 0.685, 0.625);        // the mean colour of _SaltCrystals
const float MoundsWide   = 6.0;                        // tile widths in one repeat of the picture
const float CrystalsWide = 1.7;

// One of the two pictures without a repeat that the eye can find: the place is cut into triangles, each corner takes the picture at a
// chance offset, and the three are laid over each other so that the highest salt wins.
vec4 salt(sampler2D tex, vec2 p)
{
    vec2 dx = dFdx(p), dy = dFdy(p);
    vec2 g = mat2(1.0, 0.0, -0.57735027, 1.15470054) * p * 2.0;
    vec2 i = floor(g), f = fract(g);
    vec3 w = vec3(f, 1.0 - f.x - f.y);
    vec2 a, b, c;
    if (w.z > 0.0) { a = i; b = i + vec2(0.0, 1.0); c = i + vec2(1.0, 0.0); w = vec3(w.z, w.y, w.x); }
    else           { a = i + vec2(1.0); b = i + vec2(1.0, 0.0); c = i + vec2(0.0, 1.0); w = vec3(-w.z, 1.0 - w.y, 1.0 - w.x); }
    vec4 ta = textureGrad(tex, p + seaHash2(a + 3.7), dx, dy), tb = textureGrad(tex, p + seaHash2(b + 3.7), dx, dy), tc = textureGrad(tex, p + seaHash2(c + 3.7), dx, dy);
    w *= 0.35 + vec3(ta.a, tb.a, tc.a);
    w = max(w - max(w.x, max(w.y, w.z)) + 0.08, 0.0);
    w /= w.x + w.y + w.z;
    return ta * w.x + tb * w.y + tc * w.z;
}

// Crystal faces that catch the light: small, few, and each comes and goes in its own time.
float glints(vec2 q, float t, float size, float px)
{
    vec2 cell = floor(q), f = fract(q) - 0.5;
    vec2 h = seaHash2(cell + 7.0), k = seaHash2(cell + 91.0);
    if (h.x > 0.30) return 0.0;
    vec2 o = f - (k - 0.5) * 0.7;
    float an = h.y * 6.2832, c = cos(an), s = sin(an);
    o = vec2(c * o.x + s * o.y, c * o.y - s * o.x);
    float r = size * (0.5 + k.y), soft = max(px, 0.02);
    float face = smoothstep(r + soft, r - soft, abs(o.x)) * smoothstep(r * 0.6 + soft, r * 0.6 - soft, abs(o.y));
    float turn = 0.5 + 0.5 * sin(t * (0.35 + 0.5 * k.x) + h.y * 40.0);
    return face * (0.25 + 0.75 * turn * turn * turn);
}

void main()
{
    float t = uMaterial._RMTime;
    vec2 q = vUv;
    float px = length(fwidth(q));
    float ragged = vColor.r + (seaRough(q * 1.9) - 0.5) * 0.30 + (seaNoise(q * 0.62 + 11.0) - 0.62) * 0.34 * smoothstep(0.0, 0.25, vColor.r) + (seaRough(q * 6.0) - 0.5) * 0.07;
    float shore = 1.0 - smoothstep(0.0, 0.21, ragged);

    vec2 slow = q * 0.27 + vec2(t * 0.0030, -t * 0.0022);
    vec2 bend = vec2(seaRough(slow * 1.7), seaRough(slow * 1.7 + 19.0)) - 0.5;
    float milk = seaFbm(slow + bend * 1.7);
    float streak = seaFbm(vec2(q.x * 0.55, q.y * 1.3) + bend * 5.0);
    vec3 c = mix(MilkDim, MilkLit, smoothstep(0.30, 0.68, milk * 0.72 + streak * 0.28));

    // the bed: broad swells, mounds on them, crystals on the mounds
    vec4 mounds = salt(_SaltMounds, q / MoundsWide), grain = salt(_SaltCrystals, q / CrystalsWide);
    float near = 1.0 - smoothstep(0.004, 0.012, px);                                                   // close by, the crystals carry the picture
    vec4 broad = mix(vec4(SaltMean, 0.5), salt(_SaltMounds, q / 17.0 + 0.37), 1.0 - near);              // from higher up, great mounds take their place
    float swell = seaFbm(q * 0.30 + 40.0);
    float high = clamp(0.5 + (swell - 0.5) * 1.7 + (mounds.a - 0.5) * mix(0.42, 0.26, near) + (broad.a - 0.5) * 0.48 + (grain.a - 0.5) * 0.16, 0.0, 1.0);
    vec3 bed = mix(SaltMean, mounds.rgb, mix(0.50, 0.30, near)) * mix(vec3(1.0), min(grain.rgb / GrainMean, 1.26), mix(1.00, 0.28, smoothstep(0.006, 0.020, px))) * mix(vec3(1.0), broad.rgb / SaltMean, 0.74);
    bed *= mix(vec3(0.875, 0.89, 0.86), vec3(1.07, 1.07, 1.06), smoothstep(0.20, 0.62, high));            // grey in the hollows, white on the crests
    bed += vec3(1.00, 0.99, 0.95) * (glints(q * 13.0, t, 0.15, px * 13.0) * (1.0 - smoothstep(0.02, 0.06, px)) * 0.46
                                   + glints(q * 3.7 + 5.0, t, 0.09, px * 3.7) * (1.0 - smoothstep(0.05, 0.13, px)) * (1.0 - near) * 0.45) * smoothstep(0.35, 0.6, high) * smoothstep(0.45, 0.85, grain.a);

    bed = mix(bed, vec3(dot(bed, vec3(0.34, 0.46, 0.20))), 0.35);

    bed *= mix(0.95, 1.0, near); bed -= mix(0.45, 0.10, near) * max(bed - 0.72, 0.0);

    // the shore: the same crust above the water, whiter and cracked into plates. It has no edge of its own: the water over it only deepens.
    if (shore > 0.0)
    {
        vec2 sp = q * 2.7 + (vec2(seaNoise(q * 5.0), seaNoise(q * 5.0 + 31.0)) - 0.5) * 0.45, si = floor(sp), sf = fract(sp);
        float f1 = 9.0, f2 = 9.0;
        for (int y = -1; y <= 1; y++)
            for (int x = -1; x <= 1; x++)
            {
                vec2 g = vec2(x, y);
                float d = length(g + 0.15 + 0.7 * seaHash2(si + g) - sf);
                if (d < f1) { f2 = f1; f1 = d; } else if (d < f2) f2 = d;
            }
        float rim = f2 - f1, wide = max(0.05, px * 4.0);
        float ridge = (1.0 - smoothstep(wide, wide * 3.2, rim)) * smoothstep(0.30, 0.55, seaRough(q * 2.3 + 9.0));     // the plates push each other up: a white ridge with a crack along its top
        float crack = (1.0 - smoothstep(0.0, wide * 0.8, rim)) * ridge;
        vec3 dry = mix(bed, vec3(dot(bed, vec3(0.34, 0.46, 0.20))), 0.65);                    // dry salt has lost its stain
        dry = vec3(0.780, 0.785, 0.758) * (mix(0.70, 0.58, near) + mix(0.30, 0.42, near) * dry / 0.70) * (1.0 + 0.10 * ridge - 0.18 * crack);
        bed = mix(bed, dry, shore * 0.85);
    }

    // the water over the bed: none at the shore, deeper and deeper away from it, with broad shallows where the bed swells up
    float under = smoothstep(0.0, 1.0, ragged) * max(1.26 - 1.85 * swell - 0.45 * (high - 0.5), 0.0) + smoothstep(0.0, 0.7, ragged) * 0.16;
    vec3 pass = exp(-clamp(under, 0.0, 1.20) * vec3(1.72, 1.50, 1.52));
    bed = mix(bed, SaltMean, 0.40 * (1.0 - pass.g));                                                    // fine edges drown in the deep
    bed = bed * pass + Deep * (0.80 + 0.40 * high) * (1.0 - pass);              // even in the deep the crust stays a shadow of itself

    float window = 1.0 - smoothstep(0.31, 0.62, milk + (streak - 0.5) * 0.25);                           // where the milk thins
    float veil = smoothstep(0.34, 0.66, seaRough(q * 1.5 + bend * 3.0 + vec2(t * 0.010, 3.0)));         // threads of milk that drift over the bed
    float seen = max(window * mix(0.94, 0.66, veil), smoothstep(0.0, 0.8, shore));
    c = mix(c, bed, seen);

    float a = mix(0.93, 1.0, seen);
    outColor = vec4(c * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), a * vColor.a * uMaterial._Color.a);
}
