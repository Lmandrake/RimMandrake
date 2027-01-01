# The word of a thing: the contract

Property carries word about things that people see. Another mod says which things, and who wants to hear of them.
This page is the one home of that contract. The code is `Source/Word/RM_WordOfAThing.cs` (the contract),
`Source/Word/RM_GameComponent_Word.cs` (who notices) and `Source/Kernel/RM_WordKernel.cs` (the rules).

## What the other mod does

It calls this method once, when the game starts:

`RM_WordOfAThing.Declare(key, things, who, covers, seen, arrived)`

- `key`: the name of the topic in the save. Never change it.
- `things`, `who`: two short texts for the settings screen of Property ("beskar", "the Mandalorians").
- `covers(thing)`: true when this thing, where it is now, is one that they want to hear of. Leave out here what they do not
  want: BeskarArmorer leaves out what the Armorer forged for the clan, and what a guest of a quest wears.
- `seen(things, tick)`: somebody noticed these things now. It may be null. A stack can be split or joined before the word arrives.
  A mod that must know a stack again marks it here, with a comp of its own.
- `arrived(things, tick, sentence)`: the word is there. `things` are those that were noticed and still exist. `tick` is the tick
  when they were noticed. `sentence` says how it was heard: "You were seen wearing it in Mos Eisley."

Every type in the contract is the game's or .NET's own. So the other mod can compile against `RimMandrakeProperty.dll` and still load
without it: it asks `GenTypes.GetTypeInAnyAssembly("RimMandrake.Property.RM_WordOfAThing")` first, and keeps the call in a method of its
own (`[MethodImpl(MethodImplOptions.NoInlining)]`). The example is `src/RimUtinni/BeskarArmorer/Source/ClaimWord.cs`. Without Property
there is no word.

## What starts a word

Three events, and no other:

1. **Town.** One of the clan wears the thing, or has it open in the hand, in a town. A caravan that stands at a settlement it can visit is in
   a town. On the map of a town, somebody who lives there must see it: awake, near, in line of sight, and not at war with the clan.
   A town is a settlement, a place that keeps its own law, or any other place on the ground that belongs to a people at peace with the clan.
2. **Trader.** The one who deals wears the thing, or has it open in the hand, when the trade window opens.
3. **Offer.** The thing is put up for sale in the trade window, by any count. It does not matter whether the sale is made, refused or taken back.

These start nothing: wearing the thing anywhere else, a fight, a store at home, a pack, looting, a gift, and a trader who stands near with whom
nobody deals. A voice on the comms does not see what the speaker wears. An offer over the comms is heard.

A quest lodger is not one of the clan. The same thing is not noticed again while a word about it is on its way.

## What Property does

- It tells the player at that moment, in one line: "The trader looks a long time at the helmet on Kik." There is no meter.
- It waits. `wordDelayDays` in the Mod Settings is the time, one day by default. `wordEnabled` turns all of it off, and forgets the words on their way.
- It saves the words that are on their way. A word of a mod that is gone is dropped in silence.
- It decides nothing about what happens then. That is the other mod's affair.

## Who uses it

| topic | who wants to hear | mod |
|---|---|---|
| `beskar` | the Mandalorians | `src/RimUtinni/BeskarArmorer` |

Tests: `src/RimMandrake/Utils/selftest_property_fabric.py` (the rules), `src/RimMandrake/Utils/selftest_word_contract.py` (both sides keep the
contract), `src/RimUtinni/BeskarArmorer/prove_beskar_claim.py` (live).
