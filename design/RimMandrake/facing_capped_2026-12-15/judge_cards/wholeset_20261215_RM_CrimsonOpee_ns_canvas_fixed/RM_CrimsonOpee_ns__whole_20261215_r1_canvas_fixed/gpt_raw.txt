{
  "schema": "rm-art-eval/gpt@v1",
  "subject": "RM_CrimsonOpee_ns",
  "image_seen": "Shared-scale facings and individual front, right-profile and rear sprites of a rust-red armored fish-crustacean with antennae, barnacles and an extended tongue; human/rat scale comparison and separate canon references.",
  "concerns": [
    {
      "id": "K1",
      "answer": "confirmed",
      "evidence": "East shows the tail fin's broad ribbed surface standing vertically behind the body. North shows that surface spread horizontally across the body's width, and south shows a broad fan above the rear carapace. These views give the tail incompatible orientations."
    },
    {
      "id": "K2",
      "answer": "confirmed",
      "evidence": "East has conspicuous narrow, backward-hooked projections along the upper edges of successive back plates. South and north show broad rounded plate arches without corresponding projecting midline tips; the rear view especially exposes a smooth central series of arches."
    }
  ],
  "findings": [
    {
      "code": "F_INCONSISTENT",
      "where": "east.png versus north.png and south.png, tail fan",
      "seen": "The tail fan presents a broad vertical surface in profile and a broad horizontal surface in the front and rear views.",
      "quote": "Every structure (horns, fans, sails, tails) is present and turns with the body in every view",
      "confidence": 0.96,
      "model_severity": "blocking",
      "fix": "Give all three facings the same horizontal crustacean tail fan, with its profile appropriately foreshortened in east."
    },
    {
      "code": "F_INCONSISTENT",
      "where": "east.png versus south.png and north.png, dorsal armor",
      "seen": "The prominent hooked dorsal plate tips in east become rounded transverse arches in both end views.",
      "quote": "facings disagree on anatomy/palette, or a structure does not turn with the body",
      "confidence": 0.82,
      "model_severity": "blocking",
      "fix": "Carry the east view's backward-projecting dorsal plate tips through south and north with consistent placement and visible relief appropriate to each angle."
    }
  ],
  "verdict": "regen"
}