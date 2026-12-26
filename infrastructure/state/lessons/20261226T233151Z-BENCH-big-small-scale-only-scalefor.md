Big and Small scales a person's drawing by a patch on PawnRenderNodeWorker.ScaleFor, so code that sizes something to a Jawa from HumanlikeBodyWidth, BodyGraphic.drawSize or Props.drawData reads a full human: the overlay is drawn 1.7 times too large. Read the body node's Worker.ScaleFor(node, parms) instead; by the formula in src/RimMandrake/Utils/art/bs_render_scale.py a Jawa body is drawn at 0.59 of a human and the head at 0.71 (read in code, not seen in a game).
item: NONE
home: skills/rimworld-modding/references/project-engine-facts.md
