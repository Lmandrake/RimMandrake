# How to fold finds into your biome

Your page in `biomes/` lists what folds in and how often. State it in the `<modExtensions>` of your BiomeDef; write no code.
The shared engine (`src/RimMandrake/EnvironmentalHazards`, `RM_FoldedFinds.cs`) rolls it when a map is made: the same world and tile
always give the same finds. The world map shows nothing before the landing; the letter at the landing tells of what is on the map.
A worked example is `src/RimMandrake/Stillsand/Defs/BiomeDefs/RM_Stillsand_Biome.xml`.
```xml
<li Class="RimMandrake.EnvironmentalHazards.RM_FoldedFindsExtension">
  <finds>
    <li>
      <name>broken rock</name>                 <!-- the roll is made from it: a new name moves the find to other tiles -->
      <chance>0.02</chance>                    <!-- 1 map in 50 of the tiles that can take it; 1 = every map -->
      <replaces><li>Mountain</li></replaces>   <!-- a plain shape of the tile that it may take the place of -->
      <ground><minHilliness>SmallHills</minHilliness><river>Never</river></ground>
      <kinds>                                  <!-- one kind is drawn, by weight, of those that fit the tile -->
        <li MayRequire="mandrake.rm.tilefeatures">
          <mutator>RM_RockRidge</mutator><weight>8</weight>
          <landingText>One long ridge of rock crosses this land and cuts it in two.</landingText>
        </li>
        <li><mutator>TerraformingScar</mutator><weight>1</weight></li>
      </kinds>
    </li>
  </finds>
</li>
```

- `ground` (of a find, or of one kind): `minHilliness`, `maxHilliness`, `temperature` (`20~60`), `river` and `shore` (`Only` or `Never`).
- `notWith`: tile mutators that the find never stands with. `silent` (true): the letter says nothing; use it for what is on every map.
- `besideAMark` (true): the find may stand on a tile with a called-out mark. Say it only when it leaves the mark's place whole.
- `landingText` on the kind, else on the find, else the mutator's own description. Say what is there now, in plain words.
- The mutator's own limits hold (hills, river, road, coast, temperature). Its list of biomes does not: your def is the permission.
- Two finds that share a category, or of which one removes a gen step of the other, never stand together; the first in your list
  wins. The tile's own mutators win over every find, except a shape that you name in `replaces`.
- No mutator makes it, or its def takes away what your biome keeps (`Dunes` removes ruins): write a TileMutatorDef of your own.
- A mutator of a mod that yours does not need: `MayRequire` on the kind. The other kinds share the weight of one that is absent or off.
- A mutator of ours names in its own def, in an `RM_FoldSwitchesExtension`, the Mod Settings that take away what it makes (example:
  `RM_SaltPlains`; empty for none). With one of them off it is not rolled. The selftest goes red for a def that lacks it.
- A gen step of your biome may clear what a find makes (the Stillsand removes every rock). The live proof goes red for that.

Before you land, in the engine's folder: `selftest_folded_finds.py`; in a game `prove_folded_finds_live.py --biome <yours>`, also with `--off`.
