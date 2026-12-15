namespace RimMandrake.GimmeSomeSlack.Core
{
    /// <summary>A rectangle on screen, cells: its centre's offset from the battery's draw centre (x east, z north) and its width
    /// (x) and height (z).</summary>
    public struct GaugeRect
    {
        public double Dx, Dz, W, H;
        public GaugeRect(double dx, double dz, double w, double h) { Dx = dx; Dz = dz; W = w; H = h; }
        public double X0 => Dx - W / 2;
        public double X1 => Dx + W / 2;
        public double Z0 => Dz - H / 2;
        public double Z1 => Dz + H / 2;
        public override string ToString() => $"({Dx:0.000},{Dz:0.000} {W:0.000}x{H:0.000})";
    }

    /// <summary>The charge bar as GenDraw.DrawFillableBar draws it: centred at (Dx, Dz), Length along its fill, Thickness
    /// across, Margin of frame added to each; Vertical fills south to north, else west to east.</summary>
    public struct GaugeBar
    {
        public double Dx, Dz, Length, Thickness, Margin;
        public bool Vertical;

        /// <summary>The frame's rectangle on screen (the dark unfilled bar).</summary>
        public GaugeRect Outer => Vertical
            ? new GaugeRect(Dx, Dz, Thickness + Margin, Length + Margin)
            : new GaugeRect(Dx, Dz, Length + Margin, Thickness + Margin);
    }

    /// <summary>Where a battery in one of this mod's looks draws its charge bar: inside the gauge window its art carries in
    /// that facing (his sitting of 2026-12-14, 11:18 PM PST: "Battery pack shows battern indicator not lined up with
    /// graphic."). Each look's def names its window in the north picture and in the east picture
    /// (BatteryGaugeExtension in Defs/Aerial/RM_ConduitStyles.xml, measured from the pictures); south draws the north picture
    /// and west draws the east picture mirrored, so their windows follow. Verse-free: SelfTest/BatteryGaugeChecks.cs reads
    /// the same pictures. The game side is BatteryGaugeDraw (Harmony, Building_Battery.DrawAt).</summary>
    public static class BatteryGauge
    {
        /// <summary>Vanilla's bar (Building_Battery.BarSize 1.3 x 0.4, margin 0.15, centred, turned a quarter clockwise from
        /// the battery: a north or south battery draws it upright).</summary>
        public const double VanillaLength = 1.3, VanillaThickness = 0.4, VanillaMargin = 0.15;

        /// <summary>The share of the window's short side the frame takes. Danger it guards: a fill as thick as the window
        /// hides the window's own dark frame, and the bar reads as pasted on. 0.25 leaves the fill three quarters thick.</summary>
        public const double FrameShare = 0.25;

        /// <summary>Rotation 0 north, 1 east, 2 south, 3 west (Rot4.AsInt).</summary>
        public static GaugeRect WindowFor(int rot, GaugeRect north, GaugeRect east)
        {
            switch (rot & 3)
            {
                case 1: return east;
                case 3: return new GaugeRect(-east.Dx, east.Dz, east.W, east.H);
                default: return north;
            }
        }

        /// <summary>Vanilla's bar for a battery facing <paramref name="rot"/>.</summary>
        public static GaugeBar Vanilla(int rot) => new GaugeBar
        {
            Dx = 0, Dz = 0, Length = VanillaLength, Thickness = VanillaThickness, Margin = VanillaMargin,
            Vertical = (rot & 1) == 0
        };

        /// <summary>The bar that fills a window: its frame is the window, its fill runs along the window's long side.</summary>
        public static GaugeBar BarIn(GaugeRect win)
        {
            bool vertical = win.H > win.W;
            double lng = vertical ? win.H : win.W, sht = vertical ? win.W : win.H;
            double margin = FrameShare * sht;
            return new GaugeBar { Dx = win.Dx, Dz = win.Dz, Length = lng - margin, Thickness = sht - margin, Margin = margin, Vertical = vertical };
        }

        /// <summary>The bar a battery of this look draws in this facing.</summary>
        public static GaugeBar BarFor(int rot, GaugeRect north, GaugeRect east) => BarIn(WindowFor(rot, north, east));
    }
}
