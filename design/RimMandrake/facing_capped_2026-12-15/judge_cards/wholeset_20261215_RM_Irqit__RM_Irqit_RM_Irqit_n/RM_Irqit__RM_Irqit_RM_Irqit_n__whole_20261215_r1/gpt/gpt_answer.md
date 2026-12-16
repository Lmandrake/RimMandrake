{
  "schema": "rm-art-eval/gpt@v1",
  "subject": "RM_Irqit__RM_Irqit_RM_Irqit_n",
  "image_seen": "Composite shows three tan, skeletal, finned bodies; south shows hollow sockets and splayed paddles; east shows exposed ribs and a right-facing skull; north shows the back and tapered rear; scale shows a small corpse beside a human.",
  "concerns": [
    {
      "id": "K1",
      "answer": "confirmed",
      "evidence": "South and north both show the dorsal fin tips hooked toward screen-left, including the tallest fin above the body. The lateral sweep retains its screen direction when the body reverses, instead of turning with the animal."
    },
    {
      "id": "K2",
      "answer": "unclear",
      "evidence": "The candidate visibly has dry tan tissue, exposed ribs, collapsed paddles and hollow sockets. However, the five attachments contain no installed corpse or living references, so the owner's required reference comparison cannot be completed."
    }
  ],
  "findings": [
    {
      "code": "F_INCONSISTENT",
      "where": "south.png and north.png / dorsal fin tips",
      "seen": "The dorsal fins retain the same screen-left curl in both opposing views, most conspicuously at the tallest fin.",
      "quote": "Every structure (horns, fans, sails, tails) is present and turns with the body in every view",
      "confidence": 0.84,
      "model_severity": "blocking",
      "fix": "Draw the north dorsal fins from the rear of the same anatomy, reversing their lateral sweep relative to the south view while preserving their positions along the spine."
    }
  ],
  "verdict": "regen"
}