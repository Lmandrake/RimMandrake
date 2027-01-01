using System;
using RimMandrake.Utinni.Antiquities;

// Plays worlds on the mod's own supply. The argument is a file of lines, and each line but `rules` and `world` prints one number:
//   rules world ruinMin ruinMax vaultMin vaultMax vaultsInWorld tradeMax
//   world SEED               a new world
//   ruin|vault KEY LYING   a new map of a place, with LYING pieces there already -> the pieces laid
//   leave KEY UNREAD         its map goes away -> 0
//   trader                   a trader's stock is made -> 1 when a piece may be in it
//   came 0|1                 a piece came from elsewhere (1: bought) -> 0
//   given                    -> all pieces that the world has given
internal static class Program
{
    private static int Main(string[] args)
    {
        var r = new SupplyRules();
        var s = new PieceSupply();
        var rng = new Random(0);
        foreach (string line in System.IO.File.ReadAllLines(args[0]))
        {
            string[] f = line.Split(' ');
            switch (f[0])
            {
                case "rules":
                    r.world = int.Parse(f[1]); r.ruinMin = int.Parse(f[2]); r.ruinMax = int.Parse(f[3]); r.vaultMin = int.Parse(f[4]);
                    r.vaultMax = int.Parse(f[5]); r.vaultsInWorld = int.Parse(f[6]); r.tradeMax = int.Parse(f[7]);
                    break;
                case "world": s = new PieceSupply(); rng = new Random(int.Parse(f[1])); break;
                case "ruin":
                case "vault":
                    Console.WriteLine(s.Arrive(r, f[1], f[0] == "vault" ? SiteKind.Vault : SiteKind.Ruin, int.Parse(f[2]),
                        () => (float)rng.NextDouble()));
                    break;
                case "leave": s.Leave(f[1], int.Parse(f[2])); Console.WriteLine(0); break;
                case "trader": Console.WriteLine(s.TraderMayHold(r) ? 1 : 0); break;
                case "came": s.Came(f[1] == "1"); Console.WriteLine(0); break;
                case "given": Console.WriteLine(s.Given); break;
                default: Console.Error.WriteLine("unknown line: " + line); return 2;
            }
        }
        return 0;
    }
}
