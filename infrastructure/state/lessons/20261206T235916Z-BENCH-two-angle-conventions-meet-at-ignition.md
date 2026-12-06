Two angle conventions meet at the Ignition handoff: Ignition's WindSample.BearingDegrees is 0 = +x, counter-clockwise (Vx = cos, Vy = sin), while Pyrelands' RM_BurnKernel.FrontLine/AcrossWind read 0 = +z, clockwise. Passing one to the other silently rotates by 90 - b (a front lay ALONG the wind at bearing 0). Hand a kernel the wind VECTOR (Vx, Vy), never a bearing, and test the caller's own expression, not the kernel alone.
item: RIMMANDRAKE_JUDGE_PYRELANDS_BLIND_CYCLE_ONE_TESTS_RUN_TWO
home: skills/rimworld-modding/references/project-engine-facts.md
