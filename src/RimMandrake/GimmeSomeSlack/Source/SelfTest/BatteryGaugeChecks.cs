// RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULTS_OF_2026_12_14, his sitting of 2026-12-14 at 11:18 PM PST: "Battery pack shows
// battern indicator not lined up with graphic." (picture: design/RimMandrake/validation_holding/gss_sitting_20261214/
// battery_bar_off_the_art.png: vanilla's 1.3 x 0.4 bar drawn upright at the centre of the Scrapper battery, over most of it).
// For each battery look and each facing, the charge bar's frame (Core/BatteryGauge.BarFor) must lie inside the gauge window
// the art carries. The window is found in the PICTURE: the pixels of the window's own colour connected to the declared
// window's centre (so a declared window off the art's window, or of the wrong size, is caught by the art, not by itself).
//
// The reading: the share of the bar frame's area that lies outside the window (1 px of the picture allowed). It works at 0;
// it fails at the share vanilla's bar has outside the same window, measured in the same run. Verdict by two_readings.py's
// rule (ArtFootChecks.Decide). The bar must also fill along the window's long side.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.GimmeSomeSlack.Core;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class BatteryGaugeChecks
    {
        private static void Check(bool ok, string msg) => Program.Check(ok, "battery gauge: " + msg);

        /// <summary>How far a window pixel's colour may stand from the window's centre colour (each channel, 0-255). Danger
        /// it guards: the window flood leaking into the dark cells of the Scrapper art. Evidence: at 20 and 30 the flood of
        /// every look's window stops on the window's own edge (measured 2026-12-15); at 30 it matches the dark box.</summary>
        private const int Tolerance = 30;

        private static double[] V2(string s)
        {
            string[] p = s.Trim().Trim('(', ')').Split(',');
            return new[] { double.Parse(p[0], CultureInfo.InvariantCulture), double.Parse(p[1], CultureInfo.InvariantCulture) };
        }

        /// <summary>The window in the picture: the bbox of the pixels connected to the declared centre whose colour stands
        /// within Tolerance of the centre's colour. In cells from the draw centre; px = the picture's px per cell.</summary>
        private static GaugeRect? FindWindow(PngRgba a, GaugeRect declared, double drawW, double drawH, out string why)
        {
            double ppc = a.W / drawW;
            int cx = (int)Math.Floor(a.W / 2.0 + declared.Dx * ppc), cy = (int)Math.Floor(a.H / 2.0 - declared.Dz * ppc);
            why = "";
            if (cx < 1 || cy < 1 || cx >= a.W - 1 || cy >= a.H - 1) { why = "the declared centre is off the picture"; return null; }
            var seedR = new List<int>(); var seedG = new List<int>(); var seedB = new List<int>();
            for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) { seedR.Add(a.R(cx + i, cy + j)); seedG.Add(a.G(cx + i, cy + j)); seedB.Add(a.B(cx + i, cy + j)); }
            seedR.Sort(); seedG.Sort(); seedB.Sort();
            int sr = seedR[4], sg = seedG[4], sb = seedB[4];
            bool Ok(int x, int y) => a.A(x, y) > 200 && Math.Abs(a.R(x, y) - sr) <= Tolerance && Math.Abs(a.G(x, y) - sg) <= Tolerance && Math.Abs(a.B(x, y) - sb) <= Tolerance;
            if (!Ok(cx, cy)) { why = "the declared centre is not on a window pixel"; return null; }
            var seen = new HashSet<(int, int)> { (cx, cy) };
            var q = new Queue<(int, int)>(); q.Enqueue((cx, cy));
            int x0 = cx, x1 = cx, y0 = cy, y1 = cy;
            while (q.Count > 0 && seen.Count < 20000)
            {
                (int x, int y) = q.Dequeue();
                x0 = Math.Min(x0, x); x1 = Math.Max(x1, x); y0 = Math.Min(y0, y); y1 = Math.Max(y1, y);
                foreach ((int dx, int dy) in new[] { (1, 0), (-1, 0), (0, 1), (0, -1) })
                {
                    int nx = x + dx, ny = y + dy;
                    if (nx < 0 || ny < 0 || nx >= a.W || ny >= a.H || seen.Contains((nx, ny)) || !Ok(nx, ny)) continue;
                    seen.Add((nx, ny)); q.Enqueue((nx, ny));
                }
            }
            if (seen.Count >= 20000) { why = "the flood did not stop (no window: the colour runs over the art)"; return null; }
            return new GaugeRect(((x0 + x1 + 1) / 2.0 - a.W / 2.0) / ppc, (a.H / 2.0 - (y0 + y1 + 1) / 2.0) / ppc, (x1 - x0 + 1) / ppc, (y1 - y0 + 1) / ppc);
        }

        /// <summary>The share of r's area outside w, with w grown by `slack` on each side.</summary>
        internal static double OutsideShare(GaugeRect r, GaugeRect w, double slack)
        {
            double ix = Math.Max(0, Math.Min(r.X1, w.X1 + slack) - Math.Max(r.X0, w.X0 - slack));
            double iz = Math.Max(0, Math.Min(r.Z1, w.Z1 + slack) - Math.Max(r.Z0, w.Z0 - slack));
            double area = r.W * r.H;
            return area <= 0 ? 1 : 1 - ix * iz / area;
        }

        private static void Instrument()
        {
            var win = new GaugeRect(0.1, 0.2, 0.4, 0.1);
            GaugeBar b = BatteryGauge.BarIn(win);
            Check(!b.Vertical && Math.Abs(b.Outer.W - 0.4) < 1e-9 && Math.Abs(b.Outer.H - 0.1) < 1e-9 && OutsideShare(b.Outer, win, 0) < 1e-9,
                  "control: a bar laid in a wide window is that window, lying along it");
            GaugeBar v = BatteryGauge.BarIn(new GaugeRect(0, 0, 0.1, 0.4));
            Check(v.Vertical, "control: a tall window takes an upright bar");
            Check(OutsideShare(BatteryGauge.Vanilla(0).Outer, win, 0) > 0.9,
                  "planted: vanilla's bar over a small window lies mostly outside it");
            GaugeRect w3 = BatteryGauge.WindowFor(3, new GaugeRect(0, 0, 1, 1), new GaugeRect(0.2, 0.1, 0.3, 0.1));
            Check(Math.Abs(w3.Dx + 0.2) < 1e-9 && Math.Abs(w3.Dz - 0.1) < 1e-9, "control: west draws the east picture mirrored, so its window's x is mirrored");
        }

        internal static void Run(GaugeBar? liveNorth = null)
        {
            Instrument();
            string root = LookIconChecks.ModRoot(), tex = LookIconChecks.TexturesDir();
            string xml = root == null ? null : Path.Combine(root, "Defs", "Aerial", "RM_ConduitStyles.xml");
            if (xml == null || !File.Exists(xml) || tex == null) { Check(false, "COULD NOT LOOK: Defs/Aerial/RM_ConduitStyles.xml or Textures/ not found"); return; }
            var bats = XDocument.Load(xml).Descendants("ThingStyleDef")
                .Where(d => ((string)d.Element("defName") ?? "").StartsWith("Battery_", StringComparison.Ordinal)).ToList();
            Check(bats.Count >= 4, $"the battery looks are read ({bats.Count}, want the four looks)");
            if (liveNorth.HasValue)
                Check(bats.Any(d => (string)d.Element("defName") == "Battery_Scrapper"), "live battery has a reference picture");
            foreach (XElement d in bats)
            {
                string name = (string)d.Element("defName");
                XElement gd = d.Element("graphicData");
                XElement ext = d.Element("modExtensions")?.Elements("li").FirstOrDefault(l => ((string)l.Attribute("Class") ?? "").EndsWith("BatteryGaugeExtension", StringComparison.Ordinal));
                if (ext == null) { Check(false, name + ": names no gauge window (BatteryGaugeExtension)"); continue; }
                double[] ds = V2((string)gd.Element("drawSize") ?? "(1,1)");
                double[] nc = V2((string)ext.Element("northCentre")), ns = V2((string)ext.Element("northSize"));
                double[] ec = V2((string)ext.Element("eastCentre")), es = V2((string)ext.Element("eastSize"));
                var north = new GaugeRect(nc[0], nc[1], ns[0], ns[1]);
                var east = new GaugeRect(ec[0], ec[1], es[0], es[1]);
                string path = (string)gd.Element("texPath");
                var pics = new Dictionary<string, PngRgba>();
                foreach (string face in new[] { "north", "east" })
                {
                    string f = Path.Combine(tex, path.Replace('/', Path.DirectorySeparatorChar) + "_" + face + ".png");
                    if (File.Exists(f)) pics[face] = PngRgba.Read(f);
                }
                if (pics.Count < 2) { Check(false, name + ": COULD NOT LOOK, its north or east picture is missing"); continue; }
                foreach ((int rot, string label) in new[] { (0, "north"), (1, "east"), (2, "south"), (3, "west") })
                {
                    bool eastPic = (rot & 1) == 1;
                    PngRgba pic = pics[eastPic ? "east" : "north"];
                    double dw = eastPic ? ds[1] : ds[0], dh = eastPic ? ds[0] : ds[1];
                    GaugeRect declared = eastPic ? east : north;
                    GaugeRect? found = FindWindow(pic, declared, dw, dh, out string why);
                    if (found == null) { Check(false, $"{name} {label}: no gauge window found at the declared centre: {why}"); continue; }
                    GaugeRect win = found.Value;
                    if (rot == 3) win = new GaugeRect(-win.Dx, win.Dz, win.W, win.H);
                    double px = dw / pic.W;
                    CheckBar(label, BatteryGauge.BarFor(rot, north, east));
                    if (liveNorth.HasValue && name == "Battery_Scrapper" && rot == 0)
                        CheckBar("north (GenDraw)", liveNorth.Value);

                    void CheckBar(string facing, GaugeBar bar)
                    {
                        double reading = OutsideShare(bar.Outer, win, px);
                        double fails = OutsideShare(BatteryGauge.Vanilla(rot).Outer, win, px);
                        string v = ArtFootChecks.Decide(reading, 0, fails);
                        Check(v == "PASS", $"{name} {facing}: {reading:P0} of the bar frame {bar.Outer} lies outside the art's window {win} (works at 0%, fails at {fails:P0}, vanilla's bar): {v}");
                        Check(bar.Vertical == (win.H > win.W), $"{name} {facing}: the bar fills along the window's long side ({(bar.Vertical ? "upright" : "lying")}, window {win.W:0.00} x {win.H:0.00})");
                    }
                }
            }
        }
    }

    /// <summary>PngAlpha's reader with the colour channels (8-bit RGBA, not interlaced; anything else throws by name).</summary>
    internal sealed class PngRgba
    {
        public int W, H;
        private byte[] px;
        public byte A(int x, int y) => px[(y * W + x) * 4 + 3];
        public byte R(int x, int y) => px[(y * W + x) * 4];
        public byte G(int x, int y) => px[(y * W + x) * 4 + 1];
        public byte B(int x, int y) => px[(y * W + x) * 4 + 2];

        public static PngRgba Read(string path)
        {
            PngAlpha a = PngAlpha.Read(path);
            return new PngRgba { W = a.W, H = a.H, px = a.Pixels };
        }
    }
}
