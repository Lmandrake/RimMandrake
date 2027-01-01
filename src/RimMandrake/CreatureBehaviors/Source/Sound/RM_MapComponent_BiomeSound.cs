using System;
using System.Collections.Generic;
using System.Diagnostics;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.Sound;

namespace RimMandrake.CreatureBehaviors
{
    // The sources of a biome's sound, on the map in view (design/specs/2026-12-31-sources-and-acoustics/boundary.md): which
    // beast calls when, the voices of wind and liquids, the unseen voices. How each one sounds from there is not its business:
    // RM_Acoustics does that to every sound.
    //
    // It runs in the frame and counts the seconds of the listener, so that speed 3 is no din, and draws from its own random
    // numbers, so that a sound changes nothing in the game.
    public class RM_MapComponent_BiomeSound : MapComponent
    {
        private const float BeastsEvery = 0.25f, KindsEvery = 2f, GroundEvery = 0.5f, FollowEvery = 0.2f, FadeSeconds = 1.6f;
        private const int LookEvery = 3;                    // cells between two looks at the ground
        private const float AlarmAgain = 7f;                // seconds: a beast that goes on fleeing cries again after about this long

        private class Kind
        {
            public ThingDef def;
            public RM_VoiceExtension voice;
            public readonly List<Pawn> beasts = new List<Pawn>();
            public float wait;               // parts of the mean time between two calls, which shortens as beasts come
        }

        private class Answer { public float at; public Kind kind; public Pawn to; public float chance; }
        private class Calling { public Pawn beast; public AudioSource source; public AudioClip clip; }

        private class Ground
        {
            public RM_GroundVoice voice;
            public Sustainer loop;
            public float loudness, want, nearness, tones = RM_BiomeSoundKernel.AllTones, wait;
            public IntVec3 cell;             // one of its cells, chosen at random, near ones more often
        }

        public RM_BiomeSoundExtension place { get; private set; }      // null until FinalizeInit, and on a biome with no voices
        /// <summary>0 to 1: another part of the biome that takes the wind away for the listener (a cave over which the camera hangs).</summary>
        public float shelter;

        private readonly System.Random random = new System.Random();
        private readonly Dictionary<ThingDef, Kind> kinds = new Dictionary<ThingDef, Kind>();
        private readonly List<Kind> kindList = new List<Kind>();
        private readonly List<Answer> answers = new List<Answer>();
        private readonly List<Calling> calling = new List<Calling>();
        private readonly Dictionary<int, float> alarmed = new Dictionary<int, float>();
        private readonly List<Ground> grounds = new List<Ground>();
        private readonly List<float> unseenWait = new List<float>();
        private readonly List<Pawn> some = new List<Pawn>();
        private readonly List<float> someOutside = new List<float>();
        private RM_CallPace pace;
        private float lastBeasts, nextKinds, nextBeasts, nextGround, nextFollow, last = -1f;
        private bool sounding, wasHushed;

        // for the settings page, the log and the tests
        public int calls, farCalls, alarms, answersGiven, stoppedDead;
        public double costMs; public long costFrames;

        public RM_MapComponent_BiomeSound(Map map) : base(map) { }

        /// <summary>Not in the constructor: the game makes the components of a saved map before that map has its tile, and the biome of
        /// such a map throws (three red errors for each map of each saved game, 2027-01-01).</summary>
        public override void FinalizeInit()
        {
            grounds.Clear();
            unseenWait.Clear();
            place = RM_BiomeSoundExtension.Of(map);
            if (place == null) return;
            pace = new RM_CallPace(place.callsPerMinute);
            foreach (RM_GroundVoice v in place.groundVoices) if (v.sound != null) grounds.Add(new Ground { voice = v, wait = (float)random.NextDouble() });
            foreach (RM_UnseenVoice v in place.unseen) unseenWait.Add((0.3f + (float)random.NextDouble()) * v.meanSeconds);
        }

        private static bool CreaturesOn => RM_CreatureBehaviorsSettings.biomeCreaturesEnabled && RM_CreatureBehaviorsSettings.biomeCreaturesVolume > 0f;

        /// <summary>True when the idle calls of this map's animals are ours, and the base game's own give way.</summary>
        public static bool CallsAreOurs(Map map) => CreaturesOn && RM_BiomeSoundExtension.Of(map) != null;

        /// <summary>True when this loop of the weather gives way to the biome's own wind.</summary>
        public static bool Mutes(Map map, SoundDef weatherSound)
        {
            RM_BiomeSoundExtension p = RM_BiomeSoundExtension.Of(map);
            return p != null && RM_CreatureBehaviorsSettings.biomeWindEnabled && p.mutedWeatherSounds.Contains(weatherSound);
        }

        public bool Hushed => map.GetComponent<RM_MapComponent_SilenceCue>()?.IsHushed == true;

        public override void MapComponentUpdate()
        {
            if (place == null) return;
            if (Find.CurrentMap != map || WorldRendererUtility.WorldSelected) { if (sounding) Quiet(); return; }
            long start = Stopwatch.GetTimestamp();
            sounding = true;
            float now = Time.realtimeSinceStartup;
            float dt = last < 0f ? 0f : Mathf.Clamp(now - last, 0f, 0.5f);
            last = now;
            StopTheDead();
            bool paused = Find.TickManager.Paused;
            if (now >= nextGround) { nextGround = now + GroundEvery; LookAtTheGround(); }
            SoundTheGround(dt, paused);
            if (now >= nextFollow) { nextFollow = now + FollowEvery; RM_Acoustics.FollowTheCamera(place); }
            if (!paused)
            {
                bool hushed = Hushed;
                Unseen(dt, hushed);
                if (CreaturesOn && now >= nextBeasts) { nextBeasts = now + BeastsEvery; Beasts(now, hushed); }
            }
            costMs += (Stopwatch.GetTimestamp() - start) * 1000.0 / Stopwatch.Frequency;
            costFrames++;
            if (RM_BiomeSoundLog.on) RM_BiomeSoundLog.Listen();
        }

        public override void MapRemoved()
        {
            Quiet();
            base.MapRemoved();
        }

        private void Quiet()
        {
            sounding = false;
            foreach (Ground g in grounds) { End(g); g.loudness = 0f; }
            answers.Clear();
            calling.Clear();
            last = -1f;
        }

        // ---- beasts ----

        private void Beasts(float now, bool hushed)
        {
            float passed = Mathf.Clamp(now - lastBeasts, 0f, 1f);
            lastBeasts = now;
            if (now >= nextKinds) { nextKinds = now + KindsEvery; WhoIsHere(); }
            if (hushed)
            {
                if (!wasHushed) { LastCry(); RM_BiomeSoundLog.Note("hush", ""); }
                wasHushed = true;
                answers.Clear();
                return;
            }
            if (wasHushed) RM_BiomeSoundLog.Note("hush-over", "");
            wasHushed = false;
            Alarms(now);
            for (int i = answers.Count - 1; i >= 0; i--)
            {
                Answer a = answers[i];
                if (now < a.at) continue;
                answers.RemoveAt(i);
                Pawn beast = ChooseCaller(a.kind, a.to);
                if (beast != null && pace.Take(now, false) && Call(beast, a.kind.voice, a.kind.voice.answer ?? a.kind.voice.call, "answer"))
                {
                    answersGiven++;
                    AskForAnswer(a.kind, beast, a.chance * 0.5f, now);
                }
            }
            float hour = GenLocalDate.DayPercent(map) * 24f;
            for (int i = 0; i < kindList.Count; i++)
            {
                Kind k = kindList[i];
                if (k.voice.meanSeconds <= 0f) continue;
                float every = RM_BiomeSoundKernel.KindInterval(k.voice.meanSeconds, k.beasts.Count, k.voice.HourWeight(hour));
                if (float.IsInfinity(every)) continue;
                k.wait -= passed / every;
                if (k.wait > 0f) continue;
                Pawn beast = ChooseCaller(k, null);
                if (beast == null) { k.wait = 0.25f; continue; }
                if (!pace.Take(now, false)) { k.wait = (0.5f + 2f * (float)random.NextDouble()) / every; continue; }
                k.wait = 0.5f + (float)random.NextDouble();
                if (Call(beast, k.voice, k.voice.call, "call")) AskForAnswer(k, beast, k.voice.answerChance, now);
            }
        }

        private void WhoIsHere()
        {
            foreach (Kind k in kindList) k.beasts.Clear();
            IReadOnlyList<Pawn> all = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < all.Count; i++)
            {
                Pawn p = all[i];
                if (!p.RaceProps.Animal && p.def.GetModExtension<RM_VoiceExtension>() == null) continue;
                if (!kinds.TryGetValue(p.def, out Kind k))
                {
                    k = new Kind { def = p.def, voice = RM_VoiceExtension.Of(p.def) };
                    k.wait = (float)random.NextDouble() * 0.6f;
                    kinds[p.def] = k;
                    kindList.Add(k);
                }
                k.beasts.Add(p);
            }
        }

        private static bool MayCall(Pawn p) => p != null && p.Spawned && !p.Dead && !p.Downed && p.Awake() && (!p.IsPsychologicallyInvisible() || CallsFromUnderSand(p)) && !p.Position.Fogged(p.Map);

        // Going under the sand makes a swimmer invisible; a voice that carries from there is not silenced by that.
        private static bool CallsFromUnderSand(Pawn p) => RM_VoiceExtension.Of(p.def).fromUnderSand && p.TryGetComp<RM_CompSandSwim>()?.Submerged == true;

        private Pawn ChooseCaller(Kind k, Pawn not)
        {
            some.Clear();
            someOutside.Clear();
            for (int i = 0; i < k.beasts.Count; i++)
            {
                Pawn p = k.beasts[i];
                if (p == not || !MayCall(p) || p.Map != map || !k.voice.fromUnderSand && p.TryGetComp<RM_CompSandSwim>()?.Submerged == true) continue;
                if (not != null && not.Spawned && !p.Position.InHorDistOf(not.Position, k.voice.answerReach)) continue;
                float outside = RM_Acoustics.OutsideBy(p.DrawPos);
                if (RM_BiomeSoundKernel.TooSoft(RM_Acoustics.FormAt(place, outside, k.voice.CarryOf(p)).gain)) continue;
                some.Add(p);
                someOutside.Add(outside);
            }
            int n = RM_BiomeSoundKernel.Choose(someOutside, random.NextDouble());
            return n < 0 ? null : some[n];
        }

        private void LastCry()
        {
            foreach (Kind k in kindList)
            {
                if (!k.voice.criesBeforeHush) continue;
                Pawn beast = ChooseCaller(k, null);
                if (beast != null && Call(beast, k.voice, k.voice.alarm, "alarm")) { alarms++; return; }
            }
        }

        /// <summary>This beast gives its alarm now, for a mechanic in which it warns or calls for help. On a map with no data it
        /// is the angry call of the base game.</summary>
        public static void CryAlarm(Pawn beast)
        {
            if (beast == null || !beast.Spawned || beast.Dead) return;
            RM_MapComponent_BiomeSound here = beast.Map.GetComponent<RM_MapComponent_BiomeSound>();
            if (here?.place == null || !CreaturesOn) { LifeStageUtility.PlayNearestLifestageSound(beast, s => s.soundAngry, null, null); return; }
            if (Find.CurrentMap != beast.Map || here.alarmed.TryGetValue(beast.thingIDNumber, out float again) && Time.realtimeSinceStartup < again) return;
            here.alarmed[beast.thingIDNumber] = Time.realtimeSinceStartup + AlarmAgain;
            RM_VoiceExtension voice = RM_VoiceExtension.Of(beast.def);
            if (here.Call(beast, voice, voice.alarm, "alarm")) here.alarms++;
        }

        private void AskForAnswer(Kind k, Pawn beast, float chance, float now)
        {
            if (k.beasts.Count < 2 || random.NextDouble() >= chance) return;
            answers.Add(new Answer { at = now + Mathf.Lerp(k.voice.answerSeconds.min, k.voice.answerSeconds.max, (float)random.NextDouble()), kind = k, to = beast, chance = chance });
        }

        private void Alarms(float now)
        {
            int tick = Find.TickManager.TicksGame;
            for (int i = 0; i < kindList.Count; i++)
            {
                Kind k = kindList[i];
                for (int j = 0; j < k.beasts.Count; j++)
                {
                    Pawn p = k.beasts[j];
                    if (!Alarmed(p, tick)) { if (alarmed.Count > 0) alarmed.Remove(p.thingIDNumber); continue; }
                    if (alarmed.TryGetValue(p.thingIDNumber, out float again) && now < again) continue;
                    if (!MayCall(p) || p.Map != map || !pace.Take(now, true)) continue;
                    alarmed[p.thingIDNumber] = now + AlarmAgain * (0.7f + 0.8f * (float)random.NextDouble());
                    if (Call(p, k.voice, k.voice.alarm, "alarm")) alarms++;
                }
            }
        }

        private static bool Alarmed(Pawn p, int tick)
        {
            if (p.mindState == null || !p.Spawned) return false;
            if (tick - p.mindState.lastHarmTick < 180 || p.InAggroMentalState) return true;
            JobDef job = p.CurJobDef;
            return job == JobDefOf.Flee || job == JobDefOf.FleeAndCower || job == JobDefOf.FleeAndCowerShort || job == JobDefOf.AttackMelee;
        }

        /// <summary>One call of one beast now. A sound that its voice does not name is the one of its race.</summary>
        public bool Call(Pawn beast, RM_VoiceExtension voice, SoundDef sound, string kind)
        {
            float pitch = beast.ageTracker.CurLifeStage.voxPitch, volume = beast.ageTracker.CurLifeStage.voxVolume;
            if (sound == null)
            {
                bool alarm = kind == "alarm";
                List<LifeStageAge> stages = beast.RaceProps.lifeStageAges;
                for (int i = beast.ageTracker.CurLifeStageIndex; i < stages.Count && sound == null; i++)
                {
                    sound = (alarm ? stages[i].soundAngry : null) ?? voice.call ?? stages[i].soundCall;
                    if (sound != null && sound != voice.call) { pitch /= stages[i].def.voxPitch; volume /= stages[i].def.voxVolume; }
                }
            }
            if (sound == null || sound.isUndefined) return false;
            SoundInfo info = SoundInfo.InMap(new TargetInfo(beast.Position, map));
            info.pitchFactor = pitch;
            info.volumeFactor = volume * voice.volume * RM_CreatureBehaviorsSettings.biomeCreaturesVolume;
            AudioSource source = Start(sound, info, voice.CarryOf(beast), kind, beast.def.defName + "#" + beast.thingIDNumber, out RM_SoundForm form);
            if (source == null) return false;
            calls++;
            if (form.far) farCalls++;
            calling.Add(new Calling { beast = beast, source = source, clip = source.clip });
            return true;
        }

        private static AudioSource Start(SoundDef sound, SoundInfo info, float carry, string kind, string who, out RM_SoundForm form)
        {
            RM_Acoustics.voiceCarry = carry;
            RM_Acoustics.lastSource = null;
            RM_BiomeSoundLog.kind = kind;
            RM_BiomeSoundLog.who = who;
            try { sound.PlayOneShot(info); }
            finally
            {
                RM_Acoustics.voiceCarry = 0f;
                RM_BiomeSoundLog.kind = RM_BiomeSoundLog.who = null;
            }
            form = RM_Acoustics.lastForm;
            return RM_Acoustics.lastSource;
        }

        /// <summary>A beast that dies or leaves takes its voice with it.</summary>
        private void StopTheDead()
        {
            for (int i = calling.Count - 1; i >= 0; i--)
            {
                Calling c = calling[i];
                if (c.source == null || !c.source.isPlaying || c.source.clip != c.clip) { calling.RemoveAt(i); continue; }
                if (c.beast.Spawned && !c.beast.Dead) continue;
                c.source.Stop();
                stoppedDead++;
                RM_BiomeSoundLog.Note("stopped", c.beast.def.defName + "#" + c.beast.thingIDNumber);
                calling.RemoveAt(i);
            }
        }

        // ---- the ground: wind and liquids ----

        private void LookAtTheGround()
        {
            if (grounds.Count == 0) return;
            float wind = map.windManager.WindSpeed;
            IntVec3 c = Find.CameraDriver.MapPosition;
            for (int i = 0; i < grounds.Count; i++)
            {
                Ground g = grounds[i];
                RM_GroundVoice v = g.voice;
                bool on = v.wind ? RM_CreatureBehaviorsSettings.biomeWindEnabled : RM_CreatureBehaviorsSettings.biomeLiquidsEnabled;
                float byWind = v.wind ? Mathf.Max(0f, v.byWind.Evaluate(wind)) * (1f - Mathf.Clamp01(shelter)) : 1f;
                if (!on || byWind <= 0f) { g.want = g.nearness = 0f; g.tones = RM_BiomeSoundKernel.AllTones; continue; }
                if (v.Everywhere) g.nearness = 1f; else Survey(g, c);
                g.want = byWind * g.nearness * v.volume * (v.wind ? RM_CreatureBehaviorsSettings.biomeWindVolume : RM_CreatureBehaviorsSettings.biomeLiquidsVolume);
                if (v.Loop) RM_BiomeSoundLog.Loop(v.sound, g.loudness, wind, g.nearness, g.tones);
            }
        }

        private void Survey(Ground g, IntVec3 c)
        {
            RM_GroundVoice v = g.voice;
            RM_GroundCount count = new RM_GroundCount(v.reach);
            int reach = Mathf.CeilToInt(v.reach);
            float nearest = float.MaxValue, weight = 0f;
            for (int blockX = -reach; blockX <= reach; blockX += LookEvery)
                for (int blockZ = -reach; blockZ <= reach; blockZ += LookEvery)
                {
                    // one cell of each block, another one each time: a fixed step would miss every wall of a house, or meet them all
                    int dx = blockX + random.Next(LookEvery), dz = blockZ + random.Next(LookEvery);
                    float d2 = dx * dx + dz * dz;
                    if (d2 >= v.reach * v.reach) continue;
                    IntVec3 at = new IntVec3(c.x + dx, 0, c.z + dz);
                    if (!at.InBounds(map)) continue;
                    float d = Mathf.Sqrt(d2);
                    bool match = Is(v, at);
                    count.Look(d, match);
                    if (!match) continue;
                    if (d < nearest) nearest = d;
                    float w = 1f - d / v.reach;
                    weight += w;
                    if (random.NextDouble() * weight < w) g.cell = at;
                }
            // of the wind: how much of what it meets is this; of a liquid: how near it is. The mean of some looks, as each sees a part.
            g.nearness = Mathf.Lerp(g.nearness, v.wind ? Mathf.Sqrt(count.Share) : count.Nearness, 0.35f);
            if (nearest == float.MaxValue) { if (g.nearness < 0.02f) g.nearness = 0f; return; }
            float outside = Mathf.Max(0f, nearest - 0.5f * Mathf.Min(Find.CameraDriver.CurrentViewRect.Width, Find.CameraDriver.CurrentViewRect.Height));
            g.tones = Mathf.Lerp(g.tones, RM_Acoustics.FormAt(place, outside, 1f).lowPass, 0.5f);
        }

        private bool Is(RM_GroundVoice v, IntVec3 c)
        {
            if (v.terrains != null && v.terrains.Contains(map.terrainGrid.TerrainAt(c))) return true;
            if (v.rock || v.buildings)
            {
                Building b = c.GetEdifice(map);
                if (b != null && (b.def.building?.isNaturalRock == true ? v.rock : v.buildings && b.def.building?.isNaturalRock != true && b.def.IsBuildingArtificial)) return true;
                if (v.rock && b == null && map.terrainGrid.TerrainAt(c).smoothedTerrain != null) return true;      // bare natural stone
            }
            return v.trees && c.GetPlant(map)?.def.plant.IsTree == true;
        }

        private void SoundTheGround(float dt, bool paused)
        {
            for (int i = 0; i < grounds.Count; i++)
            {
                Ground g = grounds[i];
                if (!g.voice.Loop)
                {
                    if (paused || g.want <= 0f) continue;
                    g.wait -= dt * g.nearness / Mathf.Max(0.5f, g.voice.meanSeconds);
                    if (g.wait > 0f) continue;
                    g.wait = 0.4f + 1.2f * (float)random.NextDouble();
                    // heard everywhere: it has no ground of its own that a look at the ground could have found
                    if (g.voice.Everywhere && !SomewhereNear(g.voice.reach, out g.cell)) continue;
                    SoundInfo at = SoundInfo.InMap(new TargetInfo(g.cell, map));
                    at.volumeFactor = g.voice.volume * (g.voice.wind ? RM_CreatureBehaviorsSettings.biomeWindVolume : RM_CreatureBehaviorsSettings.biomeLiquidsVolume);
                    Start(g.voice.sound, at, 1f, g.voice.wind ? "wind" : "liquid", map.terrainGrid.TerrainAt(g.cell).defName, out _);
                    continue;
                }
                g.loudness = Mathf.MoveTowards(g.loudness, g.want, dt / FadeSeconds);
                if (g.loudness < 0.004f && g.want <= 0f) { End(g); continue; }
                if (g.loop == null || g.loop.Ended) g.loop = g.voice.sound.TrySpawnSustainer(SoundInfo.OnCamera(MaintenanceType.PerFrame));
                if (g.loop == null) continue;
                g.loop.Maintain();
                // the place is ambience: it follows the game's own slider for ambience, though its def is a plain loop
                g.loop.info.volumeFactor = g.loudness * Prefs.VolumeAmbient / Mathf.Max(0.05f, Prefs.VolumeGame);
                RM_Acoustics.SetLoopTones(g.voice.sound, g.tones);
            }
        }

        private static void End(Ground g)
        {
            if (g.loop != null && !g.loop.Ended) g.loop.End();
            g.loop = null;
        }

        private bool SomewhereNear(float reach, out IntVec3 cell)
        {
            IntVec3 c = Find.CameraDriver.MapPosition;
            for (int i = 0; i < 12; i++)
            {
                double a = random.NextDouble() * Math.PI * 2;
                float d = reach * (float)random.NextDouble();
                cell = c + new IntVec3((int)(Math.Cos(a) * d), 0, (int)(Math.Sin(a) * d));
                if (cell.InBounds(map)) return true;
            }
            cell = IntVec3.Invalid;
            return false;
        }

        // ---- the unseen ----

        private void Unseen(float dt, bool hushed)
        {
            for (int i = 0; i < place.unseen.Count; i++)
            {
                RM_UnseenVoice v = place.unseen[i];
                if (v.living ? !CreaturesOn || hushed : !RM_CreatureBehaviorsSettings.biomeWindEnabled) continue;
                float weight = v.hours == null ? 1f : v.hours.Evaluate(GenLocalDate.DayPercent(map) * 24f);
                if (weight <= 0f || !v.wind.Includes(map.windManager.WindSpeed) || !v.living && shelter > 0.5f) continue;
                unseenWait[i] -= dt * weight;
                if (unseenWait[i] > 0f) continue;
                unseenWait[i] = v.meanSeconds * (0.5f + (float)random.NextDouble());
                if (!SomewhereOutside(v.outside, out IntVec3 cell)) continue;
                SoundInfo at = SoundInfo.InMap(new TargetInfo(cell, map));
                at.volumeFactor = v.volume * (v.living ? RM_CreatureBehaviorsSettings.biomeCreaturesVolume : RM_CreatureBehaviorsSettings.biomeWindVolume);
                Start(v.sound, at, v.carry, "unseen", "", out _);
            }
        }

        private bool SomewhereOutside(FloatRange outside, out IntVec3 cell)
        {
            CellRect r = Find.CameraDriver.CurrentViewRect;
            for (int i = 0; i < 12; i++)
            {
                double a = random.NextDouble() * Math.PI * 2;
                float d = Mathf.Lerp(outside.min, outside.max, (float)random.NextDouble());
                cell = r.CenterCell + new IntVec3((int)(Math.Cos(a) * (d + r.Width * 0.5f)), 0, (int)(Math.Sin(a) * (d + r.Height * 0.5f)));
                if (cell.InBounds(map) && !r.Contains(cell)) return true;      // zoomed out, that far can still be in the picture
            }
            cell = IntVec3.Invalid;
            return false;
        }

        // ---- for the tests (jawa/static_call) ----

        private static RM_MapComponent_BiomeSound Here => Find.CurrentMap?.GetComponent<RM_MapComponent_BiomeSound>();

        public static string State()
        {
            RM_MapComponent_BiomeSound h = Here;
            if (h?.place == null) return "{\"place\":false}";
            string g = "";
            foreach (Ground x in h.grounds)
                g += (g == "" ? "" : ",") + "{\"sound\":\"" + x.voice.sound.defName + "\",\"loudness\":" + x.loudness.ToString("0.###") + ",\"want\":" + x.want.ToString("0.###")
                    + ",\"nearness\":" + x.nearness.ToString("0.###") + ",\"tones\":" + x.tones.ToString("0") + ",\"playing\":" + (x.loop != null && !x.loop.Ended ? "true" : "false") + "}";
            int beasts = 0, can = 0;
            foreach (Kind k in h.kindList) foreach (Pawn p in k.beasts) { beasts++; if (MayCall(p)) can++; }
            return "{\"place\":true,\"biome\":\"" + h.map.Biome.defName + "\",\"wind\":" + h.map.windManager.WindSpeed.ToString("0.###") + ",\"hour\":" + (GenLocalDate.DayPercent(h.map) * 24f).ToString("0.##") + ",\"hushed\":" + (h.Hushed ? "true" : "false")
                + ",\"calls\":" + h.calls + ",\"farCalls\":" + h.farCalls + ",\"alarms\":" + h.alarms + ",\"answers\":" + h.answersGiven + ",\"stoppedDead\":" + h.stoppedDead
                + ",\"kinds\":" + h.kindList.Count + ",\"beasts\":" + beasts + ",\"mayCall\":" + can + ",\"msPerFrame\":" + (h.costFrames == 0 ? 0 : h.costMs / h.costFrames).ToString("0.#####")
                + ",\"frames\":" + h.costFrames + ",\"filters\":" + RM_Acoustics.filtersAdded + ",\"padded\":" + RM_Acoustics.paddedClips + ",\"unreadable\":" + RM_Acoustics.unreadableClips
                + ",\"loops\":" + RM_Acoustics.LastingCount + ",\"grounds\":[" + g + "]}";
        }

        /// <summary>The beast with this id calls now (kind: call, answer, alarm).</summary>
        public static string CallNow(int thingId, string kind)
        {
            RM_MapComponent_BiomeSound h = Here;
            Pawn p = null;
            if (h?.place != null) foreach (Pawn q in h.map.mapPawns.AllPawnsSpawned) if (q.thingIDNumber == thingId) p = q;
            if (p == null) return "no such beast on this map";
            if (!MayCall(p)) return "this beast may not call now";
            RM_VoiceExtension v = RM_VoiceExtension.Of(p.def);
            return h.Call(p, v, kind == "alarm" ? v.alarm : kind == "answer" ? v.answer ?? v.call : v.call, kind) ? "called" : "no sound started";
        }
    }
}
