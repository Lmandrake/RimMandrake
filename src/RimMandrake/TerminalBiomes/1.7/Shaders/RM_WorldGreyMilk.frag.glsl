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

// The Grey Sea: water so full of salt that it is milk. Banks of white hang in it; between them the water clears a little and the
// crystals on its bed show through; along the shore the salt lies as a cracked white crust. It is nearly still.
const vec3 MilkLit  = vec3(0.735, 0.780, 0.772);
const vec3 MilkDim  = vec3(0.535, 0.612, 0.628);
const vec3 Clear    = vec3(0.435, 0.535, 0.560);
const vec3 Crust    = vec3(0.855, 0.855, 0.830);

vec3 saltTint(float h)      // the four salts: mostly white, some pink, violet and amber
{
    if (h < 0.55) return vec3(0.93, 0.95, 0.95);
    if (h < 0.72) return vec3(0.93, 0.70, 0.76);
    if (h < 0.87) return vec3(0.73, 0.67, 0.92);
    return vec3(0.94, 0.80, 0.52);
}

// Groups of blunt six-sided crystals. rgb = colour, a = a crystal lies here.
vec4 crystals(vec2 p, float density, float soft)
{
    vec2 cell = floor(p), f = fract(p);
    vec4 best = vec4(0.0);
    float top = -1.0;
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y), id = cell + g;
            float h = seaHash(id + 11.3);
            vec2 o = f - g - 0.5 - (seaHash2(id) - 0.5) * 0.6;
            if (abs(o.x) > 0.62 || o.y < -0.35 || o.y > 0.50) continue;       // no crystal of this group reaches here
            if (h > density * smoothstep(0.20, 0.48, seaNoise(id * 0.37 + 2.0))) continue;                  // they grow in fields, with bare bed between
            vec3 tint = saltTint(seaHash(id + 71.9));
            float turn = (seaHash(id + 29.1) - 0.5) * 0.7, grow = 0.55 + 0.55 * seaHash(id + 43.0);
            for (int i = 0; i < 6; i++)
            {
                vec2 r = seaHash2(id * 3.1 + float(i) * 7.7);
                if (r.x < 0.22 && i != 2) continue;                                       // no two groups have the same outline
                float lean = (float(i) - 2.5) * 0.40 + (r.x - 0.5) * 0.35 + turn;       // they stand up from one root, as the hills of the globe do
                float an = 1.5708 + lean;
                vec2 ax = vec2(cos(an), sin(an));
                vec2 foot = o + vec2(lean * 0.10, 0.22 + 0.05 * r.y);
                float along = dot(foot, ax), across = dot(foot, vec2(-ax.y, ax.x));
                float len = (0.20 + 0.42 * r.y) * (1.0 - 0.34 * abs(lean)) * grow, wide = (0.055 + 0.065 * r.x) * grow;
                float room = wide * clamp((len - along) / (wide * 1.7), 0.0, 1.0);
                float in1 = smoothstep(0.0, soft, room - abs(across)) * smoothstep(0.0, soft, along + 0.02);
                float z = 1.0 - len;                                                      // the short ones stand in front
                if (in1 > 0.02 && z > top)
                {
                    top = z;
                    float side = across / max(wide, 1e-3);
                    float face = side > 0.28 ? 1.02 : (side > -0.42 ? 0.86 : 0.64);
                    if (len - along < wide * 1.7) face = min(face * 1.13, 1.08);
                    best = vec4(tint * face, max(best.a, in1 * smoothstep(-0.15, 0.45, along / len)));     // the root is deep: the milk hides it
                }
            }
        }
    return best;
}

void main()
{
    float t = uMaterial._RMTime;
    vec2 q = vUv;
    float px = length(fwidth(q));
    float shore = 1.0 - smoothstep(0.0, 0.19, vColor.r + (seaRough(q * 1.9) - 0.5) * 0.24 + (seaRough(q * 6.0) - 0.5) * 0.07);

    vec2 slow = q * 0.27 + vec2(t * 0.0030, -t * 0.0022);
    vec2 bend = vec2(seaRough(slow * 1.7), seaRough(slow * 1.7 + 19.0)) - 0.5;
    float milk = seaFbm(slow + bend * 1.7);
    float streak = seaFbm(vec2(q.x * 0.55, q.y * 1.3) + bend * 5.0);
    vec3 c = mix(MilkDim, MilkLit, smoothstep(0.30, 0.68, milk * 0.72 + streak * 0.28));

    float window = (1.0 - smoothstep(0.30, 0.54, milk + (streak - 0.5) * 0.25)) * (1.0 - shore);        // where the milk thins
    c = mix(c, Clear, window * 0.70);

    // the crystals of the bed: large groups that read from far away, and small ones between them near the ground
    float s2 = 1.0 - smoothstep(0.020, 0.055, px);
    vec4 k1 = crystals(q * 0.66 + 4.0, 0.95, 0.018 + px * 0.5);
    vec4 k2 = s2 <= 0.0 ? vec4(0.0) : crystals(q * 1.40 + 8.0, 0.92, 0.022 + px * 1.2);
    float veil = smoothstep(0.30, 0.62, seaRough(q * 1.5 + bend * 3.0 + vec2(t * 0.010, 3.0)));       // threads of milk that drift over them
    float seen = mix(0.50, 1.00, window) * mix(1.0, 0.55, veil);
    seen = mix(seen, 0.62, shore);
    k1.rgb = mix(k1.rgb, Clear * 1.35, 0.12); k2.rgb = mix(k2.rgb, Clear * 1.35, 0.20);                // water lies over them
    c = mix(c, k2.rgb, k2.a * (1.0 - k1.a) * seen * 0.90 * s2);
    c = mix(c, k1.rgb, k1.a * seen);

    // the crust of the shore, in cracked plates
    if (shore > 0.35)
    {
    vec2 sp = q * 4.3 + (vec2(seaNoise(q * 5.0), seaNoise(q * 5.0 + 31.0)) - 0.5) * 0.55, si = floor(sp), sf = fract(sp);
    float f1 = 9.0, f2 = 9.0, tone = 0.0;
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y);
            float d = length(g + 0.15 + 0.7 * seaHash2(si + g) - sf);
            if (d < f1) { f2 = f1; f1 = d; tone = seaHash(si + g + 5.0); }
            else if (d < f2) f2 = d;
        }
    float plate = smoothstep(0.02, 0.10 + px * 2.0, f2 - f1);
    vec3 crust = Crust * (0.93 + 0.09 * tone) * mix(mix(0.86, 1.0, smoothstep(0.02, 0.05, px)), 1.0, plate);
    c = mix(c, crust, smoothstep(0.35, 0.75, shore) * 0.88);
    }

    float a = mix(0.93, 0.80, window);
    outColor = vec4(c * uMaterial._Color.rgb * seaSunLight(normalize(vWorldPos), uFragment.SunDir.xyz), a * vColor.a * uMaterial._Color.a);
}
