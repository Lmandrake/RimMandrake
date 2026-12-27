A drawing that reads Ignition's WindAt every frame lurches: Ignition renews the wind only every 15 ticks (WindStepTicks) on 4x vanilla's scale through a gust and lull envelope of about 1 and 3 s, and a lull gives a calm sample. Follow the wind through a low-pass on vanilla's scale (GimmeSomeSlack AerialMath.FollowIgnitionWind), and test the drawn thing frame by frame (SpanSwayFrameChecks, jawa/frame_burst): a check that reads one instant passes a span that jumps 0.66 cells between frames.
distinct: that lesson is about checks under Ignition calm; this one is the drawing fault: per-frame reads of a 15-tick stepped wind lurch, and one-instant checks miss it

Read the look at every word of Ignition's scale too: GimmeSomeSlack clamped the wind at vanilla 2.5 while a gale of 18 reads 4.5, so nothing grew past a storm. A wind dialled by Ignition's debug action is forced and carries no gust envelope; a look that needs gusts makes its own.
home: skills/rimworld-modding/SKILL.md
