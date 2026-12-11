# Utility creatures: two working beasts, the digger and the feller

Powerful working animals, each with a nature: left alone they now and then work what is near them, both ways; trained,
they take one drag for a big, rough job and do it much faster than a colonist.

## his words

- 2026-12-05 5:21 PM PST (OWNER:1796520107795814366) “3+4. These are powerful beasts, otherwise why bother? One command could be to "clear an area of trees" or "dig a big pit." It is not intended to be refined work, that is for colonists. Left unpenned and neglected, they mostly are peaceful and benign but occasionally go "work" something unintended because it is nearby, wanted or no. So the digger should be penned on non-diggable ground, and the feller away from fellable trees, or else give it a penned area of the map to surrender to its nature. They should also each be given a natural "consequence" of their behavior: the tree-feller occasionally poops out a baby tree of the kind it felled recently, to slowly replant them. And the digger occasionally fills in a pit given the raw materials that dump out of a pit when dug. That's their nature: both up and down, plus and minus. The colonists command them in a way to achieve meaningful change, with control, training, forethought in access control.”
- 2026-12-05 5:22 PM PST (OWNER:1796520133053919133), on what the digger digs by itself: “Both 2 + 3”
- 2026-11-28 11:01 PM PST (OWNER:1795936242449803640, typed on the card about an unfinished order): “(2) and this makes using the animals more expensive than typical colonists: both the individual clicking and the possibility it isn't carried out. Plus the animal requires training and maintenance. So why ever do it? Because the animals should be exceptional at their tasks. Much faster and start at essentially a very high level compared to colonists. That's the balance.”
- 2026-11-28 12:20 AM PST (OWNER:1795854059200685877) “3+1 and also standard mountain-type mining. But this will be different for specific species of animals, these are just the meta-rules as an example. We will need to spec out many, many kinds of utility animals and their idiosyncratic behavior together.”
- 2026-11-27 9:58 PM PST (OWNER:1795845538111727449) “Digging animals don't use shovels, they have them built-in. They should naturally dig by themselves as they desire. The training allows players to induce them to work where desired. They never need a shovel.”

## does

- [leaf:two_beasts] A player meets the digger and the feller as two new animals, each with a look of its own, living wild in a home biome of its own, and can tame each.
- [leaf:trained_command] A player sees the command button only on a digger or feller that has learned its new trainable on the Animals tab, which sits after Obedience.
- [leaf:clear_trees] A player drags over a stand of trees once, and the trained feller fells every tree in it, one after another, far faster than a colonist could, leaving the wood a colonist's felling leaves, and is then free.
- [leaf:dig_pit] A player drags the footprint of a pit once, and the trained digger digs it into a real pit with its spoil, far faster than a colonist could: an uneven area is dug level with its deepest square, a level area goes one level down, and the digger is then free.
- [leaf:refused_at_drag] A player who drags a command that the animal cannot carry out sees it refused at the drag, with the reason on screen, and no order is left waiting.
- [leaf:given_up] A player whose animal is interrupted mid-command sees that it gave the command up, can read why, and finishes the rest by dragging again; a save and a load does not interrupt it.
- [leaf:digger_nature] A player sees a digger near it, loose or penned, now and then dig a pit outside the home area, mine natural rock, or fill a pit back in with the spoil that lies near it, and can trace each act to that digger.
- [leaf:feller_nature] A player sees a feller near trees, loose or penned, now and then fell one, wanted or not, and now and then leave a sapling of a kind it felled recently on ground where that tree can grow, and can trace each act to that feller.
- [leaf:pen_holds] A player who pens a digger on ground it cannot dig, or a feller away from trees, sees it work nothing there, and a player who pens one on wild ground sees that ground slowly change to its nature.
- [leaf:settings] A player can switch off the commands and each animal's nature in Mod Settings, tune how often each nature acts, and keep playing with every switch off.
- [leaf:whole_utility] A player keeps a trained digger and a trained feller through a working season, commands each on big jobs, lives with their natures and their pens, reloads mid-way and commands both again, and the colony ends the season changed as he meant.

## does not

- No droid work orders: droids belong to the droid mod (OWNER:1795854061455867739).
- No shovel for a digging animal (OWNER:1795845538111727449).
- No standing work area, no queue of commands, no command that survives a break (OWNER:1796536263089556438).
- No Odyssey Dig trainable on our digger: its ordered work is the pit, its rock mining only its nature (R_NO_VANILLA_DIG).
- No refined work: a dig deeper than a colonist's stays with machines, and plants that are not trees stay with colonists.

## calls that an agent made, which you can undo

- The flagship showcase is `the_big_jobs`: both trained animals clear a stand and dig a pit by one drag each, beside a
  colonist doing the same, with a refusal and a give-up in the same yard (the Designer, Evidence-for-Ask).
- A pit footprint with any cell that cannot be dug is refused whole, with the reason (R_FOOTPRINT_REFUSED_WHOLE).
- The sign of an unordered act: a short text over the animal at the act, an inspect line on the changed cell or thing
  naming the animal, and the animal's own inspect line naming its last own act; no letter (R_SIGN_BOTH_WAYS).
- An unordered dig is one dig step on one cell; a refill raises one pit cell one level with one heap of spoil.

## still with him

- The look, name and home biome of each species: one design sitting per species, as he said (OWNER:1796520119857652043).
  The behaviour above does not wait for it; the art and the roster do.

## later

- Further species, each specified with him (OWNER:1795854059200685877).
