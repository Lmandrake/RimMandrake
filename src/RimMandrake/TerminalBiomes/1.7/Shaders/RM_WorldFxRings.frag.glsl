#version 450
#include "RM_WorldFx.glsl"
#include "RM_WorldFxRings.glsl"

// The rings: what a war left in orbit. Fine bands of dust with gaps, broken clumps, and wreck that tumbles and catches the sun. The sun lights
// them, the shadow of the planet lies across them, and they fade when the camera comes near.
// vPlace.xy = place on the plane of the rings in radii of the planet; vWind.xyz = the way that stands upright on the plane.
void main()
{
    float t = uMaterial._RMTime;
    vec2 p = vPlace.xy;
    mat2 jac = mat2(dFdx(p), dFdy(p));
    float r = length(p), pixel = fxPixel(p), size = length(vWorldPos) / max(r, 1e-3);                      // size = radius of the planet
    vec3 at = vWorldPos / size, sun = -normalize(uFragment.SunDir.xyz + vec3(0.0, 0.0, 1e-9)), eye = fxCamera() / size, see = normalize(at - eye);
    float near = smoothstep(4.6, 8.6, length(eye));                                                       // camera from the middle of the planet, in radii

    // before or behind the globe
    float along = -dot(eye, see), miss = sqrt(max(dot(eye, eye) - along * along, 0.0)), soft = max(fwidth(miss), 1e-4);
    float over = 1.0 - smoothstep(1.0 - soft, 1.0 + soft, miss), before = step(length(at - eye), along);
    float seen = near * mix(1.0, 0.66 * before, over);
    if (seen <= 0.002) { outColor = vec4(0.0); return; }

    // each band turns as one, the inner ones faster
    float turn = atan(p.y, p.x) / 6.2832, band = floor(r * 22.0), rate = 0.0016 * pow(1.5 / r, 1.5) * (0.85 + 0.3 * seaHash(vec2(band, 5.0)));
    float a = fract(turn + t * rate + seaHash(vec2(band, 2.0)));
    float n = 40.0, clump = fxBelt(vec2(r * 46.0, a * n), n), torn = fxBelt(vec2(r * 150.0, a * n * 5.0 + 3.0), n * 5.0);
    float dust = ringDust(r, pixel);
    dust *= mix(1.0, 0.25 + 1.5 * smoothstep(0.30, 0.72, clump) * (0.6 + 0.8 * torn), mix(0.30, 0.85, smoothstep(1.98, 2.10, r)));

    // sunlight: the lit face, the light that comes through to the dark face, and the shadow of the planet
    float day = dot(at, sun), off = length(at - sun * day), up = dot(vWind.xyz, sun), look = -dot(vWind.xyz, see);
    float shadow = day < 0.0 ? smoothstep(0.965, 1.035, off) : 1.0;
    float face = up * look > 0.0 ? 1.0 : 0.62;
    float toward = pow(max(dot(see, sun), 0.0), 6.0) * 0.5;                                               // dust that stands against the sun shines
    float lit = shadow * (face + toward);
    vec3 dustColour = mix(vec3(1.00, 0.89, 0.73), vec3(0.78, 0.82, 0.90), ringNoise(r * 13.0, 40.0));
    dustColour = mix(dustColour, vec3(0.80, 0.50, 0.34), 0.55 * smoothstep(0.55, 0.85, ringNoise(r * 19.0, 71.0)));   // bands of rust
    vec3 cover = dustColour * mix(vec3(0.030, 0.036, 0.050), vec3(1.0), lit);

    // wreck: one hull in some cells of each band
    vec3 light = vec3(0.0);
    float rows = 30.0, row = floor(r * rows), many = floor(6.2832 * (row + 0.5) * 0.62), spin = 0.0016 * pow(1.5 * rows / (row + 0.5), 1.5);
    float place = fract(turn + t * spin + seaHash(vec2(row, 8.0))) * many, cell = floor(place);
    float h = seaHash(vec2(cell, row) + 13.0);
    if (h < 0.05 + 0.26 * smoothstep(0.35, 0.75, clump))
    {
        vec2 o = 0.25 + 0.5 * seaHash2(vec2(cell, row) + 29.0);
        vec2 d = vec2((place - cell - o.x) / 0.62, fract(r * rows) - o.y) / rows, out_ = p / r;           // radii from the hull: along the ring, outward
        vec2 dp = out_ * d.y + vec2(-out_.y, out_.x) * d.x;
        vec2 dots = abs(determinant(jac)) > 1e-12 ? inverse(jac) * dp : dp / max(pixel, 1e-6);            // the same in pixels, so a hull is round from every side
        float body = max(0.0022 * (0.5 + 2.5 * seaHash(vec2(cell, row) + 51.0)) / max(pixel, 1e-6), 0.80), far = length(dots) / body;
        float clock = t / (3.5 + 9.0 * h) + h * 91.0, tumble = pow(0.5 + 0.5 * sin(clock * 6.2832), 14.0);
        float hull = exp(-far * far);
        light = (mix(vec3(1.0, 0.84, 0.62), vec3(0.86, 0.93, 1.0), step(0.10, h)) * (0.30 + 1.9 * tumble) * hull
            + vec3(1.0, 0.92, 0.80) * tumble * exp(-far * 1.1) * 0.40) * shadow * step(1.49, r) * (1.0 - step(2.33, r));
    }
    fxOut(light * seen, cover, clamp(dust * 0.92, 0.0, 1.0) * seen);
}
