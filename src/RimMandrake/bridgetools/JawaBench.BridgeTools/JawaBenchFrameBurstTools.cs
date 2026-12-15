// jawa/frame_burst - read N CONSECUTIVE rendered frames of the game's own view, as the player sees them.
//
// Why: a bridge screenshot is one frame, and take_screenshot names files by the second, so no bridge call could show
// motion between frames: whether something drawn moves smoothly every frame or stands still and then jumps. The user's
// look at Ignition, 2026-12-15: "jerky little glowing dots with white tails that lurch and stutter forward" - a fault
// that lives only between consecutive frames. Python cannot reach the render loop; this tool reads it (standing ruling
// "What Python cannot reach goes into the bridge's C#; tests stay in Python").
//
// How: a coroutine on the camera driver waits for the end of each frame and reads a centred crop of the back buffer
// into memory (ReadPixels, no encode), for 'frames' frames in a row; only after the last frame does it encode the PNGs,
// so the encoding never spaces the frames. Each frame's Time.frameCount, real delta time and game tick are recorded,
// so a caller can tell frames inside one tick from frames across ticks.
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using UnityEngine;
using Verse;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        private static int frameBurstToken;
        private static bool frameBurstBusy;

        [Tool(
            "jawa/frame_burst",
            Description = "Read N CONSECUTIVE rendered frames of the game's own view (what the player sees, IMGUI included) " +
                "as PNGs: a centred crop of w x h screen pixels (0 = the whole screen) of each frame, read at the end of " +
                "the frame into memory and encoded only after the last one, so the frames are consecutive. Records each " +
                "frame's frameCount, real delta time (s) and game tick. Does not move the camera, pause or change speed: " +
                "set those first (the game's speed decides how many ticks each frame shows). Refuses a second burst while " +
                "one runs; needs frames to advance (times out, writing nothing, if the window is minimised with Run in " +
                "background off). Memory: frames x w x h x 3 bytes are held until the encode (240 frames of 640x400 = 184 MB).",
            ResultDescription = "success, folder, files[] (one PNG per frame, in order), frames[] {i, frameCount, deltaTime, " +
                "ticksGame, ticksThisFrame}, crop[x,y,w,h] (screen pixels, origin bottom-left), screen[w,h], consecutive " +
                "(true when every frameCount is one more than the last).")]
        public static async Task<object> FrameBurst(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Absolute output folder (Windows); created if missing. Files frame_000.png ...")] string folder = null,
            [ToolParameter(Description = "How many consecutive frames (1..240). Default 30.")] int frames = 30,
            [ToolParameter(Description = "Crop width in screen pixels, centred (0 = the whole screen width).")] int w = 640,
            [ToolParameter(Description = "Crop height in screen pixels, centred (0 = the whole screen height).")] int h = 400,
            [ToolParameter(Description = "Give up after this many ms of real time (clamped 1000..120000).")] int timeoutMs = 30000)
        {
            if (string.IsNullOrWhiteSpace(folder)) return Fail("Give an absolute output folder in 'folder'.");
            if (frames < 1 || frames > 240) return Fail("frames must be 1..240.");
            timeoutMs = Math.Max(1000, Math.Min(120000, timeoutMs));
            var tcs = new TaskCompletionSource<object>();
            object armErr;
            try
            {
                armErr = await ctx.OnMain<object>(() =>
                {
                    if (Current.ProgramState != ProgramState.Playing) return Fail("ProgramState is " + Current.ProgramState + ", need Playing.");
                    if (frameBurstBusy) return Fail("another frame_burst is in progress.");
                    int cw = w <= 0 ? Screen.width : Math.Min(w, Screen.width);
                    int ch = h <= 0 ? Screen.height : Math.Min(h, Screen.height);
                    try { Directory.CreateDirectory(folder); }
                    catch (Exception e) { return Fail("Cannot create the output folder: " + e.Message); }
                    frameBurstBusy = true;
                    int token = ++frameBurstToken;
                    Find.CameraDriver.StartCoroutine(FrameBurstCo(token, folder, frames, cw, ch, tcs));
                    return null;
                }, cancellationToken).ConfigureAwait(false);
            }
            catch (OperationCanceledException)
            {
                return Fail("Cancelled before the burst was armed (the main thread is not pumping?).");
            }
            if (armErr != null) return armErr;
            Task done = await Task.WhenAny(tcs.Task, Task.Delay(timeoutMs, cancellationToken)).ConfigureAwait(false);
            if (done != tcs.Task)
            {
                Interlocked.Increment(ref frameBurstToken);
                frameBurstBusy = false;
                return Fail("Timed out after " + timeoutMs + " ms waiting for " + frames + " rendered frames; nothing was written.");
            }
            return tcs.Task.Result;
        }

        private static IEnumerator FrameBurstCo(int token, string folder, int frames, int cw, int ch, TaskCompletionSource<object> tcs)
        {
            var shots = new List<byte[]>(frames);
            var meta = new List<object>(frames);
            int cx = (Screen.width - cw) / 2, cy = (Screen.height - ch) / 2;
            Texture2D tex = null;
            int lastFrame = -1;
            bool consecutive = true;
            try
            {
                tex = new Texture2D(cw, ch, TextureFormat.RGB24, false);
            }
            catch (Exception e)
            {
                frameBurstBusy = false;
                tcs.TrySetResult(Fail("Cannot make the read texture: " + e.Message));
                yield break;
            }
            for (int i = 0; i < frames; i++)
            {
                yield return new WaitForEndOfFrame();
                if (token != frameBurstToken) { UnityEngine.Object.Destroy(tex); yield break; }
                try
                {
                    RenderTexture prev = RenderTexture.active;
                    RenderTexture.active = null;
                    tex.ReadPixels(new Rect(cx, cy, cw, ch), 0, 0);
                    RenderTexture.active = prev;
                    shots.Add(tex.GetRawTextureData());
                    int fc = Time.frameCount;
                    if (lastFrame >= 0 && fc != lastFrame + 1) consecutive = false;
                    lastFrame = fc;
                    meta.Add(new
                    {
                        i,
                        frameCount = fc,
                        deltaTime = Time.unscaledDeltaTime,
                        ticksGame = Find.TickManager?.TicksGame ?? -1,
                        ticksThisFrame = Find.TickManager?.TicksThisFrame ?? -1,
                    });
                }
                catch (Exception e)
                {
                    UnityEngine.Object.Destroy(tex);
                    if (token == frameBurstToken) frameBurstBusy = false;
                    tcs.TrySetResult(Fail("frame " + i + " read threw " + e.GetType().Name + ": " + e.Message));
                    yield break;
                }
            }
            object result;
            try
            {
                var files = new List<string>(shots.Count);
                for (int i = 0; i < shots.Count; i++)
                {
                    tex.LoadRawTextureData(shots[i]);
                    tex.Apply(false);
                    string path = Path.Combine(folder, "frame_" + i.ToString("000") + ".png");
                    File.WriteAllBytes(path, tex.EncodeToPNG());
                    files.Add(path);
                }
                result = new
                {
                    success = true,
                    folder,
                    files,
                    frames = meta,
                    crop = new[] { cx, cy, cw, ch },
                    screen = new[] { Screen.width, Screen.height },
                    consecutive,
                };
            }
            catch (Exception e) { result = Fail("encode threw " + e.GetType().Name + ": " + e.Message); }
            finally
            {
                UnityEngine.Object.Destroy(tex);
                if (token == frameBurstToken) frameBurstBusy = false;
            }
            tcs.TrySetResult(result);
        }
    }
}
