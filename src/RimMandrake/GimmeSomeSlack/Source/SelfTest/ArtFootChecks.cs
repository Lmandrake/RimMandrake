// RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULTS_OF_2026_12_14, his sitting of 2026-12-14 at 11:18 PM PST: "Power cord goes RIGHT
// into a lamp midsection rather than underneath its base as intended." (picture:
// design/RimMandrake/validation_holding/gss_sitting_20261214/cord_into_lamp_midsection.png, a Scrapper standing lamp fed by
// a pole's drop wire). For each standing lamp look the mod ships, the floor cord's end and the pole drop wire's end must lie
// at the middle of the drawn base (Core/ArtFoot.cs), measured from the shipped picture, its draw size and its draw offset.
//
// The reading: |end - base middle| in cells. It works at 0 (the end under the middle of the plate); it fails at
// |base middle| (the end at the footprint centre, on the stem: his picture). The verdict follows two_readings.py's rule:
// PASS within the third of the way nearest 0, FAIL within the third nearest the stem, UNDECIDED between (then a look decides).
// The instrument's controls (a drawn stem on a plate, a solid block, an empty picture) and a planted mid-stem end run first.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class ArtFootChecks
    {
        private static void Check(bool ok, string msg) => Program.Check(ok, "art foot: " + msg);

        /// <summary>two_readings.py's rule (CLEAR_SIDE = 1/3) for one reading between `works` and `fails`.</summary>
        internal static string Decide(double reading, double works, double fails)
        {
            if (double.IsNaN(reading) || fails == works) return "UNREAD";
            double place = (reading - works) / (fails - works);
            if (place <= 1.0 / 3) return "PASS";
            if (place >= 2.0 / 3) return "FAIL";
            return "UNDECIDED";
        }

        private static ArtBase Synthetic(int w, int h, Func<int, int, bool> opaque) => ArtFoot.Measure(opaque, w, h, 1, 1, 0);

        private static void Instrument()
        {
            // a 4 px stem from row 4 to 47 on a 30 px plate from row 48 to 60, in a 64 px picture drawn one cell
            ArtBase lamp = Synthetic(64, 64, (x, y) => (y >= 4 && y < 48 && x >= 30 && x < 34) || (y >= 48 && y <= 60 && x >= 17 && x < 47));
            double want = 0.5 - 54.5 / 64.0;
            Check(lamp.Measured && lamp.Standing && Math.Abs(lamp.CentreDz - want) < 0.02,
                  $"control: a stem on a plate reads standing with its base middle at {lamp.CentreDz:0.000} (want {want:0.000})");
            ArtBase block = Synthetic(64, 64, (x, y) => x >= 4 && x < 60 && y >= 4 && y < 60);
            Check(block.Measured && !block.Standing && ArtFoot.EndDz(block) == 0,
                  "control: a solid block (a heater's shape) is not standing; its cord keeps the footprint centre");
            ArtBase none = Synthetic(16, 16, (x, y) => false);
            Check(!none.Measured && ArtFoot.EndDz(none) == 0, "control: an empty picture is not measured and moves nothing");
            ArtBase shifted = ArtFoot.Measure((x, y) => (y >= 4 && y < 48 && x >= 30 && x < 34) || (y >= 48 && y <= 60 && x >= 17 && x < 47), 64, 64, 1, 1, 0.2);
            Check(Math.Abs(shifted.CentreDz - (want + 0.2)) < 0.02, $"control: a draw offset of 0.2 north moves the base middle with it ({shifted.CentreDz:0.000})");
            ArtBase tall = ArtFoot.Measure((x, y) => (y >= 4 && y < 48 && x >= 30 && x < 34) || (y >= 48 && y <= 60 && x >= 17 && x < 47), 64, 64, 1, 2, 0);
            Check(Math.Abs(tall.CentreDz - 2 * want) < 0.03, $"control: a picture drawn two cells tall puts its base twice as far down ({tall.CentreDz:0.000})");
            // A 2x1 directional graphic has a 1x2 quad when facing east or west.
            bool Plate(int x, int y) => (y >= 12 && y < 44 && x >= 30 && x < 34)
                || (y >= 44 && y < 52 && x >= 17 && x < 47);
            foreach (int rot in new[] { 0, 1, 2, 3 })
            {
                double wantDz = rot == 1 || rot == 3 ? -0.5 : -0.25;
                ArtBase facing = ArtFoot.MeasureFacing(Plate, 64, 64, 2, 1, 0, rot, false);
                Check(ArtFoot.EndDz(facing) == wantDz, $"directional plate rot {rot} ends at {wantDz}");
                ArtBase fixedQuad = ArtFoot.MeasureFacing(Plate, 64, 64, 2, 1, 0, rot, false, 2, 1);
                Check(ArtFoot.EndDz(fixedQuad) == -0.25, $"fixed 2x1 mesh rot {rot} retains its height");
                ArtBase turned = ArtFoot.MeasureFacing(Plate, 64, 64, 2, 1, 0, rot, true);
                Check(ArtFoot.EndDz(turned) == -0.25, $"rotated mesh rot {rot} retains its local dimensions");
            }
            // planted: an end at the footprint centre (his picture) must read FAIL on the lamp control
            Check(Decide(Math.Abs(0 - lamp.CentreDz), 0, Math.Abs(lamp.CentreDz)) == "FAIL", "planted: an end at the footprint centre reads FAIL");
        }

        private static (double w, double h) Vec2(string s, double dw, double dh)
        {
            if (string.IsNullOrWhiteSpace(s)) return (dw, dh);
            string[] p = s.Trim().Trim('(', ')').Split(',');
            return (double.Parse(p[0], CultureInfo.InvariantCulture), double.Parse(p[1], CultureInfo.InvariantCulture));
        }

        private static double OffsetZ(XElement gd)
        {
            string s = (string)gd.Element("drawOffsetSouth") ?? (string)gd.Element("drawOffset");
            if (string.IsNullOrWhiteSpace(s)) return 0;
            string[] p = s.Trim().Trim('(', ')').Split(',');
            return double.Parse(p[2], CultureInfo.InvariantCulture);
        }

        internal static void Run(double? liveDrop = null)
        {
            Instrument();
            string root = LookIconChecks.ModRoot(), tex = LookIconChecks.TexturesDir();
            string xml = root == null ? null : Path.Combine(root, "Defs", "Aerial", "RM_ConduitStyles.xml");
            if (xml == null || !File.Exists(xml) || tex == null)
            {
                Check(false, "COULD NOT LOOK: the mod's Defs/Aerial/RM_ConduitStyles.xml or Textures/ was not found (root " + (root ?? "null") + ")");
                return;
            }
            var lamps = XDocument.Load(xml).Descendants("ThingStyleDef")
                .Where(d => ((string)d.Element("defName") ?? "").StartsWith("StandingLamp_", StringComparison.Ordinal)).ToList();
            Check(lamps.Count >= 4, $"the standing lamp looks are read ({lamps.Count}, want the four looks)");
            if (liveDrop.HasValue)
                Check(lamps.Any(d => (string)d.Element("defName") == "StandingLamp_Scrapper"), "live lamp has a reference picture");
            foreach (XElement d in lamps)
            {
                string name = (string)d.Element("defName");
                XElement gd = d.Element("graphicData");
                string png = Path.Combine(tex, ((string)gd.Element("texPath")).Replace('/', Path.DirectorySeparatorChar) + ".png");
                if (!File.Exists(png)) { Check(false, name + ": COULD NOT LOOK, no picture at " + png); continue; }
                PngAlpha a = PngAlpha.Read(png);
                (double dw, double dh) = Vec2((string)gd.Element("drawSize"), 1, 1);
                ArtBase b = ArtFoot.Measure((x, y) => a.A(x, y) >= 128, a.W, a.H, dw, dh, OffsetZ(gd));
                Check(b.Measured && b.Standing,
                      $"{name}: the picture stands on a base (base {b.BaseHalfWidth * 2:0.00} wide from {b.FootDz:0.000} to {b.TopDz:0.000}, stem {b.StemHalfWidth * 2:0.00} wide at the centre)");
                var m = new MachineInfo { Id = "lamp", DefName = "StandingLamp", Kind = MachineKind.Consumer, X0 = 10, Z0 = 10, W = 1, H = 1 };
                m.BaseDz = ArtFoot.FloorEndDz(b, m.DefName);
                double floorEnd = CordBuilder.ArtTarget(m).Z - (m.Z0 + 0.5);
                double fails = Math.Abs(b.CentreDz);
                CheckEnd("floor cord", floorEnd);
                CheckEnd("pole drop wire", ArtFoot.DropEndDz(b));
                if (liveDrop.HasValue && name == "StandingLamp_Scrapper")
                    CheckEnd("pole drop wire (DeviceHome)", liveDrop.Value);

                void CheckEnd(string path, double end)
                {
                    double reading = Math.Abs(end - b.CentreDz);
                    string v = Decide(reading, 0, fails);
                    Check(v == "PASS",
                          $"{name}: the {path} ends {reading:0.000} cell from the base middle (end at {end:0.000}, base middle {b.CentreDz:0.000}; works at 0, fails at {fails:0.000}, the stem at the centre): {v}");
                }
            }
        }
    }
}
