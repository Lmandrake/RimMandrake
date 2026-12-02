// JawaBenchTpsLifecycle.cs - which GAME a measurement belongs to (BRIDGE_TPS_REVIEW2_FIXES_1, MUST 6).
//
// ⛔ NO Verse, NO UnityEngine, NO HarmonyLib: compiled into the companion AND the offline harness. The
// sampler's Root.Update prefix passes the current Game object and whether it is Playing; this decides
// the menu/game transitions and the GAME-scoped labels.

using System;

namespace JawaBench.BridgeTools
{
    internal sealed class JawaBenchTpsLifecycle
    {
        internal enum Event { None, Menu, Game }

        /// <summary>A load request older than this (monotonic seconds) never labels a game: a failed load must not
        /// name a new game started much later. Map generation of a large save stays well inside it.</summary>
        internal const double LoadRequestTtlSeconds = 1200;

        private sealed class GameIdentity
        {
            internal readonly WeakReference<object> Game;
            internal readonly string SaveName;
            internal readonly bool SaveUnknown;

            internal GameIdentity(object game, string saveName, bool saveUnknown)
            {
                Game = new WeakReference<object>(game);
                SaveName = saveName;
                SaveUnknown = saveUnknown;
            }
        }

        private volatile GameIdentity _identity = new GameIdentity(null, "", false);
        internal bool InMenu;
        private string _pendingLoad;
        private double _pendingAt;
        /// <summary>The save the CURRENT game was loaded from ("" = new game, or not known). Game-scoped.</summary>
        internal string SaveName => _identity.SaveName;
        /// <summary>True when a load request was pending as this game arrived and was older than the TTL (the game may be
        /// that load, a slow cold load, or a new game) or carried no name: its save is NOT known. The campaign gate reads this.</summary>
        internal bool SaveUnknown => _identity.SaveUnknown;
        /// <summary>Is this the game object the lifecycle last entered? False = it never saw this game (sampler off,
        /// faulted or not yet Playing), so SaveName says nothing about it.</summary>
        internal bool ReadSave(object game, out string saveName, out bool saveUnknown)
        {
            var identity = _identity;
            saveName = identity.SaveName;
            saveUnknown = identity.SaveUnknown;
            return game != null && identity.Game.TryGetTarget(out var tracked) && ReferenceEquals(game, tracked);
        }
        /// <summary>Seconds spent in SaveGame during the current game. Game-scoped.</summary>
        internal double SaveTotal { get; private set; }
        /// <summary>1, 2, ... per game entered in this process: rows carry it so a reader never joins two games.</summary>
        internal int GameSeq { get; private set; }
        private readonly JawaBenchTpsStages _stages;

        internal JawaBenchTpsLifecycle(JawaBenchTpsStages stagesToReset) { _stages = stagesToReset; }

        /// <summary>GameDataSaveLoader.LoadGame only QUEUES a load (decompiled 1.6): this is a request, consumed by
        /// the next game that reaches Playing within the TTL, never a fact about the current game.</summary>
        internal void OnLoadRequested(string name, double now) { _pendingLoad = name ?? ""; _pendingAt = now; }

        internal void OnSave(double seconds) { if (seconds > 0) SaveTotal += seconds; }

        private void GameBoundary()
        {
            SaveTotal = 0;
            _stages?.Reset();          // attribution totals and worst ticks never cross a game boundary
        }

        internal Event OnFrame(object game, bool playing, double now)
        {
            if (game == null || !playing)
            {
                if (!InMenu && game == null)
                {
                    InMenu = true;
                    _identity = new GameIdentity(null, "", false);
                    GameBoundary();
                    return Event.Menu;
                }
                return Event.None;
            }
            if (!ReadSave(game, out _, out _))
            {
                InMenu = false;
                GameSeq++;
                bool fresh = _pendingLoad != null && now - _pendingAt <= LoadRequestTtlSeconds;
                var saveName = fresh ? _pendingLoad : "";
                bool saveUnknown = _pendingLoad != null && (!fresh || _pendingLoad.Trim().Length == 0);
                _pendingLoad = null;
                GameBoundary();
                _identity = new GameIdentity(game, saveName, saveUnknown);
                return Event.Game;
            }
            return Event.None;
        }
    }
}
