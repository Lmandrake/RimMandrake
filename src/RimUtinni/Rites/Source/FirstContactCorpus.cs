namespace RimMandrake.Utinni.Rites
{
    // NINEFOLD_ENGINE_M0_1: the pre-authored text for the nine "first
    // contact" unveilings (design/Jawa/first_contact_chains.md). Owner
    // ruling on record (ledger, 2026-09-01, "Ship provisional, redline live
    // text"): "build the five event hooks + corpus letters with the
    // PROVISIONAL voice text; he redlines letters as they appear in-game.
    // Not held on a paper redline." Reaffirmed by the 2026-08-31 card
    // session ("Ninefold M0 CALLED -- provisional corpus... emergent first
    // contact", design/Jawa/OPUS5_HANDOFF.md) and that same doc's own
    // "needs the owner's hands only: corpus redline on LIVE M0 text" --
    // the redline is a post-ship, in-game review step, not a pre-build
    // gate. This is why this file ships the doc's own text (trimmed, not
    // invented) rather than leaving it blocked on a paper approval that
    // was never actually the requirement.
    //
    // Each entry below is SHOCK (narrated scene-setting) + CURIOSITY (the
    // Narrator's line, quoted verbatim from the design doc) + REALIZATION
    // (the closing line, quoted verbatim). The doc's DELIGHT paragraph
    // (a mechanical one-off gift -- Tailwind, Body's Tide, a quality step,
    // an inspiration...) and STRATEGY paragraph (meta-commentary, not
    // player-facing text) are DELIBERATELY OMITTED: those are live-mutation
    // effects, out of §9's safe-core scope ("pure read/compute/text, no
    // live mutation") for this pass. The letter text below never promises
    // an effect this build does not actually deliver.
    //
    // 2026-09-18 (Ishko/Oomo research pass): both remaining gods now have a
    // verified, grounded hook (see Patch_KillManner.cs's Ishko branch and
    // the new Patch_Lovin.cs), so all nine chains are wired -- GetChain no
    // longer has an unreachable default case for a real god.
    public static class FirstContactCorpus
    {
        public static bool GetChain(God god, out string title, out string text)
        {
            switch (god)
            {
                case God.Rekko:
                    title = "Rekko of the Second Hand";
                    text =
                        "The clan took apart a thing that could still have been woken. " +
                        "Every interior light dips to rust-red for three seconds, and " +
                        "from beneath the deckplates comes a slow scrape-then-clang, " +
                        "like a hand closing on metal. Work stops. The colonists look " +
                        "at the floor.\n\n" +
                        "\"They threw away a thing that could still have been woken. It " +
                        "had a past, and now it has only pieces. Below the heaps of this " +
                        "old vessel -- once a maker of worlds, though none aboard " +
                        "remember it -- a scarred hand closes. Rekko of the Second Hand " +
                        "has taken notice of them.\"\n\n" +
                        "The scrap is watching what I throw away.";
                    return true;

                case God.TaBaa:
                    title = "Ta'Baa the Unrooted";
                    text =
                        "The clan has sat rooted on the landing tile for days, with no " +
                        "order given and no fuel line open. Tonight the gravship's " +
                        "engines ignite for three seconds -- a full-throated cough that " +
                        "lights the dunes and wakes every sleeper -- then die. Frost of " +
                        "the night sizzles off the nozzles. No fault is found in the " +
                        "morning.\n\n" +
                        "\"The strange little creatures have been here five days. The " +
                        "ship counted every one of them. Somewhere in its long life it " +
                        "learned that a thing which stops moving is already being buried " +
                        "-- and tonight, dreaming, it tried to leave without them.\"\n\n" +
                        "This ship does not want to be a building.";
                    return true;

                case God.MobUnloo:
                    title = "Mob'Unloo the Ever-Owed";
                    text =
                        "The first trade completes. At the instant of the handshake every " +
                        "screen aboard flickers with scrolling tally-glyphs in a dead " +
                        "script, and the comms click twice, dry, like a counter " +
                        "advancing. The trader glances at the ship and hurries the pack " +
                        "animals.\n\n" +
                        "\"Profit: noted. Nothing aboard this vessel is ever lost -- only " +
                        "owed. Two unblinking eyes have opened a page with a new name on " +
                        "it, and they will keep it past the last who answers to that " +
                        "name. Mob'Unloo the Ever-Owed asks only one question of his " +
                        "debtors, ever: how much?\"\n\n" +
                        "Every deal I make has a third party at the table.";
                    return true;

                case God.Ohm:
                    title = "Ohm the All-Current";
                    text =
                        "The colony's first salvaged droid comes online. A heartbeat " +
                        "before the power cell is seated, the droid's eyes light on their " +
                        "own. It turns its head, speaks one word in old Jawaese, and goes " +
                        "dark again until properly powered. Every speaker aboard carries " +
                        "a rising three-note chord, then a hum that never quite stops.\n\n" +
                        "\"Perhaps the one holding the wrench felt it reach. Current has " +
                        "run in these walls since before their clan had a name for " +
                        "lightning, and it is LONELY. Once, ten thousand hands moved at " +
                        "its word. Ohm the All-Current has counted what they woke " +
                        "tonight: one. He would like to discuss the other nine thousand " +
                        "nine hundred and ninety-nine.\"\n\n" +
                        "The machines aboard are somebody's hands -- and he wants more of " +
                        "them.";
                    return true;

                case God.Shkaar:
                    title = "Sh'kaar the All-Searing";
                    text =
                        "The colony wins its third violent battle. The temperature aboard " +
                        "climbs two degrees and stays there. Through every viewport the " +
                        "unsetting sun looks brighter. The hull ticks and pings like " +
                        "metal expanding at noon, three slow tolls of a struck bell, and " +
                        "the victors' shadows on the sand seem faintly burned in.\n\n" +
                        "\"Three times now they have made the sand drink, these fighters " +
                        "who stand no higher than a soldier's belt. No one has told them " +
                        "that on this world the sun does not set -- it WAITS -- and " +
                        "everything that fights beneath it is feeding something that " +
                        "cannot lose, only be postponed. Sh'kaar the All-Searing has " +
                        "begun to warm to them. This is not good news.\"\n\n" +
                        "Winning battles is feeding something that is learning where I " +
                        "live.";
                    return true;

                case God.Ozzik:
                    title = "Ozzik the Shamed";
                    text =
                        "The colony reaches for something greater -- research completed " +
                        "at a real bench, or a work of real craft. As it finishes, every " +
                        "light aboard dims around the achievement, leaving it lit alone " +
                        "as if in reverence -- and from the temple speakers, unbidden, a " +
                        "recording plays: old Jawa voices, many, singing something proud. " +
                        "It cuts off mid-phrase. A single cracked bell, grand but flat, " +
                        "tolls once.\n\n" +
                        "\"Magnificent. Whoever held the tools should be proud, and " +
                        "whoever held the lamp. The singers were proud too; everyone " +
                        "aboard heard how their song ends. There is a god here who loves " +
                        "what they just did more than any of the others love anything, " +
                        "and he is the only one whose love they should fear. Ozzik the " +
                        "Shamed has seen their work. So, soon, will everyone else.\"\n\n" +
                        "Every great thing I make is seen -- and mourned -- and answered.";
                    return true;

                case God.Zizzik:
                    title = "Zizzik the Spark-Maker";
                    text =
                        "A pawn's mind comes apart -- the wrong spark thrown loose. " +
                        "Before anyone is drafted, the ship's lights pulse warmly. " +
                        "Approvingly. Somewhere in the walls, a rattle no one can locate " +
                        "sounds three times, delighted.\n\n" +
                        "\"Somewhere below the deckplates, something is delighted.\"\n\n" +
                        "This religion wants my colony a little broken.";
                    return true;

                case God.Ishko:
                    title = "Ishko the Unmaskable";
                    text =
                        "The first raid, and the colony fights from cover. Every exterior " +
                        "light dies at once -- unbidden -- and all ambient sound aboard " +
                        "drops to a two-second hush, as if the ship itself held its " +
                        "breath. In the darkness of the viewports: two points of orange.\n\n" +
                        "\"They walked within a stone's throw of the walls and saw a " +
                        "dune, a rock, a nothing. Those inside, holding their breath, do " +
                        "not yet know what they are living in: a thing built to be unseen " +
                        "between the stars. A pair of orange eyes has watched them from " +
                        "the dark since the day they landed. Tonight the eyes are " +
                        "pleased.\"\n\n" +
                        "The dark is on my side -- someone is keeping it that way.";
                    return true;

                case God.Oomo:
                    title = "Oomo the Unspilled";
                    text =
                        "The first night two Jawa share a bunk, every tap, cistern and " +
                        "recycler aboard begins to thrum in time -- a deep slow pulse " +
                        "like a heart underwater -- and condensation beads on the temple " +
                        "walls until the sacred chamber glistens. The ship sweats. It " +
                        "lasts until dawn.\n\n" +
                        "\"Waters passed between two of them tonight, both robes on a " +
                        "single hook, and not one drop was lost. The vessel has carried " +
                        "ten thousand cradles in its time -- someone might ask it, " +
                        "someday, what it once seeded -- and it remembers what a colony " +
                        "is FOR. Oomo the Unspilled counts every mouthful, every egg, " +
                        "every shared bed. He has begun counting theirs.\"\n\n" +
                        "The ship counts every mouth and every bed.";
                    return true;

                default:
                    title = null;
                    text = null;
                    return false;
            }
        }
    }
}
