In RimWorld 1.7 Texture2D.Apply() waits until the graphics card is idle: about 13 ms each time in plain play, but only about 1 ms in a timing made while the game is paused, so a paused timing hides the cost. For map data that a shader reads and that changes often, use Shader.SetGlobalFloatArray with a std430 readonly buffer in the shader: 0.08 to 0.1 ms measured for a whole map.
item: RIMMANDRAKE_THIN_WATER_ON_THE_GROUND_LOOKS_LIKE_WATER_NOT
home: skills/rimworld-modding/references/project-engine-facts.md
