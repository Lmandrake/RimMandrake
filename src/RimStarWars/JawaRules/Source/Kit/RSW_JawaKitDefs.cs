using System.Collections.Generic;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.JawaRules
{
    /// <summary>The slots of the kit. The order is the seed of the roll: a new slot goes at the end, or every rolled Jawa changes.</summary>
    public enum JawaSlot { Head, Body, Stature, Hood, Cloth, Mantle, MantleCloth, Strap, Thing, GemCut }

    /// <summary>One choice of one slot. Every picture is painted on the same canvas (1.5 cells, the feet on one line), so a part
    /// needs no place of its own; only its layer from each side, and for a head, a body or a stature its stretch.</summary>
    public class RSW_JawaPartDef : Def
    {
        public JawaSlot slot;
        public string texPath;
        public float weight = 1f;                 // 0: the roll never gives it; a saved look and the player can
        public Color color = Color.white;
        public Vector2 stretch = Vector2.one;     // width, height
        public float layerSouth = 30f, layerNorth = 30f, layerSide = 30f;
        public bool none;                         // the empty choice of a slot
    }

    /// <summary>A saved look: a named set of choices. The founders are saved looks and own no picture.</summary>
    public class RSW_JawaLookDef : Def
    {
        public string pawnName;                   // the first name of the person who is born with this look
        public List<RSW_JawaPartDef> parts = new List<RSW_JawaPartDef>();
    }

    /// <summary>The weights of a tribe: a pawn kind or a faction names the cloths, hoods and so on that its people roll.</summary>
    public class RSW_JawaTribeDef : Def
    {
        public List<string> pawnKinds = new List<string>(), factions = new List<string>();
        public List<RSW_JawaPartDef> parts = new List<RSW_JawaPartDef>();   // for each slot named here, only these are rolled
    }

    /// <summary>On a garment def: overrules the kind that the kit reads from its layers and body parts.</summary>
    public class RSW_JawaGearRule : DefModExtension { public JawaGear kind = JawaGear.Under; }

    public enum JawaGear { Under, Bulk, Mantle, Armour, Hat, Mask, Goggles, Belt, Pack, Rack, Robe, Hood }
}
