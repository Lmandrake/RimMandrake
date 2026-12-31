// Offline checks of the bars that arithmetic can decide. Run: python3 src/RimMandrake/Faces/selftest_faces_logic.py
using System;
using RM_Faces;

static class T
{
    static int fails = 0, checks = 0;
    static void Ok(bool c, string what) { checks++; if (!c) { fails++; Console.WriteLine("FAIL " + what); } }

    static RM_FaceIn Base(int seed)
    {
        return new RM_FaceIn { seed = seed, facing = 2, lids = true, gaze = true, mouth = true, headActing = true, trueGaze = true, tHurt = -1000f, tTarget = -1000f };
    }

    /// <summary>The eye stalks: each mood its own pose, a look stretches the stalk of its side, nothing leaves -1..1.</summary>
    static void Stalks()
    {
        foreach (RM_Style st in new[] { RM_Style.Realism, RM_Style.BigFeatures, RM_Style.WholeFace })
        {
            float k = 0.5f;
            RM_FacePose p = new RM_FacePose { limb = st == RM_Style.WholeFace ? 1f : 0.3f };
            p.lookLx = p.lookRx = -1f;      // both look to the screen's left
            RM_FaceMath.Stalk(ref p, false, -1f, out float t1, out float r1); RM_FaceMath.Stalk(ref p, true, 1f, out float t2, out float r2);
            Ok(r1 > k && r2 < -k && t1 == 0f && t2 == 0f, "stalk look left " + st);
            p.lookLx = p.lookRx = 0f; p.lookLz = p.lookRz = 1f;
            RM_FaceMath.Stalk(ref p, false, -1f, out t1, out r1); Ok(t1 > 0.3f && r1 == 0f, "stalk look up " + st);
            for (int seed = 1; seed < 40; seed++) for (int m = 0; m < 5; m++) for (float t = 0f; t < 20f; t += 0.37f)
            {
                RM_FaceIn i = new RM_FaceIn { seed = seed, facing = 2, gaze = true, trueGaze = true, mouth = true, lids = true };
                if (m == 0) i.asleep = true; else if (m == 1) i.angry = true; else if (m == 2) i.afraid = true; else if (m == 3) i.tired = 0.9f; else i.speaking = true;
                RM_FacePose q = RM_FaceMath.Pose(ref i, t, st); float a = q.stalkUp, b = q.stalkOut;
                Ok(a >= -1f && a <= 1f && b >= -1f && b <= 1f, "stalk range");
                Ok(m == 0 ? a < -0.9f : m == 1 ? a > 0.9f && b > 0.9f : m == 2 ? b < -0.9f : m == 3 ? a < -0.5f : a >= -0.11f, "stalk mood " + m + " " + a + " " + b);
            }
        }
    }

    /// <summary>Anger is told from calm by the whole head, all the time and in every solution but Realism (review 003, FA3-8); nobody else flushes.</summary>
    static void Rage()
    {
        int thrusts = 0;
        foreach (RM_Style st in new[] { RM_Style.Realism, RM_Style.BigFeatures, RM_Style.WholeFace })
            for (int seed = 1; seed < 40; seed++) for (float t = 0f; t < 20f; t += 0.13f)
            {
                var c = Base(seed); var g = c; g.angry = true;
                RM_FacePose p = RM_FaceMath.Pose(ref c, t, st), q = RM_FaceMath.Pose(ref g, t, st);
                Ok(p.flush == 0f && p.loom == 0f, "calm has no flush " + st);
                Ok(q.flush > 0.1f && q.loom == 0f && q.squash == 0f, "anger flushes " + st);
                if (st == RM_Style.Realism) continue;
                float e = RM_FaceMath.Rage(seed, t, out int _);
                Ok(q.headDz < -0.015f, "anger lowers the head " + st + " " + q.headDz);
                if (e > 0.9f) { Ok(q.headDz < -0.04f && q.loom == 0f && q.flush > 0.5f, "a thrust is large " + st); thrusts++; }
            }
        Ok(thrusts > 1000, "thrusts are met " + thrusts);
    }

    static int Main(string[] args)
    {
        Stalks(); Rage();
        // Bar 9: the dead never blink and never move; a sleeper's eyes are shut the whole time.
        foreach (RM_Style st in Enum.GetValues(typeof(RM_Style)))
        {
            for (int seed = 1; seed < 40; seed++)
            {
                var d = Base(seed); d.dead = true; d.speaking = true; d.reason = RM_Reason.Foe; d.dirX = 1;
                var s = Base(seed); s.asleep = true; s.speaking = true;
                var nl = Base(seed); nl.lids = false;                 // a lidless kind
                var nls = nl; nls.asleep = true;
                var lost = Base(seed); lost.lostLeft = true;
                int blinks = 0; bool was = false; float maxAng = 0f; bool moved = false;
                float first = -1, last = -1; int n = 0; float minGap = 99, maxGap = 0;
                for (float t = 0; t < 600f; t += 1f / 60f)
                {
                    var pd = RM_FaceMath.Pose(ref d, t, st);
                    Ok(pd.shutL && pd.shutR && pd.headAngle == 0 && pd.headDz == 0 && pd.mouthOpen == 0, "dead still " + st);
                    var ps = RM_FaceMath.Pose(ref s, t, st);
                    Ok(ps.shutL && ps.shutR && ps.mouthOpen == 0, "sleeper shut, mouth still " + st);
                    var pn = RM_FaceMath.Pose(ref nl, t, st);
                    Ok(!pn.shutL && !pn.shutR, "lidless never blinks " + st);
                    var pl = RM_FaceMath.Pose(ref lost, t, st);
                    Ok(pl.shutL, "lost eye stays shut " + st);
                    var a = Base(seed); var pa = RM_FaceMath.Pose(ref a, t, st);
                    if (pa.shutL && !was) { blinks++; if (last >= 0) { float g = t - last; if (g < minGap) minGap = g; if (g > maxGap) maxGap = g; } last = t; if (first < 0) first = t; n++; }
                    was = pa.shutL;
                    if (Math.Abs(pa.headAngle) > maxAng) maxAng = Math.Abs(pa.headAngle);
                    if (pa.headAngle != 0) moved = true;
                    if (fails > 20) return 1;
                }
                Ok(minGap >= 2.9f && maxGap <= 8.1f, "blink every 3 to 8 s: " + minGap + ".." + maxGap);
                Ok(moved, "an idle head is not a still picture " + st);
                var pns = RM_FaceMath.Pose(ref nls, 10f, st); var pss = RM_FaceMath.Pose(ref s, 10f, st);
                Ok(pns.headDz < pss.headDz - 0.005f, "a lidless sleeper droops " + st + " " + pns.headDz + " vs " + pss.headDz);
                Ok(maxAng <= RM_FaceMath.Numbers(st).tilt * 1.6f + 0.001f, "tilt capped " + st);
            }
        }
        // Bar 16: the three styles differ in the numbers that reach the screen.
        {
            var a = RM_FaceMath.Numbers(RM_Style.Realism); var b = RM_FaceMath.Numbers(RM_Style.BigFeatures); var c = RM_FaceMath.Numbers(RM_Style.WholeFace);
            Ok(a.eyeScale == 1f && a.mouthScale == 1f, "realism leaves the painting's size");
            Ok(b.eyeScale >= 1.5f && c.tilt >= 2f * b.tilt && c.tilt >= 3f * a.tilt, "styles are apart");
        }
        // Bar 8: one speaks, one listens: the listener's mouth never moves; the speaker's does.
        {
            var sp = Base(5); sp.speaking = true; var li = Base(6); li.listening = true; float open = 0, lopen = 0, nod = 0;
            for (float t = 0; t < 30; t += 1f / 60f)
            {
                open = Math.Max(open, RM_FaceMath.Pose(ref sp, t, RM_Style.WholeFace).mouthOpen);
                var pl = RM_FaceMath.Pose(ref li, t, RM_Style.WholeFace); lopen = Math.Max(lopen, pl.mouthOpen); nod = Math.Min(nod, pl.headDz);
            }
            Ok(open > 0.8f && lopen == 0f && nod < -0.03f, "speaker " + open + " listener " + lopen + " nod " + nod);
            var mk = Base(7); mk.speaking = true; mk.mouth = false;
            Ok(RM_FaceMath.Pose(ref mk, 3.3f, RM_Style.BigFeatures).mouthOpen == 0, "a masked mouth never moves");
        }
        // The Rakatan's maw: with each thrust of anger and at a blow, never in talk, never asleep; a head without one stays as it was.
        foreach (RM_Style st in new[] { RM_Style.Realism, RM_Style.BigFeatures, RM_Style.WholeFace })
        {
            var an = Base(8); an.angry = true; an.hasMaw = true; var ta = Base(8); ta.speaking = true; ta.hasMaw = true; var no = Base(8); no.angry = true; no.tHurt = 5f; var sl = Base(8); sl.asleep = true; sl.hasMaw = true; sl.tHurt = 5f; int on = 0, all = 0, bad = 0;
            for (float t = 0; t < 30; t += 1f / 60f)
            {
                all++; if (RM_FaceMath.Pose(ref an, t, st).maw == 1) on++;
                if (RM_FaceMath.Pose(ref ta, t, st).maw != 0 || RM_FaceMath.Pose(ref no, t, st).maw != 0 || RM_FaceMath.Pose(ref sl, t, st).maw != 0) bad++;
            }
            Ok(bad == 0 && on > all * 0.3f && on < all * 0.7f, "maw " + st + " " + on + "/" + all + " bad " + bad);
            var hu = Base(8); hu.hasMaw = true; hu.tHurt = 5f; Ok(RM_FaceMath.Pose(ref hu, 5.2f, st).maw == 2 && RM_FaceMath.Pose(ref hu, 7f, st).maw == 0, "maw screams at a blow " + st);
        }
        // Bar 7: no target, no gaze act; a foe to the east turns a south-facing head clockwise and leans it right.
        {
            var a = Base(9); a.reason = RM_Reason.Foe; a.dirX = 1; a.tTarget = 0;
            var n = Base(9);
            float da = 0, dx = 0;
            for (float t = 5; t < 25; t += 0.05f)
            {
                var pa = RM_FaceMath.Pose(ref a, t, RM_Style.WholeFace); var pn = RM_FaceMath.Pose(ref n, t, RM_Style.WholeFace);
                da += pa.headAngle - pn.headAngle; dx += pa.headDx - pn.headDx;
                Ok(pn.eyeLx == 0 && pn.eyeLz == 0, "no target, no eye slide");
            }
            Ok(da > 0 && dx > 0, "a foe turns the head toward it");
            var g = Base(9); g.trueGaze = false; g.reason = RM_Reason.Foe; g.dirX = 1;
            Ok(RM_FaceMath.Pose(ref g, 7f, RM_Style.Realism).eyeLx == 0, "true gaze off: no slide");
            // snap: both stalk eyes agree on a foe, and differ when nothing matters
            var gu = Base(11); gu.eyesApart = true; gu.reason = RM_Reason.Foe; gu.dirX = -1; gu.tTarget = 0;
            var pg = RM_FaceMath.Pose(ref gu, 9f, RM_Style.Realism);
            Ok(pg.eyeLx == pg.eyeRx && pg.eyeLx < 0, "stalk eyes snap together to a foe");
            gu.reason = RM_Reason.Idle; int apart = 0, tot = 0;
            for (float t = 5; t < 65; t += 0.25f) { var q = RM_FaceMath.Pose(ref gu, t, RM_Style.Realism); tot++; if (Math.Abs(q.eyeLx - q.eyeRx) > 0.001f || Math.Abs(q.eyeLz - q.eyeRz) > 0.001f) apart++; }
            Ok(apart > tot / 2, "stalk eyes wander apart when nothing matters: " + apart + "/" + tot);
            // he never blinks like a man: the two lids are hardly ever down together
            gu.reason = RM_Reason.None; int both = 0, any = 0;
            for (float t = 0; t < 600; t += 1f / 60f) { var q = RM_FaceMath.Pose(ref gu, t, RM_Style.Realism); if (q.shutL || q.shutR) any++; if (q.shutL && q.shutR) both++; }
            Ok(any > 0 && both < any / 5, "stalk lids blink one at a time: both " + both + " any " + any);
        }
        // Bar 6: the lamp. Off is dark; the stare needs a target; states differ in every language and family.
        foreach (RM_LampLanguage lang in Enum.GetValues(typeof(RM_LampLanguage)))
            foreach (RM_LampFamily fam in Enum.GetValues(typeof(RM_LampFamily)))
            {
                RM_LampState[] st = { RM_LampState.Calm, RM_LampState.Working, RM_LampState.Searching, RM_LampState.Aiming, RM_LampState.Bolted, RM_LampState.Angry, RM_LampState.LowPower, RM_LampState.Afraid, RM_LampState.Standby, RM_LampState.Hurt };
                var sig = new float[st.Length][];
                for (int k = 0; k < st.Length; k++)
                {
                    var li = new RM_LampIn { seed = 77, state = st[k], tState = 0f, hasTarget = true, aimX = 0.7f, lampCount = 1, family = fam, language = lang };
                    // a signature a watcher could name: mean and spread of brightness, mean size, spread of slide, colour
                    double m = 0, m2 = 0, sz = 0, sl = 0, sl2 = 0, col = 0; int n = 0;
                    for (float t = 3f; t < 43f; t += 1f / 30f)
                    {
                        var p = RM_LampMath.Pose(ref li, t); m += p.bright; m2 += p.bright * p.bright; sz += p.size; sl += p.slide; sl2 += p.slide * p.slide; col += p.white - p.red; n++;
                    }
                    m /= n; sl /= n;
                    sig[k] = new float[] { (float)m, (float)Math.Sqrt(Math.Max(0, m2 / n - m * m)), (float)(sz / n), (float)Math.Sqrt(Math.Max(0, sl2 / n - sl * sl)), (float)(col / n) };
                }
                for (int a = 0; a < st.Length; a++)
                    for (int b = a + 1; b < st.Length; b++)
                    {
                        if (st[a] == RM_LampState.Aiming && st[b] == RM_LampState.Angry) continue;    // the same stare by design
                        float d = 0; for (int q = 0; q < 5; q++) d = Math.Max(d, Math.Abs(sig[a][q] - sig[b][q]));
                        Ok(d >= 0.09f, "lamp " + lang + "/" + fam + ": " + st[a] + " and " + st[b] + " look alike (" + d.ToString("0.000") + ")");
                    }
                Ok(sig[1][0] - sig[0][0] >= 0.3f && sig[1][2] - sig[0][2] >= 0.15f, "busy is plainly brighter and larger than idle: " + lang + "/" + fam + " " + sig[0][0].ToString("0.00") + " " + sig[1][0].ToString("0.00"));      // review 013, FA13-6
                var off = new RM_LampIn { seed = 3, state = RM_LampState.Off, family = fam, language = lang, hasTarget = true };
                var po = RM_LampMath.Pose(ref off, 12.3f); Ok(po.bright == 0 && po.dark, "off is dark");
                var aim = new RM_LampIn { seed = 3, state = RM_LampState.Aiming, family = fam, language = lang, hasTarget = false };
                var aimT = aim; aimT.hasTarget = true; bool same = true, steady = true; float b0 = RM_LampMath.Pose(ref aimT, 5f).bright;
                for (float t = 5; t < 25; t += 0.1f) { var p1 = RM_LampMath.Pose(ref aim, t); var p2 = RM_LampMath.Pose(ref aimT, t); if (Math.Abs(p1.bright - p2.bright) > 0.05f || Math.Abs(p1.size - p2.size) > 0.05f) same = false; if (Math.Abs(p2.bright - b0) > 0.08f) steady = false; }
                Ok(!same, "no stare without a target " + lang + "/" + fam);
                Ok(steady, "the stare is steady " + lang + "/" + fam);
                var wiped = new RM_LampIn { seed = 3, state = RM_LampState.Wiped, family = fam, language = lang };
                var w1 = RM_LampMath.Pose(ref wiped, 5f); var w2 = RM_LampMath.Pose(ref wiped, 9.7f);
                Ok(w1.white == 1 && w1.bright == w2.bright, "wiped is white and does not move");
            }
        // review 007, FA7-1: a flag that the code reads was lost from every record for a day
        string defs = args.Length > 0 && System.IO.Directory.Exists(args[0]) ? args[0] : null;      // the caller names the Defs folder of the mod
        Ok(defs != null, "the Defs folder is found");
        if (defs != null)
        {
            var recs = new System.Collections.Generic.Dictionary<string, System.Xml.Linq.XElement>();
            foreach (string f in System.IO.Directory.GetFiles(defs, "RM_FaceDefs_*.xml")) foreach (var e in System.Xml.Linq.XDocument.Load(f).Root.Elements("RM_Faces.RM_FaceDef")) recs[(string)e.Element("defName") ?? ""] = e;
            foreach (string g in new[] { "RM_Face_GunganM", "RM_Face_GunganF" }) Ok(recs.TryGetValue(g, out var e) && (string)e.Element("eyesApart") == "true", g + " has eyesApart");
            foreach (string g in new[] { "RM_Face_Bith", "RM_Face_Gand", "RM_Face_Kubaz", "RM_Face_KelDor", "RM_Face_Rodian", "RM_Face_HoodLights" }) Ok(recs.TryGetValue(g, out var e) && (string)e.Element("lids") == "false", g + " has no lids");
        }
        // builds: only what suits the shape, a pick kept, a pick that no longer suits forgotten, every offered build met by chance
        foreach (string shape in new[] { "Male", "Female", "Thin", "Hulk", "Fat" })
        {
            float[] w = RM_FaceMath.BuildWeights(shape); var seen = new System.Collections.Generic.Dictionary<string, int>();
            for (int seed = 1; seed <= 4000; seed++) { string b = RM_FaceMath.BuildOf(shape, null, RM_FaceMath.Hash01(seed, 90121)); seen.TryGetValue(b, out int c); seen[b] = c + 1; }
            for (int i = 0; i < w.Length; i++)
            {
                string b = RM_FaceMath.AllBuilds[i]; seen.TryGetValue(b, out int c);
                Ok(Math.Abs(c / 4000f - w[i]) < 0.03f, "build share " + shape + " " + b + " " + c);
                Ok((RM_FaceMath.BuildOf(shape, b, 0f) == b && RM_FaceMath.BuildOf(shape, b, 0.999f) == b) == w[i] > 0f, "build pick " + shape + " " + b);
            }
            Ok(RM_FaceMath.BuildOf(shape, null, 0.99999994f) != null, "build at the end of chance " + shape);
        }
        Ok(RM_FaceMath.BuildOf("Child", "Lean", 0.5f) == null, "a child has no build");
        {
            var man = new int[4]; var woman = new int[4]; int nobody = 0, young = 0, more = 0;
            for (int seed = 1; seed <= 4000; seed++)
            {
                float c = RM_FaceMath.Hash01(seed, 90533); man[RM_FaceMath.HairOf(false, "Flat", 30f, c, 0.5f)]++; woman[RM_FaceMath.HairOf(true, "Flat", 30f, c, 0.5f)]++;
                nobody += RM_FaceMath.HairOf(false, "Soft", 60f, c, 0f); young += RM_FaceMath.HairOf(false, "Soft", 17.9f, c, 1f); more += RM_FaceMath.HairOf(false, "Flat", 30f, c, 1f) >= RM_FaceMath.HairOf(false, "Flat", 30f, c, 0.5f) ? 0 : 1;
            }
            Ok(man[0] > 400 && man[1] > 400 && man[2] > 400 && man[3] > 200, "all four levels of body hair on men " + string.Join(" ", man));
            Ok(woman[0] > 2400 && woman[1] > 400 && woman[3] < woman[2] + 200, "none is a woman's most common level " + string.Join(" ", woman));
            Ok(nobody == 0 && young == 0 && more == 0, "slider at nothing, the young, slider up never less");
        }
        {   // a lost ear leaves the brow too, the rest of the brow stays
            const int W = 512; byte[] whole = new byte[4 * W * W], hurt = new byte[4 * W * W];
            void Box(byte[] a, int x0, int x1, int y0, int y1, byte v) { for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) { int p = 4 * (y * W + x); a[p] = a[p + 1] = a[p + 2] = v; a[p + 3] = 255; } }
            Box(whole, 150, 360, 100, 380, 180); Box(hurt, 150, 360, 100, 380, 180); Box(whole, 100, 150, 300, 440, 180);      // a head, and an ear on its left
            Ok(RM_LossMask.Of(whole, whole, W, W) == null, "no wound, no mask");
            float[] m = RM_LossMask.Of(whole, hurt, W, W); Ok(m != null, "an ear gone gives a mask");
            Ok(RM_LossMask.At(m, 125f / W, 370f / W) > 0.99f, "the ear is in the mask"); Ok(RM_LossMask.At(m, 255f / W, 340f / W) < 0.01f, "the brow is not");
            Ok(RM_LossMask.At(m, 90f / W, 370f / W) > 0.9f, "an ear a mood moved outward goes too"); Ok(RM_LossMask.At(m, 440f / W, 370f / W) < 0.01f, "the other side stays");
            byte[] pic = new byte[4 * 260 * 140]; for (int i = 0; i < pic.Length; i++) pic[i] = 255;      // the brow layer: x 100..360, y 300..440 of the canvas
            Ok(RM_LossMask.Take(pic, 260, 140, 100f / W, 300f / W, 260f / W, 140f / W, m), "the layer loses something"); Ok(pic[4 * (70 * 260 + 20) + 3] == 0 && pic[4 * (30 * 260 + 150) + 3] == 255, "its ear is gone and its brow stands");
        }
        {   // an ear lost and a horn broken: the ear's picture holds the whole horn, the horn's the whole ear, and neither brings the other back
            const int W = 128; byte[] Head(bool ear, bool horn) { var a = new byte[4 * W * W]; void Box(int x0, int x1, int y0, int y1, byte v) { for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) { int p = 4 * (y * W + x); a[p] = a[p + 1] = a[p + 2] = v; a[p + 3] = 255; } } Box(40, 90, 20, 90, 180); if (ear) Box(20, 40, 50, 70, 150); if (horn) Box(45, 55, 90, 120, 120); return a; }
            int At(byte[] a, int x, int y) { return a[4 * (y * W + x) + 3]; }
            byte[] whole = Head(true, true), noEar = Head(false, true), noHorn = Head(true, false);
            foreach (var order in new[] { new System.Collections.Generic.List<byte[]> { noEar, noHorn }, new System.Collections.Generic.List<byte[]> { noHorn, noEar } })
            {
                byte[] o = RM_LossMask.Together(whole, order, W, W);
                Ok(At(o, 30, 60) == 0 && At(o, 50, 105) == 0, "both are gone, whichever is laid first"); Ok(At(o, 65, 50) == 255 && o[4 * (50 * W + 65)] == 180, "the head stands");
            }
            Ok(At(RM_LossMask.Together(whole, new System.Collections.Generic.List<byte[]> { noEar }, W, W), 50, 105) == 255, "one loss takes one thing");
        }
        Console.WriteLine((fails == 0 ? "OK " : "FAILED ") + checks + " checks, " + fails + " failures");
        return fails == 0 ? 0 : 1;
    }
}
