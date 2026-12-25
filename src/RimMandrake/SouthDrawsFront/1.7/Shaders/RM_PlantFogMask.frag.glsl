#version 450

layout(location = 1) in vec2 vUv;

layout(location = 0) out vec4 outColor;

layout(set = 2, binding = 0) uniform MaterialUniforms
{
    vec4 _Color;      // @color @default = vec4(1.0, 1.0, 1.0, 1.0) (unused, kept for layout)
    vec4 _MainTex_ST; // @default = vec4(0.0, 0.0, 1.0, 1.0)
    float _SwayHead;  // @default = 0.0 (consumed by RM_PlantPart.vert, kept for layout)
} uMaterial;

layout(set = 2, binding = 1) uniform sampler2D _MainTex;

void main()
{
    // CutoutPlant draws from 0.35 up and blends by alpha: the faint outer pixels of a leaf let the ground through. Over fog that
    // ground is unexplored, so the fog keeps every pixel that is more ground than leaf.
    if (texture(_MainTex, vUv * uMaterial._MainTex_ST.zw + uMaterial._MainTex_ST.xy).a < 0.6)
        discard;
    outColor = vec4(0.0);
}
