// One class that another mod broke, and one whose fields cannot be read, stand between two that hold the game's own picture.
using System;
using System.Reflection;
using RimMandrake.Repaint;
using RimWorld;
using UnityEngine;
using Verse;

public static class Held
{
    public static readonly Texture2D oldDraft = new Texture2D { name = "Draft" }, newDraft = new Texture2D { name = "Draft" },
        oldShuttle = new Texture2D { name = "Shuttle" }, newShuttle = new Texture2D { name = "Shuttle" };
    public static class Expansion { public static Texture2D button = oldShuttle; }
    public static class Before { public static Texture2D button = oldDraft; }
    public static class Broken
    {
        public static Texture2D button;
        static Broken() { throw new InvalidOperationException("another mod's fault"); }
    }
    public static class After { public static Texture2D button = oldDraft; }
}

/// A type whose fields need a mod that is not there.
public class Unreadable : TypeDelegator
{
    public Unreadable() : base(typeof(object)) { }
    public override FieldInfo[] GetFields(BindingFlags bindingAttr) => throw new TypeLoadException("an absent mod");
    public override bool ContainsGenericParameters => false;
    public override string FullName => "Unreadable";
    public override string Name => "Unreadable";
}

public static class Program
{
    private static int failed;

    private static void Check(string name, bool ok, string detail = "")
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + name + (ok ? "" : "  (" + detail + ")"));
        if (!ok) failed++;
    }

    public static int Main()
    {
        var pack = new ModContentPack();
        pack.assemblies.loadedAssemblies.Add(typeof(HeldPictures).Assembly);
        pack.textures.contentList["UI/Draft"] = Held.newDraft;
        LoadedModManager.RunningModsListForReading.Add(pack);
        pack.textures.contentList["UI/Shuttle"] = Held.newShuttle;
        Resources.pictures["Textures/UI/Draft"] = Held.oldDraft;              // the base game's: in the resources of the program
        ContentFinder<Texture2D>.theBundles["UI/Shuttle"] = Held.oldShuttle;  // an expansion's: in the bundle of its mod
        ContentFinder<Texture2D>.theMods["UI/Draft"] = Held.newDraft;
        ContentFinder<Texture2D>.theMods["UI/Shuttle"] = Held.newShuttle;
        var blades = new Material { name = "Blades" };
        blades.SetTexture(Shader.PropertyToID("_MainTex"), Held.oldDraft);
        MaterialPool.All[new MaterialRequest { n = 1 }] = blades;
        GenTypes.types.AddRange(new[] { typeof(Held.Before), typeof(Held.Broken), new Unreadable(), typeof(Held.After), typeof(Held.Expansion) });

        // The buttons of the build menus are made before the renewal, and each keeps its own copy of the picture (Designator_PlantsCut takes it from a static field).
        var cut = new Designator { icon = Held.oldDraft };
        var inside = new Designator { icon = Held.oldDraft };
        var orders = new DesignationCategoryDef();
        orders.AllResolvedDesignators.AddRange(new[] { cut, new Designator(), new Designator_Dropdown { Elements = { inside } } });
        DefDatabase<DesignationCategoryDef>.AllDefsListForReading.Add(orders);

        try
        {
            System.Runtime.CompilerServices.RuntimeHelpers.RunClassConstructor(typeof(HeldPictures).TypeHandle);
            foreach (Action a in LongEventHandler.waiting) a();
        }
        catch (Exception e) { Check("a class that cannot be read does not stop the renewal", false, e.GetType().Name + ": " + e.Message); }
        Check("the pictures of the classes before and after it are renewed", Held.Before.button == Held.newDraft && Held.After.button == Held.newDraft);
        Check("a picture of an expansion is renewed too", Held.Expansion.button == Held.newShuttle);
        Check("a button that copied the picture before is renewed, also one inside a drop-down", cut.icon == Held.newDraft && inside.icon == Held.newDraft);
        Check("the materials are renewed after it", blades.GetTexture(Shader.PropertyToID("_MainTex")) == Held.newDraft);
        string warned = string.Join(" | ", Log.warnings);
        Check("each class that cannot be read is named in one warning", Log.warnings.Count == 2 && warned.Contains("Held+Broken") && warned.Contains("Unreadable"), warned);
        string said = "";
        try { said = HeldPictures.Report(); }
        catch (Exception e) { said = e.GetType().Name + ": " + e.Message; }
        Check("the report still answers, and warns no second time", said.StartsWith("renewed fields=5 materials=1 left=0") && Log.warnings.Count == 2, said + " / " + Log.warnings.Count);
        Console.WriteLine(failed == 0 ? "all passed" : failed + " failed");
        return failed == 0 ? 0 : 1;
    }
}
