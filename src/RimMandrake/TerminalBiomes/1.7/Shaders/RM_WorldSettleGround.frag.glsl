#version 450
#include "RM_WorldSettle.glsl"

// The ground that a people changed round its town. It keeps some of the colour of the land that it was made from, and lets a little of the
// true ground through. Rivers and roads are drawn later, over it. xy = tile widths from the middle of the town, z = 1 on land.
layout(set = 2, binding = 1) uniform sampler2D _MainTex;

void main()
{
    vec2 q = vPlace.xy / uMaterial._Town.y;
    vec4 t = texture(_MainTex, vec2(q.x + 0.5, 0.5 - q.y));
    float a = t.a * step(max(abs(q.x), abs(q.y)), 0.5) * settleDry() * uMaterial._Show.x * 0.94;
    vec4 land = settleLand();
    vec3 c = t.rgb;
    float l = lookLum(c), own = lookLum(land.rgb);
    c = mix(c, l / max(own, 0.02) * land.rgb, uMaterial._Land.x * land.w);
    a *= mix(1.0 - uMaterial._Land.x, 1.0, land.w * 0.85);
    c *= mix(1.0, clamp(pow(own * uMaterial._Town.w / 0.42, 0.6), 0.6, 1.5), land.w);                 // trodden land is about as light as the land round it
    outColor = vec4(c * settleSun() * uMaterial._Color.rgb * a, a);
}
