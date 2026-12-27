A method that names a Unity member the running engine lacks (RimWorld 1.7's UnityStubs: Profiler.GetAllocatedMemoryForGraphicsDriver) does not compile at all: Mono throws MissingMethodException at its CALLER when it first runs, so a try/catch inside that method never runs. Guard such a call in its own [MethodImpl(NoInlining)] wrapper called inside a try, or compile against the newer engine (JAWA_RW17) so the compiler refuses it. Measured 2026-12-04 on Steve1: 5 such refs in the 1.6-built companion.

Seen again 2026-12-27: Bounds.Expand(Vector3) and Mesh.SetVertices(Vector3[],int,int,MeshUpdateFlags) are missing too, and every overhead wire of GimmeSomeSlack vanished in the game while all offline tests were green. Compare a mod DLL with 1.7 offline before a live load: src/RimMandrake/GimmeSomeSlack/selftest_gss_one_seven_members.py (gameversiondiff).
item: RIMMANDRAKE_OPEN_JAWABENCH_TEST_TOOLS_ON_ONE_SEVEN_SAVES
home: skills/rimbridge-companion/SKILL.md
