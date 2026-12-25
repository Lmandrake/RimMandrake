// How far the wind moves a point inside a printed plant quad. PlantWindSway.vert moves the four corners of the quad, each by its
// own place, and the rasterizer spreads that over the quad's two triangles; a vertex inside the quad must take the same spread,
// not a sway of its own (CrownsOverFogKernel.CornerWeights). quad: x0, x1, z0, z1. wind: corner weight * wind, BL, TL, TR, BR.
vec3 plantSway(float swayHead, vec4 quad, vec4 wind)
{
    const float Freq = 0.15;
    const float Amp = 0.1;
    float head = swayHead * Freq;
    float west = sin(head + quad.x * 4.0), east = sin(head + quad.y * 4.0);
    float south = sin(head + quad.z * 4.0), north = sin(head + quad.w * 4.0);
    return Amp * vec3(west * (wind.x + wind.y) + east * (wind.z + wind.w), 0.0, south * (wind.x + wind.w) + north * (wind.y + wind.z));
}
