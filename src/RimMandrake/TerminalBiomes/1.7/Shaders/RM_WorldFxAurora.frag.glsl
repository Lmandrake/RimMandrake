#version 450
#include "RM_WorldFx.glsl"

// The aurora over the Auroral Umbra: long curtains that fold and wander. Each stands on a sharp bright foot and fades upward in rays.
// A curtain is a line on the ground, drawn as it leans over the land, foot first. The Chill, a lake with no waves, holds it once
// more upside down and faint.
const vec2 Lean = vec2(0.20, 0.98);          // the way in which the tops of the curtains lean, on the patch
const vec3 Foot = vec3(0.50, 1.90, 0.98);
const vec3 Mid  = vec3(0.20, 1.45, 1.20);
const vec3 Top  = vec3(1.55, 0.55, 2.40);

// The height of a slowly folding sheet; a curtain hangs wherever it passes a whole number.
float sheet(vec2 p, float t)
{
    vec2 w = vec2(seaNoise(p * 0.085 + vec2(t * 0.010, 3.0)), seaNoise(p * 0.085 + vec2(40.0, -t * 0.012))) - 0.5;
    p += w * 9.0;
    float fold = seaNoise(p * 0.26 + vec2(t * 0.045, -t * 0.020)) - 0.5;
    float ripple = seaNoise(p * 0.75 + vec2(-t * 0.13, t * 0.07)) - 0.5;
    return dot(p, vec2(-0.050, 0.150)) + fold * 0.62 + ripple * 0.10;
}

// The light of one curtain that a place on the ground sees at height h of it. fall = how fast the sheet passes the place on its way up.
vec3 hung(vec2 q, vec2 lean, float tall, float soft, float line, float h, float fall, float t, float px)
{
    float along = dot(q - lean * tall * h, vec2(0.94, -0.34));
    float fine = 1.0 - smoothstep(0.10, 0.45, px);
    float ray = seaNoise(vec2(along * 1.5 + line * 17.0, t * 0.30 + line * 5.0));
    ray = mix(ray, seaNoise(vec2(along * 5.2 + line * 7.0, t * 0.55)), 0.38 * fine);
    float broad = seaNoise(vec2(along * 0.13 + line * 9.0, t * 0.045 + line * 3.0));                 // a curtain is bright here and gone there
    float reach = mix(0.30, 1.05, ray * ray * 1.4);                                                  // some rays stand taller
    float sheer = 0.16 / sqrt(fall * fall + 0.0110) * smoothstep(0.0, 0.13, fall);                                             // where the sheet folds along the view its light piles up
    float foot = smoothstep(0.0, (0.030 + px * 0.14) / max(abs(fall), 0.05) + soft, h);
    float up = exp(-h / reach * 2.3) * foot * (1.0 - smoothstep(0.75, 1.0, h));
    vec3 hue = mix(mix(Foot, Mid, smoothstep(0.05, 0.40, h)), Top, smoothstep(0.28, 0.80, h));
    hue += vec3(0.55, 0.30, 0.42) * exp(-h * 22.0) * smoothstep(0.55, 0.85, ray);                    // the brightest feet burn white and pink
    return hue * up * sheer * smoothstep(0.26, 0.62, broad) * (0.30 + 0.95 * ray);
}

vec3 curtains(vec2 q, vec2 lean, float tall, float soft, float t, float px)
{
    // the sheet at the foot, half way up and at the top; between them it is a parabola, and where that passes a whole number hangs a curtain
    float a = sheet(q, t), b = sheet(q - lean * tall * 0.5, t), c = sheet(q - lean * tall, t);
    float A = 2.0 * (a - 2.0 * b + c), B = 4.0 * b - 3.0 * a - c;
    vec3 sum = vec3(0.0);
    float first = floor(min(a, min(b, c))) + 1.0;
    for (int k = 0; k < 3; k++)
    {
        float line = first + float(k), C = a - line, d = B * B - 4.0 * A * C;
        if (d < 0.0) continue;
        float r = sqrt(d), m = -0.5 * (B + (B < 0.0 ? -r : r));                                      // the two roots without a loss of fine steps
        float h1 = abs(A) > 1e-5 ? m / A : -1.0, h2 = abs(m) > 1e-6 ? C / m : -1.0;
        if (h1 > 0.0 && h1 < 1.0) sum += hung(q, lean, tall, soft, line, h1, r, t, px);
        if (h2 > 0.0 && h2 < 1.0 && abs(h1 - h2) > 1e-4) sum += hung(q, lean, tall, soft, line, h2, r, t, px);
    }
    return sum;
}

void main()
{
    float t = uMaterial._RMTime * 0.62, px = fxPixel(vPlace.xy);
    float edge = smoothstep(-1.5, 3.0, vPlace.w);
    float dark = fxNight();
    if (edge * dark <= 0.002) { outColor = vec4(0.0); return; }
    vec2 q = vPlace.xy;
    vec3 sky = curtains(q, Lean, 5.4, 0.0, t, px);
    vec3 light = sky;
    if (vWind.w > 0.01)                                                                             // the lake holds the curtains upside down
        light += curtains(q + Lean * 1.2, -Lean, 3.4, 0.45, t, px) * vec3(0.55, 0.80, 0.95) * 0.55 * smoothstep(0.25, 0.7, vWind.w);
    float veil = seaRough(q * 0.10 + vec2(t * 0.012, 0.0));
    light += vec3(0.010, 0.050, 0.038) * (0.45 + 0.35 * smoothstep(0.20, 0.85, veil));                              // the dim glow of the whole sky
    fxOut(light * edge * dark * 1.15, vec3(0.0), 0.0);
}
