A flying flip-book shows frame 1 for one tick and the last frame for 3*ticksPerFrame-1 ticks (AnimationWorker_Keyframes.GetKeyframeForTick, 1.6 and 1.7 source): a pose that is only in frame 1 is never seen, so frame 1 is a copy of the last frame. A side view needs a pose where the near wing crosses the body, or a blind judge reads a jump from below to above.
item: NONE
home: skills/rimworld-sprite-facings/references/flying-creatures.md
