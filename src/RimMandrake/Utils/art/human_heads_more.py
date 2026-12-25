"""The second human set for human_heads.py: more invented people, hair, beards and paint. Data only; ~/hansolo/concepts/Faces/HUMAN_ART.md
says what each group is for. Drawn on his go-ahead of 2026-12-25 ("Facial animation"); in no mod until he says how painted people enter the game."""

HEADS = {
    "man_guard": dict(gender="Male", text=(
        "The head of a thick-set man of about forty: a wide, round skull, a short broad nose with wide nostrils, full lips, a rounded heavy chin, "
        "small calm eyes under straight thick brows, one old scar through the left eyebrow.")),
    "man_youth": dict(gender="Male", text=(
        "The head of a young man of about nineteen: a long oval face, smooth skin, a narrow straight nose, a slightly pointed chin, large open "
        "eyes, soft arched brows, slim cheeks.")),
    "man_trader": dict(gender="Male", text=(
        "The head of a man of about fifty: a high forehead, a large, high-bridged, curved nose, deep-set eyes with heavy bags below them, full "
        "lower lip, soft jowls, two deep lines from the nose to the mouth.")),
    "man_herder": dict(gender="Male", text=(
        "The head of a lean man of about thirty: high, wide cheekbones, eyes with a smooth fold on the upper lid, a low flat nose bridge, a wide "
        "firm mouth, a square chin, skin burnt and creased by the wind.")),
    "woman_scout": dict(gender="Female", text=(
        "The head of a lean, hardy woman of about thirty: a long face with strong straight cheekbones, a narrow nose with a small bump, thin firm "
        "lips, a clear-cut jaw, level brows, a few sun lines beside the eyes.")),
    "woman_elder": dict(gender="Female", text=(
        "The head of an old woman of about seventy-five: a small round skull, soft folded cheeks, a wide wrinkled mouth, a broad nose, heavy "
        "eyelids over bright eyes, many fine lines across the forehead and round the lips.")),
    "woman_weaver": dict(gender="Female", text=(
        "The head of a woman of about thirty-five: a broad, heart-shaped face, a wide nose with a rounded tip, very full lips, large eyes with "
        "heavy lids, high round cheekbones, a small firm chin.")),
    "woman_pilot": dict(gender="Female", text=(
        "The head of a woman of about forty-five: a rectangular face, eyes with a smooth fold on the upper lid, a straight nose of middle width, a "
        "wide closed mouth, a strong chin with a faint cleft, slightly hollow cheeks.")),
    "man_heavyjaw": dict(gender="Male", text=(
        "The head of a powerful man of about forty with a massive, very wide, square jaw, broader than his skull, a deep cleft chin, a thick "
        "brow ridge, small eyes, a broken flat nose and a wide straight mouth.")),
    "woman_heavyjaw": dict(gender="Female", text=(
        "The head of a powerful woman of about thirty-five with a very wide, square, heavy jaw, a broad chin, strong cheekbones, a "
        "straight brow, a short broad nose and full firm lips.")),
    "gaunt": dict(gender="Male", text=(
        "The head of a starved-looking adult of no clear sex: a narrow skull with the bone showing under thin skin, deep hollow cheeks and temples, "
        "sunken eyes with dark rings, sharp cheekbones, a thin nose, thin dry lips.")),
}

HAIR = {
    "hair_buzz": dict(base="man_drifter", text=dict(all="hair shaved to a very short, even stubble over the whole scalp, with a clean hairline.")),
    "hair_curls": dict(base="woman_young", text=dict(all="short, dense, round curls all over the head, springy and even, covering the tops of the ears.")),
    "hair_locs": dict(base="man_drifter", text=dict(
        all="thick rope-like locs combed back from the forehead, about ten big strands, covering the ears and ending just below the jaw line.")),
    "hair_undercut": dict(base="woman_young", text=dict(
        south="the sides shaved to stubble, the long top hair combed over to the left side of the picture down to the cheekbone.",
        east="the side and the back shaved to stubble below a clear line that runs from the temple to the back of the crown, the long top hair above that line combed smooth.",
        north="the sides and the nape shaved to stubble below a clear line round the head, the long top hair above it combed to one side.")),
    "hair_ponytail": dict(base="woman_young", text=dict(
        south="hair combed smooth and tight back from the whole hairline; the tail behind the head is not seen from here.",
        east="hair combed smooth and tight to the back of the head, tied there with a plain cord at the height of the eyes into one thick tail "
             "that hangs down behind the neck to just below the jaw line.",
        north="hair combed smooth and tight from every side, tied with a plain cord in the middle of the back of the head into one thick tail that hangs straight down to just "
              "below the jaw line.")),
    "hair_braid_back": dict(base="woman_young", text=dict(
        south="hair with a centre parting, combed smooth to both sides and behind the ears; the braid behind is not seen from here.",
        east="hair combed smooth back over the ear into one thick braid that starts low at the nape and hangs down to just below the jaw line.",
        north="hair combed smooth from a centre parting into one thick braid that starts at the nape and hangs straight down to just below the jaw line.")),
    "hair_shag": dict(base="man_drifter", text=dict(
        all="unkempt, thick, uneven hair of middle length, falling in rough pointed locks over the forehead and the ears, ending at the nape.")),
    "hair_receding": dict(base="man_drifter", text=dict(
        south="an older man's thin hair: the top of the head bald and bare, short hair only at both sides above the ears.",
        east="an older man's thin hair: the top of the head bald and bare, short hair in a band from the temple above the ear to the back.",
        north="an older man's thin hair: the crown bald and bare, short hair in a band round the back of the head from ear to ear.")),
    "hair_crest": dict(base="man_drifter", text=dict(
        south="a short, stiff, upright crest of hair along the middle of the skull, a hand's breadth wide at most, the sides shaved bare.",
        east="a short, stiff, upright crest of hair that runs along the middle line of the skull from the forehead over the crown to the nape, the side shaved bare.",
        north="a short, stiff, upright crest of hair that runs down the middle of the back of the head from the crown to the nape, the sides shaved bare.")),
    "hair_bun_low": dict(base="woman_young", text=dict(
        south="hair with a side parting, combed smooth and flat over the tops of the ears; the knot behind is not seen from here.",
        east="hair combed smooth and flat over the top of the ear into one round knot low at the nape.",
        north="hair combed smooth and flat from every side into one round knot low at the nape.")),
    "hair_long_straight": dict(base="woman_young", text=dict(
        all="long, heavy, straight hair with a middle parting, tucked behind the ears, falling behind the shoulders to just below the jaw line, smooth and even.")),
    "hair_cornrows": dict(base="woman_young", text=dict(
        all="hair braided tight to the skull in about eight broad, even rows that run from the hairline straight back to the nape, with clear bare partings between the rows.")),
}

BEARD = {
    "beard_stubble": dict(base="man_drifter", soft=3, text=dict(all="a short, even stubble of three days on the jaw, the chin, the upper lip and the throat line.")),
    "beard_boxed": dict(base="man_drifter", text=dict(all="a short, dense, neatly edged beard joined to a moustache, clean lines on the cheek, ending exactly at the chin.")),
    "beard_long": dict(base="man_drifter", text=dict(all="a long, heavy, uncombed beard with a moustache, from ear to ear, that hangs down about half a head below the chin and narrows to a blunt end.")),
    "beard_goatee": dict(base="man_drifter", text=dict(all="a short pointed beard on the chin only, joined by thin lines to a small moustache; the cheeks shaved clean.")),
    "beard_chin_curtain": dict(base="man_drifter", text=dict(all="a thick beard along the edge of the jaw from ear to ear and under the chin, without a moustache; the cheeks and the upper lip shaved clean.")),
    "beard_braided": dict(base="man_drifter", text=dict(
        south="a full beard with a moustache, gathered below the chin into one thick braid tied with a plain cord, that hangs a third of a head below the chin.",
        east="a full beard with a moustache, gathered below the chin into one thick braid tied with a plain cord, that hangs straight down from the chin a third of a head below it.")),
    "sideburns": dict(base="man_drifter", text=dict(all="only broad, thick side whiskers that run from in front of the ear down the cheek to the corner of the jaw; the chin and the upper lip bare.")),
    "stache_curled": dict(base="man_drifter", text=dict(
        south="only a full moustache with both ends waxed and curled up; the chin and the cheeks bare.",
        east="only the near half of a full moustache, its waxed end curled up on the cheek; the chin and the cheeks bare.")),
}

MAKEUP = {
    "makeup_dust_veil": dict(base="woman_young", soft=6, text=dict(all="a veil of pale powder that covers the face from just below the eyes down over the nose, the cheeks, the mouth and the chin, with a soft upper edge.")),
    "makeup_oil_thumb": dict(base="man_drifter", soft=2, text=dict(
        south="a single smeared thumb mark of oil on the cheekbone at the right side of the picture, as long as an eye is wide, and nothing else.",
        east="a single smeared thumb mark of oil on the cheekbone, as long as an eye is wide, and nothing else.")),
    "makeup_court_lids": dict(base="woman_young", soft=3, text=dict(
        south="broad painted eyelids: a wide wing of pigment over each eye, from beside the nose out to the temple, rising to a point.",
        east="a broad painted eyelid: a wide wing of pigment over the eye, from beside the nose out to the temple, rising to a point.")),
    "makeup_court_lips": dict(base="woman_young", soft=1.5, text=dict(all="evenly painted full lips and one round dot in the middle below the lower lip, and nothing else.")),
    "makeup_debt_mark": dict(base="man_drifter", soft=1, text=dict(
        south="one small mark on the cheekbone at the right side of the picture: a ring with one short bar across it, as wide as an eye, and nothing else.",
        east="one small mark on the cheekbone: a ring with one short bar across it, as wide as an eye, and nothing else.")),
    "makeup_rank_bars": dict(base="man_drifter", soft=1, text=dict(
        south="three short, parallel, level bars, one under the other, on the cheek under the eye at the right side of the picture, and nothing else.",
        east="three short, parallel, level bars, one under the other, on the cheek under the eye, and nothing else.")),
    "makeup_field_paint": dict(base="man_drifter", soft=4, text=dict(all="soldier's field paint: two broad, rough, diagonal smears across the whole face from the forehead to the jaw, with bare skin between them.")),
    "makeup_kill_tally": dict(base="man_drifter", soft=1, text=dict(all="a row of six short upright strokes along the edge of the jaw, evenly spaced, and nothing else.")),
    "makeup_mourning_ash": dict(base="woman_young", soft=8, text=dict(all="grey ash rubbed on the forehead and down over both eyelids to just under the eyes, thick at the hairline and thin at its lower edge.")),
    "makeup_feast_dots": dict(base="woman_young", soft=1, text=dict(all="one row of seven round dots, evenly spaced, that follows the line of the brows just above them, and nothing else.")),
}
