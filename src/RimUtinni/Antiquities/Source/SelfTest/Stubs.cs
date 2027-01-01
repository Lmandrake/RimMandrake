// The few parts of the game that ../ShipResearch.cs touches, so the self-test runs the mod's own file with no game.
namespace Verse
{
    public class DefModExtension { }
    public class Game { }
    public class GameComponent { public virtual void GameComponentTick() { } }
    public static class Translator
    {
        // The key and what is put into its blanks, so a test reads the numbers and not the English.
        public static string Translate(this string key, params object[] args) { return key + "|" + string.Join("|", args); }
    }
}

namespace RimWorld
{
    public class ResearchProjectDef
    {
        public bool IsFinished, CanStartNow;
        public Verse.DefModExtension extension;
        public T GetModExtension<T>() where T : Verse.DefModExtension { return extension as T; }
        public float CostFactor(int techLevel) { return 1f; }
    }
    public class Difficulty { public float researchSpeedFactor = 1f; }
    public class Storyteller { public Difficulty difficulty = new Difficulty(); }
    public class TickManager { public int TicksGame = 0; }
    public class ResearchManager
    {
        public const float ResearchPointsPerWorkTick = 0.00825f;
        public ResearchProjectDef GetProject() { return null; }
        public void ResearchPerformed(float amount, object researcher) { }
    }
    public static class Find
    {
        public static Storyteller Storyteller = new Storyteller();
        public static TickManager TickManager = new TickManager();
        public static ResearchManager ResearchManager = new ResearchManager();
    }
    public static class GravshipUtility { public static bool PlayerHasGravEngine() { return false; } }
    public class FactionDef { public int techLevel = 0; }
    public class Faction { public static Faction OfPlayer = new Faction(); public FactionDef def = new FactionDef(); }
}

namespace RimMandrake.Utinni.Antiquities
{
    public static class AntiquitiesSettings
    {
        public static bool shipResearchEnabled = true;
        public static float shipResearchSpeed, shipResearchCap, shipResearchPointsPerDay;
    }
    public static class AntiquityUtility
    {
        public static RimWorld.ResearchProjectDef[] Stages = new RimWorld.ResearchProjectDef[0];
    }
}
