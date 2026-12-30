// Silent lightning inside a bank of cloud, for RM_WorldFxStorm (over the Abyss) and RM_WorldFxClouds (the Stormwall).
// q = place in tile widths; bend = a small noise that tears the light; cloud = thickness of the cloud here, 0 to 1; chance = share of the
// cells that flash in one turn of their clock; round_ = cells after which q.x closes on itself, or 0.
vec3 fxLightning(vec2 q, vec2 bend, float cloud, float t, float chance, float round_)
{
    vec3 light = vec3(0.0);
    vec2 c = q / 5.5, i = floor(c), f = fract(c);
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
        {
            vec2 g = vec2(x, y), cell = i + g;
            if (round_ > 0.0) cell.x = mod(cell.x, round_);
            float h = seaHash(cell + 3.0), slow = 9.0 + 14.0 * h, clock = t / slow + h * 47.0, turn = floor(clock);
            if (seaHash(cell + turn * 5.1) > chance) continue;
            float age = fract(clock) * slow;                                                              // seconds since this flash began
            if (age > 1.5) continue;
            float beat = exp(-age * 5.0) * smoothstep(0.0, 0.07, age) + 0.75 * exp(-max(age - 0.32, 0.0) * 4.0) * smoothstep(0.30, 0.38, age);
            vec2 at = (f - g - 0.2 - 0.6 * seaHash2(cell + turn * 2.3)) * 5.5;
            float r = length(at + bend * 2.5);
            float shape = (exp(-r * r * 0.25) * 0.6 + exp(-r * r * 1.6) * 0.8) * (0.10 + 1.25 * smoothstep(0.34, 0.72, cloud));
            light += mix(vec3(0.60, 0.70, 1.0), vec3(0.86, 0.82, 1.0), h) * shape * beat;
        }
    return light;
}
