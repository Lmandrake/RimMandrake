# Codex review of the fountain (walk of FlowWorks 0.2.0, 2026-12-12)

Asked of GPT through `gpt_consult.py` with walk picture 11. The pick sheet: `D:\ClaudeWork\rimmandrake\showings\flowworks_walk_looks_20261212\flowworks_walk_looks_PICK.html`. The options are built by `src/RimMandrake/FlowWorks/art_source/WalkLooks_20261212/`.

## The question

You are reviewing the look of a fountain in a top-down 2D game (RimWorld; camera orthographic, about 35 degrees above
horizontal; sprites are flat textured quads; 256 px = one map cell; this fountain is 256 x 384 px, 1 x 1.5 cells).
The player usually sees it at 40 to 120 screen pixels per cell, so it is often SMALL.

Image 1 is a screenshot of the running game. The owner of the game judged it with these words:
"Fountains look ridiculous currently. Strange artifacts of permanent sheets of blue art having nothing to do with the
water, the water itself looks like little sprinkles rather than flowing water. And pouring out of the fountain
'triangular flow' looks absurd."
He also wants it to read as a fountain and not as a mass of blue droplets, the jet height must follow the liquid supply
(a gauge of pipe pressure), and the same system must later draw chemfuel, mucus (clumps, splatters) and tar (oozes).

Image 2 shows the textures, left to right: the DRY stone; a painted still picture of it running (he approved this
painted look as art); the basin-surface mask the game tints and lays on the dry stone whenever the fountain is fed.

How it is drawn now: dry stone + tinted basin mask + procedural water: each stream is a chain of short soft-edged
quads along a ballistic arc (14 segments, feathered white band texture, tinted, half transparent), which breaks into
round soft dots ("pieces") after a break age; small ring quads where drops land; the spill over the front notch is one
sheet that tapers to a point at the bottom. Nothing is simulated; each frame is a pure function of time. We can draw any
textured quads or a textured ribbon mesh with a scrolling texture, or cycle a small flipbook of hand-made textures.

Answer in plain, concrete terms:
1. What is wrong, thing by thing, in image 1 (name each defect and its likely cause).
2. How should a top-down game fountain's moving water be drawn, for each part: the central jet, the sheet or stream
   falling from the upper bowl, the pour over the front notch lip and its foot on the ground, the pool surface and the
   places where water strikes it. Give numbers where you can (widths in canvas px for the 256x384 canvas, opacity,
   texture scroll speed, what moves and what stays still).
3. Which parts should be painted textures (you could paint them) and which procedural.
4. Give THREE clearly different options (A, B, C) for the look of the water, each in 3-5 lines, and say which you
   would choose and why.

## The answer

The approved painting works because the water has connected, readable shapes: a solid jet, three broad falls, and a short spill with a wide splash. Image 1 replaces those shapes with faint streaks and dots while leaving parts of the water permanently painted in place.

**1. What is wrong in image 1**

- **Standing blue rectangles above the lower pool.** These appear to come from the solid gray tabs in the basin mask. Tinting them produces stationary panels behind the moving streams. They should not be part of a pool-surface mask.
- **A blue funnel beneath the central jet.** The upper mask appears to contain a short painted jet base. Its wide, stationary silhouette clashes with the thin procedural jet above it.
- **The central jet resembles a dotted wire.** It is very thin and tall, with alternating bright marks and gaps. Short feathered quads, segment joins, and early breakup make individual pieces more visible than the continuous column.
- **The upper falls resemble glowing rods.** Their soft edges and pale centers read as beams. They lack the broad, connected water bodies and small surface streaks seen in the painting. Overlapping transparent segments can also produce bright bands.
- **The streams lose their bodies before reaching the pool.** Breaking them into round pieces makes the fountain look like it dispenses sprinkles. At this display size, most of each fall needs to remain connected.
- **The landing marks look like little lace discs.** Small detailed ring textures collapse into bright, speckled patches. They do not convincingly connect the falling water to the pool.
- **The front spill becomes a pointed blue triangle.** The taper explicitly draws that shape. A notch overflow should retain substantial width until it hits something or breaks up.
- **The front spill has almost no convincing foot.** A few dots beneath the point cannot establish a wet landing area, so it looks suspended.
- **The pools contain permanently frozen water activity.** The mask includes conspicuous ripples and splash patterns. Moving drops over stationary impact artwork makes the layers disagree.
- **The brightest blue is concentrated in thin streaks.** The pool is comparatively subdued. This emphasizes the procedural pieces rather than the fountain’s overall water shape.

**2. How I would draw each part**

All dimensions below are in the **256 × 384 canvas**, before screen scaling. At 40 screen pixels per cell, a 6 px feature becomes less than one screen pixel. Design the main water bodies to survive that reduction.

Keep the palette close to the approved painting: a medium blue body, a lighter blue interior, and restrained near-white highlights. Give the body enough opacity to read without accumulating many transparent layers.

**Central jet**

Draw one connected, upward jet with a rounded crest. Use a tapered ribbon or a stretched painted strip, with a small animated crest at its tip.

- Maximum rise above the upper pool: **65–85 px**.
- Width: **8–12 px near the base**, narrowing to **5–7 px near the top**.
- Body opacity: **75–90%**; narrow highlights: **85–100%**. Feather only the outer **1–2 px**.
- Move interior streaks upward at roughly **40–70 canvas px/second**. Keep the overall column stable.
- Allow about **1 px** of slow lateral movement and a few short return droplets near the crest. Keep the main column connected.

For the pressure gauge, use an explicit relationship such as **height = 80 × supply**, where supply runs from zero to one. Make height the clearest changing feature. Width can change more gently; at very low supply, use a short bubbling spout before shutting off.

When height changes, preserve the texture’s scale along the jet. Stretching every painted streak with the entire column will look rubbery.

**Falls from the upper bowl**

Use the three outlets shown in the approved art. Each should be one connected ribbon from its notch to its impact point.

- Width: approximately **14–20 px**, fitted to each outlet.
- Keep almost the same width down the fall; a **10–20% narrowing** is enough.
- Let the first **4–8 px** curve outward over the lip, then descend.
- Body opacity: **70–85%**. Use irregular pale streaks inside, rather than one blurred white stripe.
- Scroll those streaks downward at **70–120 px/second**.
- Animate the edges by only **1–2 px**. At normal supply, keep at least **85–95% of the fall connected**.

A fall can have a small ragged end immediately above its splash. It does not need a chain of detached drops. At reduced supply, narrow the falls or make their discharge intermittent, while retaining readable connected slugs.

**Front-notch spill and its ground contact**

This should be a short, broad curtain.

- Start at the actual notch width, approximately **28–40 px**.
- Carry **80–110% of that width** down to the landing. Do not converge to a point.
- Use a slight outward bend at the lip and a softly scalloped lower edge.
- Start with a visible fall length around **30–45 px**, then place its foot according to the fountain’s ground position.
- Body opacity: **80–95%**. Scroll interior streaks downward at **60–100 px/second**.
- Add a small bright fold across the lip so the spill visibly connects to the basin.

At the foot, use a **24–36 px wide, 5–9 px deep** flattened splash, plus a quieter wet patch beneath it. Animate the splash’s edge with a few alternating lobes. Avoid a permanent cloud of dots.

**Pool surfaces**

Replace the current mask with masks that contain **only the visible water surfaces**, correctly cut around the pillar and stone. Remove the rectangular tabs, jet stump, falling water, and permanent impact splashes.

- Use a mostly steady blue fill at **65–85% opacity**, adjusted against the dry basin artwork.
- Add broad, low-contrast surface variation at roughly **8–15% opacity**.
- Move that variation slowly: about **2–5 px/second**, or use a gentle looping flipbook.
- Keep the shoreline fixed. Animate the interior.
- Reduce the dense bright caustic pattern. At small size, two or three broad variations will survive better than many fine lines.

**Where water strikes the pools**

Each impact needs a connected contact shape and a little surrounding motion.

- Directly beneath a fall: a **10–16 px wide, 4–7 px deep** irregular pale splash patch.
- Around it: **one or two elliptical ripples**, expanding from about **10 to 26 px wide** over **0.6–1.0 seconds**.
- Ripple opacity: start around **20–35%**, then fade.
- Keep the impact center attached to the stream endpoint. Let only its outline flicker.
- Use a few larger white accents, rather than many tiny circles.

Draw the pool first, then its ripples, then the falls and contact splashes. Use explicit masks or draw ordering wherever stone should cover water.

These motions can all remain pure functions of time: scrolling UVs, looping frames, and ripple ages calculated with repeating phases. Offset the phases between outlets so they do not pulse together.

**3. Painted versus procedural**

**Paint these:**

- The stone and its dry shading.
- Clean pool coverage masks.
- The water’s internal streak texture.
- Small looping textures for the jet crest, lip folds, and impact splashes.
- A restrained pool-surface animation.
- The ground wet patch.

A practical starting point is **6–8 frames** for splash animation, played at **8–12 frames/second**, with slightly different phases at each outlet.

**Make these procedural:**

- Jet height and width from supply.
- Ribbon placement, curvature, length, and width.
- Texture scrolling.
- Ripple expansion and fading.
- Selecting animation frames and controlling discharge at low supply.

The useful division is: **paint the appearance of the liquid; calculate where it goes and how much there is.**

For later liquids, retain that placement system but give each liquid its own behavior. Water uses connected falls and lively impacts; chemfuel can use smoother, quieter falls; mucus needs stretching strands, clumps, and splats; tar needs thick slow lobes and pooling. Recoloring the same dotted stream will not produce those differences.

**4. Three different looks**

**A — Painted, animated water**  
Broad water shapes closely match the approved painting, with small flipbooks for crests and splashes.  
Procedural ribbons control height and discharge; painted streaks move inside them.  
Mostly opaque blue bodies and selective white accents keep it readable when small.  
**I would choose this:** it preserves the approved art and directly addresses the disconnected, artificial appearance.

**B — Translucent flowing ribbons**  
Use cleaner, smoother ribbon meshes with scrolling streak textures and restrained transparency.  
Let more stone show through, with subtle edge movement and simple expanding impact rings.  
This gives continuous, fluid motion and easy pressure changes, but needs careful opacity control to remain visible at low zoom.

**C — Bold graphic fountain**  
Use solid blue shapes, one light highlight per stream, and chunky two- or three-frame splash shapes.  
Keep surfaces almost flat, with only a few broad ripple arcs and minimal droplets.  
This gives the strongest small-scale readability and makes different liquids easy to distinguish, with a more deliberately simplified look.