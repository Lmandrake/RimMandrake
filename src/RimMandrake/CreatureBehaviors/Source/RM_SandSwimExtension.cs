using System.Collections.Generic;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// STILLSAND_SAND_SWIM_KIT_1 §1. Put this on a race ThingDef and the creature swims under
    /// loose sand: on swim terrain and not fighting it is submerged (invisible via vanilla
    /// HediffComp_Invisibility, wake dust, a rumble scaled by body size); it breaches when it
    /// strikes, when it reaches ground it cannot swim (rock, floors — hard ground is a moat) or
    /// when it is hit. The extension alone is enough: RM_SandSwimStartup injects the
    /// RM_CompSandSwim worker onto every def that carries it.
    /// </summary>
    public class RM_SandSwimExtension : DefModExtension
    {
        /// <summary>Terrains the creature can swim through. Empty means the default set:
        /// Sand, SoftSand and RM_DeepSand (whichever of them are loaded).</summary>
        public List<TerrainDef> swimTerrains;

        /// <summary>The submerged hediff. Must carry HediffCompProperties_Invisibility.</summary>
        public HediffDef submergedHediff;

        /// <summary>The always-on marker hediff that reports kills back to the comp so every
        /// take leaves a sign. Hidden from the health tab.</summary>
        public HediffDef swimmerMarkerHediff;

        /// <summary>Looping rumble while submerged; volume scales with body size. Optional —
        /// audio follows the placeholder-grain convention.</summary>
        public SoundDef rumbleSound;

        /// <summary>One-shot played on every breach. Optional.</summary>
        public SoundDef breachSound;

        /// <summary>Filth laid where a victim is taken (the funnel at the wake's end).</summary>
        public ThingDef takeFilth;

        /// <summary>Filth laid on each cell a submerged swimmer drags a carried corpse across.</summary>
        public ThingDef dragFilth;

        /// <summary>A hunting or attacking swimmer breaches when its target is this close.</summary>
        public float strikeRangeCells = 1.9f;

        /// <summary>After a breach the swimmer stays on the surface at least this long.</summary>
        public int surfacedTicks = 300;

        /// <summary>The stagger (slowed step) the swimmer takes on a breach. 0 = none.</summary>
        public int breachStaggerTicks = 45;

        /// <summary>How often (ticks) the submerge/surface state is re-evaluated.</summary>
        public int checkIntervalTicks = 30;

        /// <summary>How often (ticks) a submerged swimmer throws a wake puff.</summary>
        public int wakeIntervalTicks = 20;

        // NIGHTSIDEICE_SHIVVEN_BUILD_1: the retune knobs. Every default reproduces the sand swimmers exactly.

        /// <summary>What the swimmer moves through, for its inspect line and its kill letter.</summary>
        public string mediumLabel = "sand";

        /// <summary>Colour of the wake and breach puffs (alpha used for the wake; the breach is denser).</summary>
        public Color wakeColor = new Color(0.78f, 0.69f, 0.52f, 0.7f);

        /// <summary>True: the swimmer never steps from swim terrain onto anything else (built floors
        /// included, since a floor replaces the terrain). It strikes from the edge or waits there.</summary>
        public bool confinedToSwimTerrain;

        /// <summary>Optional tell drawn on the wake beside the dust: a fleck laid along the direction of
        /// travel (rotation = movement angle + wakeFleckAngleOffset, clockwise degrees).</summary>
        public FleckDef wakeFleck;
        public float wakeFleckScale = 1f;
        public float wakeFleckAngleOffset;

        /// <summary>True: a melee job on ANY thing (a heater, a door) breaches for the strike, not only
        /// a melee job on a pawn.</summary>
        public bool breachForAnyTarget;

        // ST-9 (Stillsand review_001, "the strike from below has no breach"). Every default leaves a swimmer as before.

        /// <summary>Colour of the breach's thrown sand. Alpha 0 (default) = wakeColor, as before. A colour darker than
        /// the ground (wet, deep sand) makes the burst readable on pale sand.</summary>
        public Color breachColor = new Color(0f, 0f, 0f, 0f);

        /// <summary>Optional thrown fleck for the breach's ring of spray: breachSprayCount of them flung outward in a
        /// ring, tinted breachColor (or wakeColor).</summary>
        public FleckDef breachSprayFleck;
        public int breachSprayCount = 10;

        /// <summary>Optional mote (a ThingDef with mote props) laid at the breach cell: the short lasting scar.</summary>
        public ThingDef breachScar;
        public float breachScarScale = 2.2f;

        /// <summary>Ticks after a breach before the swimmer's first blow can land (the body shows first). The swimmer
        /// never lands a blow while submerged whatever this is: a blow from under the sand breaches first.</summary>
        public int strikeRevealTicks;

        /// <summary>Optional texture of a raised hump drawn at the swimmer while it moves submerged (a moving tell),
        /// and its size in cells.</summary>
        public string humpTexPath;
        public float humpDrawSize = 1.6f;

        /// <summary>Extra wake puff in this colour every second wake interval (a darker dust line). Alpha 0 = none.</summary>
        public Color wakeDarkColor = new Color(0f, 0f, 0f, 0f);

        // ════════════════════════════════════════════════════════════════════
        // SAND_SWIMMING (Stillsand 0.2.0, concept/SAND_SWIMMING.md). Every default leaves a swimmer as it was:
        // fightKind Surface and swellLength 0 draw the old hump and fight on the surface.
        // ════════════════════════════════════════════════════════════════════

        /// <summary>How it fights: on the surface (as before), waist-deep in its hole, in leaps, or in one arc.</summary>
        public RM_SwimFight fightKind = RM_SwimFight.Surface;

        /// <summary>The warning before the breach, its length, and the distance from the victim at which it begins.</summary>
        public RM_SwimWarning warning = RM_SwimWarning.None;
        public int warningTicks = 72;
        public float warnRangeCells = 3f;

        /// <summary>With a target inside this distance the swimmer is committed (it shows more, its V narrows).</summary>
        public float commitRangeCells = 9f;

        /// <summary>The sand domes before the body breaks it: how long, and how wide in cells. 0 ticks = no dome.</summary>
        public int domeTicks;
        public float domeCells = 1f;

        /// <summary>A leap or the one arc: its time in the air, how far beyond the victim it lands, how high it rises
        /// (cells, drawn as a shift up the screen and a shadow thrown apart), and the rest under the sand after it.</summary>
        public int leapTicks = 48;
        public float leapBeyondCells = 2.5f;
        public float leapHeightCells = 0.9f;
        public int leapRestTicks = 160;

        /// <summary>A pit fighter (drazzik): instead of a dome, the sand drops into a funnel this many cells across
        /// where it comes up, over funnelTicks; the funnel stays while it fights. 0 = a dome as usual.</summary>
        public float funnelCells = 0f;
        public int funnelTicks = 14;

        /// <summary>It never leaves its pit: when it has gone under again its attack is over, it does not follow.
        /// Its time out of the sand has no clock: it stays up for as long as the victim is in reach.</summary>
        public bool staysPut;

        /// <summary>Clods of sand thrown as it breaks out and as it goes back in.</summary>
        public int clodsOut = 10;
        public int clodsIn = 8;

        /// <summary>The swell over a cruising back: length and width in cells. 0 = none (the old hump is drawn).</summary>
        public float swellLength;
        public float swellWidth = 1f;

        /// <summary>The V behind it: half-angle in degrees (and when committed), and how long a bank lasts in ticks.</summary>
        public float wakeHalfAngle = 20f;
        public float wakeHalfAngleCommitted = -1f;
        public int wakeBankTicks = 62;

        /// <summary>Collar of churned sand round a body that stands in the sand: radius in cells.</summary>
        public float collarRadius = 0.75f;

        /// <summary>The hole a body left fills in this many ticks.</summary>
        public int pitFillTicks = 130;

        /// <summary>The deep sign, shown only within deepSignRange cells of a colonist: grains that jump, and a faint
        /// ring every deepRingTicks. 0 ticks = no deep sign.</summary>
        public float deepSignRange = 6f;
        public int deepRingTicks = 45;

        /// <summary>The part that breaks the sand (Showing, Committed; always, with showAlways). Cut from the animal's
        /// own picture unless showTexPath names one: showFromRot is the picture (0 north, 1 east, 2 south), showRect
        /// the part of it (x, y, width, height as fractions, y up). Drawn turned to the heading, showSize cells
        /// (the long side), showShadow cells high (its shadow is thrown that far along the sun's line).</summary>
        public string showTexPath;
        /// <summary>The same part seen end-on, used while the animal heads up or down the screen (a sail from the front).</summary>
        public string showTexPathNorth;
        public int showFromRot = 1;
        public Rect showRect = new Rect(0f, 0f, 0f, 0f);
        public float showSize = 1f;
        public float showShadow;
        public bool showAlways;
        /// <summary>The part is two halves that rise in turn (a cat's shoulder blades), this many ticks to a step.</summary>
        public int showRollTicks;
        /// <summary>Use the kind's swimmingGraphicData as the part (the qorrax's smooth back).</summary>
        public bool showSwimmingGraphic;
        /// <summary>The part flashes once each time the heading turns through the sun's line (the mirror sail).</summary>
        public bool showFlashes;

        /// <summary>Waist-deep only. A ring of tips rises round the victim before the body shows: how many, over how
        /// many ticks, at what radius; the tip is tipRect of the east picture, tipSize cells. 0 = no ring.</summary>
        public int ringTips;
        public int ringTicks = 44;
        public float ringRadius = 1.15f;
        public Rect tipRect = new Rect(0f, 0f, 0f, 0f);
        /// <summary>A picture of one tip, standing, in place of a cut from the body.</summary>
        public string tipTexPath;
        public float tipSize = 1.25f;

        /// <summary>Waist-deep only. How much of the drawn body is under the sand while it holds (0..1 of its height),
        /// the ticks it takes to rise and to sink, and the damage that makes it let go and sink at once.</summary>
        public float waistSink = 0.42f;
        public int riseTicks = 16;
        public int sinkTicks = 30;
        public float holdBreakDamage = 25f;
        /// <summary>Waist-deep only. True: the victim is held (cannot walk away) while the animal holds on.</summary>
        public bool holdsVictim;

        /// <summary>Colour of heaped sand against a standing body (it hides the part under the sand).</summary>
        public Color heapColor = new Color(0.87f, 0.82f, 0.71f, 1f);

        public bool NewSign => swellLength > 0f;

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors())
            {
                yield return e;
            }
            if (submergedHediff == null)
            {
                yield return "RM_SandSwimExtension has no submergedHediff — the creature can never submerge.";
            }
            if (swimmerMarkerHediff == null)
            {
                yield return "RM_SandSwimExtension has no swimmerMarkerHediff — kills will leave no sign.";
            }
        }
    }
}
