{
  "schema": "rm-art-eval/gpt@v1",
  "subject": "RSW_Gullipud__Gullipud_Swimming_n",
  "image_seen": "Images 1–4 show an orange, wrinkled amphibian in front, right profile and rear views; image 5 compares its size with a human and rat; images 6–7 show sibling sprites and canon illustrations.",
  "concerns": [
    {
      "id": "K1",
      "answer": "confirmed",
      "evidence": "In facings.png, south has a visibly shallower body than north despite their similar widths and splayed limbs. Its dorsal mass is flattened above the face, while north has a substantially deeper back. This supports the reported height spread as a volume inconsistency."
    },
    {
      "id": "K2",
      "answer": "confirmed",
      "evidence": "South shows a substantial transverse red band across both shoulders joining the central stripe into a T. East and north show a longitudinal dorsal stripe without that shoulder band. The spine claims are less conclusive: east does show a hooked spine on its near rear flank, and front-view overlap could explain the apparently central spine."
    }
  ],
  "findings": [
    {
      "code": "F_SIZE_JUMP",
      "where": "facings.png / south.png versus north.png",
      "seen": "South's body is visibly compressed vertically relative to north at a similar horizontal width, consistent with the measured 26% height spread.",
      "quote": "Same size on every facing",
      "confidence": 0.83,
      "model_severity": "polish",
      "fix": "Give south the same bulky body volume as north while preserving its front-facing anatomy."
    },
    {
      "code": "F_INCONSISTENT",
      "where": "south.png / shoulder markings compared with east.png and north.png",
      "seen": "A broad transverse red shoulder stripe appears only in south, creating a T-shaped marking absent from the other facings.",
      "quote": "facings disagree on anatomy/palette, or a structure does not turn with the body",
      "confidence": 0.96,
      "model_severity": "blocking",
      "fix": "Show one consistent longitudinal dark-red dorsal stripe across all facings, with orange shoulder skin matching east and north."
    }
  ],
  "verdict": "regen"
}