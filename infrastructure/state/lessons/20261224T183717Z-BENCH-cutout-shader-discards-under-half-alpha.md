RimWorld 1.7's Cutout shader discards every texture pixel under half alpha (Data/Core/Shaders/Map/Cutout.frag.glsl: if (color.a < 0.5) discard) and blends the rest: a soft edge or a shadow drawn at alpha under 128 vanishes in game unless the def says <shaderType>Transparent</shaderType>. The 1.7 shaders are plain GLSL in Data/Core/Shaders, so read them instead of guessing. Compose previews with the same rule.
item: NONE
home: skills/generating-rimworld-sprites
