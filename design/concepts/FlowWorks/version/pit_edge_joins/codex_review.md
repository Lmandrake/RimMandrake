# Codex graphics review 1: station 1 pit joins (FlowWorks walk of 2026-12-12)

Asked through the one Codex door (`src/RimMandrake/Utils/gpt_consult.py`, default model, effort high) on 2026-12-12 with the prompt `codex_prompt.md` beside this file, a code excerpt of the relief draw (PlanStep, NormalizeNestedWalls, OutlineStep, LipBands, CornerLines), and the user's six station-1 pictures in `design/RimMandrake/validation_holding/flowworks_walk_20261212/`. The answer, unedited:

The main fault is that the faces, outlines and highlights are using different descriptions of the same junction. **Plan each junction once, then derive all three from that plan.** Adding more independent corner patches will keep producing these problems.

There is also a limitation to acknowledge: your convention can produce coherent local relief, but the nonlinear drop curves cannot give every physical height one shared screen coordinate. That matters at unequal-height junctions.

**1. What is wrong in each picture**

| Picture | Visible fault |
|---|---|
| **1 — island** | At both southern corners, the side walls turn into separate chamfered tabs whose feet do not match the south-facing band. At the northern corners, the vertical black strokes poke above the horizontal stroke. The island should read as one raised block with continuous side returns. |
| **2 — L-shelf** | At the shelf’s upper-left junction, the horizontal step line reaches across the west wall strip to the outer ground-level outline. It should meet the wall at the shelf’s inset. The inside elbow also shows a projecting black cap and inconsistent pale/face joins. |
| **3 — notch** | At both shoulders of the mouth, the vertical black strokes project above the horizontal ones. These should be two clean right-angle turns into the channel. **There should be no line across the channel’s mouth:** the channel and the floor above it are both 4 m deep. |
| **4 — shelf again** | The top horizontal line reaches the outer west outline; the bottom line starts farther inward, near the shelf-level wall boundary. That asymmetry identifies the missing rear-facing join treatment. The correct north and south joins are different, but both must respect the shelf’s own level. |
| **5 — pillar** | The right strip develops a little outward shoulder before its diagonal foot, and the corner return ends above the adjacent band’s foot. The upper-right black stroke also protrudes above the horizontal stroke. The uncertain floor at lower left prevents assigning its correct wall size from this picture alone. |
| **6 — ridge** | At the upper end, horizontal pale runs and vertical pale runs leave small recesses or produce brighter intersections. Similar inconsistencies appear at the lower end. The narrow top needs one continuous highlight mask, with each part shaded once. The broad wall strips outside it must remain distinct from that lip. |

The supplied code directly explains several of these observations; the numerical examples below are especially decisive.

**2. The common construction rule**

Use screen coordinates with \(x\) east and \(y\) south. Write:

\[
H(q)=0.72(1-e^{-0.21q}),\qquad
W(q)=0.34(1-e^{-0.21q}).
\]

For a boundary between depths \(a<b\), its nominal face uses **only** \(b-a\):

- North neighbour higher: band height \(H(b-a)\).
- West/east neighbour higher: strip width \(W(b-a)\).
- South neighbour higher: no face.
- A corner return continues the adjoining faces; it does not introduce another size curve.

At each grid vertex, inspect **all four incident cell depths**. Assemble the incident faces together, resolving their shared seams and visibility. A diagonal-only decision is insufficient when those depths differ.

Then derive:

- **Outline:** the visible top-edge paths, inside the deeper cells, using one width \(\ell\), such as `0.035`.
- **Highlight:** one band inside each higher **visible floor**, of width \(b=0.07\), along its exposed edges.

A riser ending against a wall is allowed to end on that wall’s face. Its black line must not be extended to a different-height outline merely to make the entire black network connected.

There is an unavoidable distinction between **local wall size** and **cumulative projected height**:

\[
H(8)=0.5858,\quad H(4)=0.4092,
\]

but

\[
H(8)-H(4)=0.1766\ne H(4).
\]

Thus two successive 2 m drops cannot both be represented by 0.4092-cell bands while also fitting into the 0.5858-cell band of one 4 m drop.

Keep the locked drop law. At mixed-height junctions, use local transitions and clipping. Do not restore cumulative coordinates by subtracting absolute-depth curves. If every incident face must remain completely exposed and every connecting seam must be exactly 45°, some unequal-height configurations have no solution; clipping is necessary under this convention.

**3. Rules for the join kinds**

These are rules for the visible geometry. Faces may be hidden by adjoining faces; their nominal sizes must still obey the drop law.

| Join | FACE | OUTLINE | HIGHLIGHT |
|---|---|---|---|
| **Convex corner of a higher area** | Where visible from the south, continue the side strip beside the south-facing band with a corner return. Match the adjoining strip’s width and band’s foot. At northern corners, omit the away-facing face. | Turn the two exposed edge paths cleanly. Where a diagonal quadrant needs closure, fill only the missing \(\ell\times\ell\) corner area. No projecting cap. | Join the two bands inside the higher floor. Their intersection receives the highlight once. |
| **Concave corner of a higher area** | The north band and side strip share one seam. At an ordinary equal-drop corner, use a straight portion followed by a 45° terminal mitre; do not connect the top corner directly to the foot with one long diagonal. | Union the two inward edge strips into one right-angle join, with no extension past the junction. | Include the inside-corner join area. Two separately shortened rectangles must not leave a square notch. |
| **T: a step ends against another wall** | Terminate the riser on the receiving wall at the inset corresponding to the riser’s upper floor. Its foot meets the receiving wall’s lower-floor inset. Share those vertices between both faces. | The riser’s top line ends at that visible junction. Do not continue it across the receiving face to an unrelated rim line. | End the upper floor’s lip at its visible floor boundary. Connect only lips belonging to the same continuous higher floor. |
| **Riser beside the outer rim** | Use the shelf inset at the riser’s top and the deeper-floor inset at its foot. The south-facing and rear-facing cases have different constructions; see below. | Clip the riser’s line to its actual upper-floor edge. Keep the ground rim’s line at the ground rim. | Clip against the shelf’s visible floor, including the rim wall occupying part of its cell. |
| **Plateau or ridge one cell wide** | Build both sides and both ends from their respective drops. Do not shrink the plateau’s upper floor by its outward-facing walls: those walls belong to surrounding deeper cells. Split end-corner transitions when surrounding depths differ. | Assemble the perimeter once. Do not add end squares over already complete turns. | Union all exposed-edge bands on the top. Opposite bands may merge if space is insufficient; they must not brighten where they merge. |
| **Unequal steps meet** | Calculate every incident face from its own endpoint depths. Split the junction into patches and clip hidden parts. Do not treat the difference of two band heights as the size of the third wall. | Follow actual exposed depth boundaries. Different-height paths need not join into one contour. No connector should be invented solely to close a visual gap. | Join bands only across continuous upper-floor material. A junction between different upper floors is not automatically one highlight corner. |

For all four orientations, rotate the **neighbourhood and ownership tests**, then apply the fixed camera convention. East and west mirror. **North and south do not:** rotating a south-facing band into an away-facing wall must remove that face.

Two practical construction rules make the outline and highlight requirements testable:

- Build outline coverage as a union of equal-width, inward edge strips and their required corner joins. Draw that coverage once.
- Build highlight coverage as a union of inward bands **including their corner joins**, intersect it with the higher visible-floor mask, and shade it once. A square/miter join is suitable here.

That last qualification matters at a concave corner: merely unioning two rectangles that both stop at the vertex can still leave the diagonal corner square empty.

**4. Use the vertical corner return**

For the visible convex corner, the **vertical screen-space corner edge** reads better as height and matches the convention you specified.

It preserves two recognizable surfaces: a south-facing band and a side face continuing beside it. A diagonal seam running from the block’s top corner to the band’s far foot instead reads as a triangular chamfer or sloping bank.

For a simple corner surrounded by one lower depth, let:

\[
w=W(\text{drop}),\quad h=H(\text{drop}),\quad m=\min(w,h).
\]

For a south-east return, put the block corner at \((0,0)\), with the return extending east and south. Its polygon is:

\[
(0,0),\ (w,0),\ (w,h-m),\ (0,h).
\]

This gives:

- a vertical shared corner edge at \(x=0\);
- the full adjoining strip width at the top;
- a vertical outer edge for most of the return;
- a 45° terminal foot;
- a foot exactly level with the adjoining band.

Mirror it for the south-west return. This is essentially the shape already expressed by `CornerPoly`; its **inputs** are inconsistent.

For the island’s 5 m drop, the return must use approximately:

\[
w=0.2984,\qquad h=0.6318.
\]

For the pillar’s 4 m drop:

\[
w=0.2766,\qquad h=0.5858.
\]

Where the side and south surroundings have different depths, one constant-drop quad is insufficient. Continue each incident face at its own size and introduce a shared transition or clipped patch. This is relevant to the ridge: its side drops are 5 m, but its end drops are 3 m.

The vertical seam is a face/material boundary. It does **not** require an additional thick black stroke down the wall.

**5. Exactly how the L-shelf should meet the west rim**

Let depths increase downward:

- rim ground \(A=0\);
- shelf \(B=4\) notches;
- base \(C=8\) notches.

Measure \(x\) inward from the west rim.

The two required side-strip insets are:

\[
u=W(B-A)=0.1932,\qquad
v=W(C-A)=0.2766.
\]

The visible south-facing riser has height:

\[
t=H(C-B)=0.4092.
\]

At the **south edge of the shelf**, set the edge to \(y=0\), with the deeper floor south of it:

- Riser top meets the wall at **\((u,0)\)**.
- Riser foot meets it at **\((v,t)\)**.
- The west strip continues at width \(u\) beside the upper part of the band, then widens to \(v\).

A precise 45° terminal join is:

\[
S(y)=
\begin{cases}
u, & 0\le y\le t-(v-u),\\
u+y-[t-(v-u)], & t-(v-u)<y<t,\\
v, & y\ge t.
\end{cases}
\]

Here the straight portion ends at \(y=0.3258\). Both faces use this **same** seam.

This construction also works for any ordered depths \(A\le B<C\): the exponential curves ensure \(v-u<t\), so the terminal mitre fits.

At the **north edge of the shelf**, the deeper floor is north of the shelf. The intervening wall faces away and is omitted:

- The side strip is width \(v\) on the northern, deeper side.
- It becomes width \(u\) on the southern shelf side.
- Make that width change at the shelf boundary, with a closed side-face cap.
- The rear-facing step outline begins at the shelf’s visible inset \(u\).
- Do not add a south-hanging band or continue the line to \(x=0\).

There is no separately visible riser foot to position in this rear-facing case. The lower-floor side-strip boundary reaches \(x=v\); the shelf boundary reaches \(x=u\). Their lateral connection replaces the visible front-face transition.

That is the missing distinction between the top and bottom of picture 4.

**6. Where the code decides sizes two ways**

The most consequential defects are:

1. **`NormalizeNestedWalls` replaces only part of the plan.**  
   It updates `T`, `L`, `R` and `Sl`, but leaves `Lt`, `Rt`, `HvL`, `HvR`, all corner-piece dimensions, and stored outline endpoints derived from the old curves. These quantities describe one polygon and must be solved together.

2. **The relief corner pieces still use the old absolute-depth differences.**  
   For the island, `PlanStep` produces approximately:

   | Quantity | Old corner plan | Required adjoining face |
   |---|---:|---:|
   | Height | 0.4046 | 0.6318 |
   | Width | 0.2774 | 0.2984 |

   For the pillar:

   | Quantity | Old corner plan | Required adjoining face |
   |---|---:|---:|
   | Height | 0.5200 | 0.5858 |
   | Width | 0.3486 | 0.2766 |

   The pillar’s corner is therefore **too wide and too short**—exactly the outward shoulder and premature foot visible in picture 5.

3. **The L-shelf’s top inset is stale.**  
   `Lt` uses the old `StepW(4)=0.23`; the neighbouring shelf strip uses the normalized width `0.1932`. Their endpoints cannot coincide.

4. **The existing seam is not generally a 45° terminal mitre.**  
   With equal higher north and west neighbours, `Lt=0` and `HvL=0`. The polygon joins \((0,0)\) directly to \((L,T)\). That is the long diagonal construction, not the straight-plus-terminal-mitre construction above.

5. **There are several outline widths.**  
   The south edge uses `0.035`; north and side edges use `0.04`; south corner squares still use `SouthLining`, reaching `0.08`. Those tall corner squares directly explain the black posts at the notch mouth and upper block corners. Every outline path and closure must use the same \(\ell\).

6. **Rear-facing outlines have no junction clipping.**  
   `OutlineStep` draws `Sl` across the full cell width, whereas north-facing-in-the-plan lines use stored insets. This explains the shelf’s top line reaching across the west strip. Computing the correct south-edge endpoints also requires the southern neighbourhood or the adjoining cell’s shared plan.

7. **`LipBands` paints separate translucent rectangles.**  
   Their intersections brighten because they are shaded twice. Its separate `Max(...)` clipping rules can also terminate runs at incompatible positions. Replace these draws with one joined coverage mask per continuous higher floor.

8. **`CornerLines` does not consult the actual planned line endpoints.**  
   Its depth predicate can identify a logical corner, but cannot establish the required visible closure after trimming. Use the shared junction plan to determine whether any closure remains necessary.

There is also a separate `CornerPiece`/`RM_UnderLiquid` sizing path. Its implementation and later use are not fully shown, so I cannot establish whether it supplies another inconsistent size. It should consume the same canonical dimensions if used.

For verification, enumerate four-cell junctions with equal and unequal depths, then rotate and reflect them. Check nominal drop sizes, shared seam coordinates, uniform outline width, absence of lines between equal floors, and single highlight coverage. Include the island, pillar, notch and one-cell ridge as explicit regression cases. **Replace partial normalization with one complete junction plan; that is the central repair.**