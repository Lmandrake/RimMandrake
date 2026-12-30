#version 450
#include "RM_WorldSettle.glsl"

// A town from straight above: its shadow, its houses, by day sparks of sun, in the dark lit windows, and thin smoke that the wind takes to
// the upper right. xy = tile widths from the middle of the town, z = 1 on land; vWind.x = a number of the town.
// _Lamps: red = windows, green = their glow on the ground, blue = where the sun sparks.
layout(set = 2, binding = 1) uniform sampler2D _MainTex;
layout(set = 2, binding = 2) uniform sampler2D _Lamps;

vec2 at(vec2 q)
{
    return vec2(q.x + 0.5, 0.5 - q.y);
}

float inside(vec2 q)
{
    return step(max(abs(q.x), abs(q.y)), 0.5);
}

float smoke(vec2 q, vec4 chimney, float k, float time)
{
    if (chimney.w < 0.5) return 0.0;
    vec2 p = q - vec2(chimney.x - 0.5, 0.5 - chimney.y);                                              // y runs up here and down in the picture
    float t = p.x * 0.86 + p.y * 0.50, u = p.x * 0.50 - p.y * 0.86;
    if (t <= 0.0 || t > 0.95) return 0.0;
    float run = time * 0.035 + k * 7.0 + vWind.x * 40.0;
    u += (seaRough(vec2(t * 5.0 - run, k)) - 0.5) * 0.16 * t + 0.03 * sin(t * 9.0 - run * 2.0 + k) * t;
    float wide = 0.009 + 0.085 * pow(t, 1.1), last = 0.92 - 0.12 * k;
    float thin = seaFbm(vec2((t - 0.0) * 9.0 - run * 1.8, u / wide * 0.9 + k * 5.0));
    return exp(-u * u / (wide * wide)) * smoothstep(0.0, 0.03, t) * pow(clamp(1.0 - t / last, 0.0, 1.0), 1.25) * (0.45 + 0.9 * thin);
}

void main()
{
    vec2 q = vPlace.xy / uMaterial._Town.x;
    float show = uMaterial._Show.x, night = settleNight(), time = uMaterial._Show.y;
    vec2 uv = at(q), dx = dFdx(uv), dy = dFdy(uv);
    float px = max(length(dx), length(dy));
    vec4 t = textureGrad(_MainTex, uv, dx, dy) * vec4(1.0, 1.0, 1.0, inside(q));

    vec4 land = settleLand();
    vec3 c = t.rgb;
    float l = lookLum(c), own = max(lookLum(land.rgb), 0.02);
    c = mix(c, l / own * land.rgb, uMaterial._Land.y * (1.0 + 1.6 * night) * land.w);                 // the town takes some of the colour of its land
    c = (c - 0.32) * 1.10 + 0.33;                                                                     // a small picture loses its edges
    c = max(c, 0.0) * uMaterial._Town.z * settleSun() * mix(1.0, 0.86, night) * uMaterial._Color.rgb;

    // the shadow: a soft one all round that sets the town on its ground, and one to the lower right, away from the light
    vec2 off = vec2(-0.016, 0.020), far = vec2(-0.036, 0.045);
    float soft = textureGrad(_MainTex, uv, dx * 0.0 + vec2(0.07, 0.0), vec2(0.0, 0.07)).a * (1.0 - smoothstep(0.40, 0.62, length(q)));
    float hard = textureGrad(_MainTex, at(q + off), dx + vec2(0.008, 0.0), dy + vec2(0.0, 0.008)).a * inside(q + off);
    hard = max(hard, 0.72 * textureGrad(_MainTex, at(q + far), dx + vec2(0.022, 0.0), dy + vec2(0.0, 0.022)).a * inside(q + far));
    float shade = 1.0 - (1.0 - 0.42 * soft) * (1.0 - 0.55 * hard);

    float a = t.a + (1.0 - t.a) * shade;
    vec3 light = c * t.a;

    // the windows. Far away they are smaller than a pixel: the glow carries them.
    vec3 lamps = textureGrad(_Lamps, uv, dx, dy).rgb * inside(q);
    float flick = 0.90 + 0.10 * seaNoise(vec2(time * 1.7, floor(uv.x * 24.0) + floor(uv.y * 24.0) * 31.0 + vWind.x * 99.0));
    vec3 warm = uMaterial._Light.rgb;
    float lit = night * uMaterial._Show.z;
    light += lit * flick * (warm * lamps.g * 0.80 + (warm * 0.35 + 0.62) * lamps.r) + lit * warm * 0.22 * exp(-dot(q, q) / 0.16);
    float day = 1.0 - night, spark = 0.75 + 0.25 * sin(time * 0.6 + uv.x * 60.0 + uv.y * 35.0);
    light += day * (vec3(1.0, 0.95, 0.86) * lamps.b * 0.50 * spark + warm * lamps.g * uMaterial._Light.w * flick);

    float s = 0.0, grey = 0.0;
    s = smoke(q, uMaterial._Smoke0, 0.0, time); grey = uMaterial._Smoke0.z;
    s = 1.0 - (1.0 - s) * (1.0 - smoke(q, uMaterial._Smoke1, 1.0, time)) * (1.0 - smoke(q, uMaterial._Smoke2, 2.0, time));
    s *= 0.62 * mix(1.0, 0.45, night);
    vec3 fume = vec3(grey) * settleSun() * mix(1.0, 0.55, night) + lit * warm * 0.05;
    light = mix(light, fume, s);
    a = mix(a, 1.0, s);

    show *= smoothstep(0.35, 0.60, vPlace.z + inside(q));                                             // smoke may drift over the sea; the light round a town does not end in a line
    show *= 1.0 - smoothstep(1.15, 1.35, length(q));
    outColor = vec4(light, a) * show;
}
