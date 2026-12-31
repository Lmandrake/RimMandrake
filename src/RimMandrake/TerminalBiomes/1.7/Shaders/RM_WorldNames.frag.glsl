#version 450

// A letter of a name of the world map. RM_WorldNames.cs fills the channels.
layout(location = 0) in vec4 vColor;     // rgb = the ink; a = the strength of this letter
layout(location = 1) in vec4 vPlace;     // xy = place on the sheet of letters
layout(location = 2) in vec4 vMore;      // rgb = the colour of the glow round the letter; a = its strength
layout(location = 3) in vec3 vWorldPos;

layout(location = 0) out vec4 outColor;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;    // @color @default = vec4(1.0, 1.0, 1.0, 1.0)
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _MainTex;

void main()
{
    // Only the alpha of the sheet counts: up to one half it is the glow round a letter, from one half up it is the letter.
    float t = texture(_MainTex, vPlace.xy).a;
    float face = clamp(t * 2.0 - 1.0, 0.0, 1.0);
    float glow = clamp(t * 2.0, 0.0, 1.0);
    glow = glow * glow * vMore.a * (1.0 - face);
    float a = face + glow;
    if (a * vColor.a < 0.004) discard;
    vec3 c = (vColor.rgb * face + vMore.rgb * glow) / max(a, 0.0001);
    outColor = vec4(c * uMaterial._Color.rgb, a * vColor.a * uMaterial._Color.a);
}
