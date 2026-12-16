{
  "schema": "rm-art-eval/gpt@v1",
  "subject": "RM_Siezer_n",
  "image_seen": "Six panels show a mottled, broad-jawed swimmer in front, right profile and rear views, plus human scale comparisons and installed sibling references.",
  "concerns": [
    {
      "id": "K1",
      "answer": "confirmed",
      "evidence": "In facings.png, south's head crown sits visibly above east's while their lower jaws and extended front flippers reach similar levels. South's crown-to-jaw depth is also greater. The measured height spread therefore includes a head-size discrepancy, rather than arising entirely from flipper pose or rear-view foreshortening."
    }
  ],
  "findings": [
    {
      "code": "F_SIZE_JUMP",
      "where": "facings.png / south compared with east",
      "seen": "The south head is vertically enlarged relative to the east head, contributing to the flagged 19% height spread.",
      "quote": "Same size on every facing",
      "confidence": 0.83,
      "model_severity": "polish",
      "fix": "Match the south head's anatomical scale and crown-to-jaw depth to the east master while preserving its frontal orientation."
    }
  ],
  "verdict": "regen"
}