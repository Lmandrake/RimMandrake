using System;

namespace RimMandrake.Biomes
{
    // The numbers of the zoom of the world map, with no game type in them. Page: design/specs/2026-12-30-world-map-settlements/boundary.md.
    // Test: selftest_world_settlements.py compiles this file and runs it. A height is the distance of the camera from the middle of the planet, whose radius is
    // 100; the lowest is 125. The view is 20 degrees high: the whole globe fits the screen from the height 576 on.
    // Everything here hangs on the height alone, so the same height shows the same things on the way out and on the way in.
    public static class RM_WorldZoomKernel
    {
        public const double Join = 1100.0;                                 // where the game itself leaves the ground for the orbit; it came back only at 425
        public const double FadeFrom = 820.0, FadeGone = 1000.0;           // the marks of the ground go between these, well before the join
        public const double LeaveFrom = 760.0, LeaveLast = 985.0;          // the first seal goes here, the last one there
        public const double FullSize = 380.0;                              // up to here a mark keeps its size on the screen, from here on its size on the planet
        public const double WholeTo = 52.0, SpaceGone = 30.0;              // what stands in orbit goes between these, as lengths from the camera to it: heights 182 to 160, and the game opens the planet at 160
        public const double SeenFrom = 0.05;                               // fainter than this, a thing in orbit is not there for the mouse
        public const double ThinFrom = 180.0, ThinMost = 800.0, Widest = 0.7;      // Widest: a chord on a planet of radius 1

        static double Smooth(double x) { x = Math.Max(0.0, Math.Min(1.0, x)); return x * x * (3.0 - 2.0 * x); }

        /// <summary>How wide the planet is on the screen at this height, as a tangent.</summary>
        static double Wide(double height) => 1.0 / Math.Sqrt(Math.Max(1e-6, height * height / 1e4 - 1.0));

        /// <summary>How much of the marks of the ground shows: 1 up to FadeFrom, 0 from FadeGone on.</summary>
        public static double Ground(double height) => 1.0 - Smooth((height - FadeFrom) / (FadeGone - FadeFrom));

        /// <summary>Whether a seal still stands: they go one after another, each at the height of its turn (0 the first, 1 the last). It is whole or gone: one that
        /// rests half faded looks like a smudge on the land.</summary>
        public static bool Stays(double height, double turn) => height < LeaveFrom + turn * (LeaveLast - LeaveFrom);

        /// <summary>How much of what belongs to the orbit shows while the ground is still chosen: 0 up to FadeGone, 1 at the join, so the change of layer shows nothing new.</summary>
        public static double Orbit(double height) => Smooth((height - FadeGone) / (Join - FadeGone));

        /// <summary>How much of an asteroid, or of another thing in orbit, shows from this far off: whole until it fills a good part of the screen, and gone when the camera
        /// is about to go through it. It hangs on nothing else, so the way out shows it where the way in lost it. (The user, 2026-12-31: "He should be able to zoom in
        /// enough to see them well and select them, THEN they should vanish if he scrolls further in still.")</summary>
        public static double Space(double depth) => Smooth((depth - SpaceGone) / (WholeTo - SpaceGone));

        /// <summary>Whether the mouse finds a thing in orbit: wherever it is seen.</summary>
        public static bool Found(double shown) => shown > SeenFrom;

        /// <summary>Where a thing in orbit must stand, in the axes of the camera (right, up, ahead; from the middle of the planet), to lie under a place of the screen:
        /// x and y as tangents from the middle of the screen, radius the height of the orbit. False: no such place, the planet and its orbit are too small there.</summary>
        public static bool Under(double x, double y, double height, double radius, out double right, out double up, out double ahead)
        {
            double a = x * x + y * y + 1.0, b = height, c = height * height - radius * radius, d = b * b - a * c;      // the ray (0, 0, -height) + s (x, y, 1) and the sphere
            right = up = 0.0; ahead = -radius;
            if (height <= radius || d <= 0.0) return false;
            double s = (b - Math.Sqrt(d)) / a;
            right = s * x; up = s * y; ahead = s - height;
            return true;
        }

        /// <summary>Which way the camera looks, north up, when this thing in orbit (world axes) stands at right, up, ahead (axes of the camera). pitch: how it looks now, up or
        /// down; most: how far it may. False: from no camera with north up does it stand there, which happens over a pole.</summary>
        public static bool Look(double px, double py, double pz, double right, double up, double ahead, double pitch, double most, out double x, out double y, out double z)
        {
            double far = Math.Sqrt(up * up + ahead * ahead), way = Math.Atan2(ahead, up), share = py / Math.Max(1e-9, far);
            x = y = z = 0.0;
            if (Math.Abs(share) > 1.0) return false;
            double turn = Math.Acos(share), one = Wrap(way + turn), two = Wrap(way - turn);
            pitch = Math.Abs(one - pitch) <= Math.Abs(two - pitch) ? one : two;
            if (Math.Abs(pitch) > Math.PI / 2.0) return false;
            pitch = Math.Max(-most, Math.Min(most, pitch));
            double yaw = Math.Atan2(px, pz) - Math.Atan2(right, ahead * Math.Cos(pitch) - up * Math.Sin(pitch));
            x = Math.Sin(yaw) * Math.Cos(pitch); y = Math.Sin(pitch); z = Math.Cos(yaw) * Math.Cos(pitch);
            return true;
        }

        static double Wrap(double a) => a - 2.0 * Math.PI * Math.Round(a / (2.0 * Math.PI));

        /// <summary>The size of a mark on the screen, as a share of its full size: it shrinks with the planet, never faster and never slower.</summary>
        public static double Shrink(double height) => height <= FullSize ? 1.0 : Wide(height) / Wide(FullSize);

        /// <summary>How far two seals of one people stand apart, as a chord on a planet of radius 1. 0 close by: there every settlement has its own.</summary>
        public static double Reach(double height) => Widest * Math.Max(0.0, Math.Min(1.0, (height - ThinFrom) / (ThinMost - ThinFrom)));

        /// <summary>How the ground of a place faces the camera, for the thinning of the seals: 1 from straight above, 0 at the rim. along: the cosine between the
        /// place and the point under the camera. Above ThinMost, where Reach grows no more, it is taken as from ThinMost: the true value goes on rising with
        /// the height, and a seal that was left out would come back on the way out.</summary>
        public static double Faces(double along, double height)
        {
            double h = Math.Min(height, ThinMost) / 100.0;
            return (h * along - 1.0) / Math.Sqrt(h * h - 2.0 * h * along + 1.0);
        }

        /// <summary>A step of the wheel in the view from orbit: true when it goes back to the ground, which a step inward that ends below the join does.
        /// busy: something in orbit is chosen, or a target is being picked; then the orbit stays, and held remembers it, so that the first step in after that
        /// goes back. A view below the join with nothing held was chosen by the button of the game, and stays until the game's own end of the orbit.</summary>
        public static bool BackToGround(double before, double after, bool busy, ref bool held)
        {
            if (after >= Join) { held = false; return false; }
            if (after >= before || !(held || before >= Join)) return false;
            held = busy;
            return !busy;
        }
    }
}
