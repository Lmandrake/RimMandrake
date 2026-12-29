# Align Gaanok inspect text with its shipped slow predator behaviour

The current loaded description says a Gaanok never attacks and pace-matches a caravan until a victim collapses. Its race uses ordinary predator AI and slow movement. A player reading the inspect pane can receive false advice about the danger.

## refs

file: src/RimMandrake/Stillsand/Defs/ThingDefs_Races/RM_Stillsand_Fillout.xml
file: old-designs:design/concepts/Stillsand/scenes.json
file: old-designs:design/concepts/Stillsand/coverage_verdict.json

## scope

Align the player-facing description with the existing slow predator behaviour, keeping the animal's established appearance and name. The resident_ecology scene supplies the inspect-text check and normal hunt trace.

## verify

Acceptance test: Read the loaded Gaanok inspect description in resident_ecology and observe a normal successful predator hunt in its eligible lane. The current description fails against the attack trace. The corrected description passes when it describes the shipped slow predator and its claims agree with that trace. Replay the saved legacy wording through the same comparison to confirm it still rejects. An invalid hunt opportunity yields an unmeasured reading.
