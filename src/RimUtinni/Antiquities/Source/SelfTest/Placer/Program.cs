using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimMandrake.Shared;
using RimMandrake.Utinni.Antiquities;
using RimWorld;
using Verse;

// Offline regression checks on ../../AntiquityPlacer.cs:
//   1. MapGoes must ignore pocket maps (sharing a surface tileId) and space maps (whose PlanetTile tileId can collide with a
//      surface tileId) so leaving them never wipes out pieces left behind at a surface ruin or vault.
//   2. A Building_Grave (sarcophagus) holding a grave-good (non-Corpse) must draw its closed fullGraveGraphicData graphic via a
//      Harmony postfix on Building_Grave.Graphic, while an empty sarcophagus still draws open.
internal static class Program
{
    private static int Main()
    {
        var bad = new List<string>();
        CheckMapGoesGuards(bad);
        CheckGraveGraphicPatch(bad);
        foreach (string b in bad) Console.WriteLine("FAIL " + b);
        if (bad.Count > 0) return 1;
        Console.WriteLine("PASS");
        return 0;
    }

    private static void CheckMapGoesGuards(List<string> bad)
    {
        var ledger = new AntiquityLedger();
        ledger.supply.left["42/Ruin"] = 2;
        ledger.scenes["42/Ruin"] = "2;RUT_Antiquity_Urn,10,20;RUT_Antiquity_Stele,12,22";
        ledger.supply.left["77/Vault"] = 3;
        ledger.scenes["77/Vault"] = "3;RUT_Antiquity_Urn,5,6;RUT_Antiquity_Stele,7,8;RUT_Antiquity_Gravegood,9,10";
        AntiquityLedger.Current = ledger;

        // 1a. Pocket map on surface tile 42 (shares tileId 42 with the surface ruin).
        AntiquityPlacer.MapGoes(new Map { IsPocketMap = true, Tile = new PlanetTile(42, isSpace: false) });
        if (ledger.supply.left["42/Ruin"] != 2 || ledger.scenes["42/Ruin"] != "2;RUT_Antiquity_Urn,10,20;RUT_Antiquity_Stele,12,22")
            bad.Add("pocket map MapGoes overwrote surface ruin 42/Ruin: left=" + ledger.supply.left["42/Ruin"] + " scene=" + ledger.scenes["42/Ruin"]);

        // 1b. Space maps whose PlanetTile.tileId collides with surface tileIds 42 and 77.
        AntiquityPlacer.MapGoes(new Map { IsPocketMap = false, Tile = new PlanetTile(42, isSpace: true) });
        if (ledger.supply.left["42/Ruin"] != 2 || ledger.scenes["42/Ruin"] != "2;RUT_Antiquity_Urn,10,20;RUT_Antiquity_Stele,12,22")
            bad.Add("space map MapGoes overwrote surface ruin 42/Ruin: left=" + ledger.supply.left["42/Ruin"] + " scene=" + ledger.scenes["42/Ruin"]);

        AntiquityPlacer.MapGoes(new Map { IsPocketMap = false, Tile = new PlanetTile(77, isSpace: true) });
        if (ledger.supply.left["77/Vault"] != 3 || ledger.scenes["77/Vault"] != "3;RUT_Antiquity_Urn,5,6;RUT_Antiquity_Stele,7,8;RUT_Antiquity_Gravegood,9,10")
            bad.Add("space map MapGoes overwrote surface vault 77/Vault: left=" + ledger.supply.left["77/Vault"] + " scene=" + ledger.scenes["77/Vault"]);

        // 1c. Pocket map with invalid PlanetTile must not throw when touching LayerDef.
        try
        {
            AntiquityPlacer.MapGoes(new Map { IsPocketMap = true, Tile = new PlanetTile(-1, isSpace: false, valid: false) });
        }
        catch (Exception e)
        {
            bad.Add("pocket map with invalid PlanetTile threw: " + e.GetType().Name + ": " + e.Message);
        }

        // 1d. Real surface map on tile 42 still records what was left behind.
        var urn = new Thing { def = new ThingDef { defName = "RUT_Antiquity_Urn" }, PositionHeld = new IntVec3(15, 0, 25) };
        urn.comp = new CompAntiquity { parent = urn, counted = true, catalogued = false };
        var surface = new Map { IsPocketMap = false, Tile = new PlanetTile(42, isSpace: false) };
        surface.allThings.Add(urn);
        AntiquityPlacer.MapGoes(surface);
        if (ledger.supply.left["42/Ruin"] != 1 || ledger.scenes["42/Ruin"] != "2;RUT_Antiquity_Urn,15,25")
            bad.Add("surface map MapGoes did not record left piece: left=" + ledger.supply.left["42/Ruin"] + " scene=" + ledger.scenes["42/Ruin"]);
    }

    private static Graphic EvaluateGraveGraphic(Building_Grave grave, List<MethodInfo> postfixes)
    {
        Graphic result = grave.Graphic;
        foreach (MethodInfo m in postfixes)
        {
            ParameterInfo[] ps = m.GetParameters();
            object[] args = new object[ps.Length];
            int resultIdx = -1;
            for (int i = 0; i < ps.Length; i++)
            {
                if (ps[i].Name == "__instance") args[i] = grave;
                else if (ps[i].Name == "__result") { args[i] = result; resultIdx = i; }
                else throw new InvalidOperationException("unexpected Harmony parameter: " + ps[i].Name);
            }
            m.Invoke(null, args);
            if (resultIdx >= 0) result = (Graphic)args[resultIdx];
        }
        return result;
    }

    private static void CheckGraveGraphicPatch(List<string> bad)
    {
        var postfixes = new List<MethodInfo>();
        foreach (Type t in typeof(AntiquityPlacer).Assembly.GetTypes())
        {
            HarmonyPatch hp = t.GetCustomAttribute<HarmonyPatch>();
            if (hp == null || hp.Type != typeof(Building_Grave) || hp.MethodName != nameof(Building_Grave.Graphic) || hp.MethodType != MethodType.Getter)
                continue;
            if (t.GetCustomAttribute<PatchFeatureAttribute>() == null)
                bad.Add(t.Name + " is missing [PatchFeature]");
            foreach (MethodInfo m in t.GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static))
                if (m.GetCustomAttribute<HarmonyPostfix>() != null)
                    postfixes.Add(m);
        }

        var openGraphic = new Graphic("open");
        var closedGraphic = new Graphic("closed");
        var sarcophagusDef = new ThingDef
        {
            defName = "Sarcophagus",
            building = new BuildingProperties { fullGraveGraphicData = new GraphicData { graphic = closedGraphic } },
        };

        // Empty sarcophagus -> open graphic.
        var empty = new Building_Grave { def = sarcophagusDef, baseGraphic = openGraphic };
        if (EvaluateGraveGraphic(empty, postfixes) != openGraphic)
            bad.Add("empty sarcophagus did not draw open");

        // Sarcophagus with grave-good (non-Corpse) -> closed graphic.
        var withGravegood = new Building_Grave { def = sarcophagusDef, baseGraphic = openGraphic };
        withGravegood.GetDirectlyHeldThings().TryAdd(new Thing { def = new ThingDef { defName = "RUT_Antiquity_Gravegood" } });
        Graphic got = EvaluateGraveGraphic(withGravegood, postfixes);
        if (got != closedGraphic)
            bad.Add("sarcophagus holding RUT_Antiquity_Gravegood drew " + (got?.label ?? "null") + ", expected closed");

        // Sarcophagus with corpse -> closed graphic.
        var withCorpse = new Building_Grave { def = sarcophagusDef, baseGraphic = openGraphic };
        withCorpse.GetDirectlyHeldThings().TryAdd(new Corpse());
        if (EvaluateGraveGraphic(withCorpse, postfixes) != closedGraphic)
            bad.Add("sarcophagus holding Corpse did not draw closed");
    }
}
