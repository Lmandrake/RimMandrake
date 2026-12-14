// JawaBenchTextureExportTools.cs - write a texture the RUNNING game resolves (by its content path) to a PNG file.
// Item DESERT_WRAPS_ART_COMMISSION_1 (2026-12-05): apparel art must be drawn to the real body silhouettes, and vanilla's
// Things/Pawn/Humanlike/Bodies/Naked_<BodyType>_<facing> textures live in the game's asset bundles, not on disk. A
// portrait render always draws a head over the body top, and a headless pawn is a dead pawn, so no render gives the bare
// body. This reads the texture itself.
//
// HOW: ContentFinder<Texture2D>.Get(texPath, false) - the same lookup a Graphic uses, so a mod that overrides the
// path wins exactly as it does in play (the answer names the texture object it read). Most loaded textures are not
// CPU-readable, so the texture is blitted to a temporary RenderTexture and read back with ReadPixels; the PNG holds
// what the GPU holds (after any compression the loader applied). The write is read back (File.Exists + size).
//
// REFUSES: an empty texPath; a relative or missing output folder; a path the game does not resolve (ContentFinder
// returns null: the answer says so and suggests nothing - a missing texture is an answer, not a guess).
// A generic instrument: any mod's art check can call it unchanged (companion design rule 11).
using System;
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
        [Tool(
            "jawa/texture_export",
            Description =
                "READ ONLY of the game (it changes no game state); it writes one PNG file. Write the Texture2D that the running game resolves for a content path (as a graphic's texPath, " +
                "e.g. Things/Pawn/Humanlike/Bodies/Naked_Male_south) to an absolute PNG path. Uses ContentFinder, so a " +
                "mod that overrides the path wins as in play. The texture is blitted to a temporary RenderTexture and " +
                "read back, because loaded textures are usually not CPU-readable: the PNG is what the GPU holds, after " +
                "any compression. REFUSES an empty texPath, a relative path or a missing folder, and a texPath that the " +
                "game does not resolve (resolved=false: not found, never an empty picture). REFUSES a path that does not end in .png, " +
                "and a file that already exists unless overwrite=true. The file is read back.",
            ResultDescription = "success, texPath, resolved, textureName, width, height, format, path, fileSizeBytes.")]
        public static async Task<object> TextureExport(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Content path without extension, e.g. Things/Pawn/Humanlike/Bodies/Naked_Male_south.")] string texPath = null,
            [ToolParameter(Description = "Absolute output PNG path ending in .png; its folder must exist.")] string path = null,
            [ToolParameter(Description = "true replaces a file that already exists at path. Default false: an existing file is refused.")] bool overwrite = false)
        {
            return await ctx.MainThread.InvokeAsync<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                string tp = (texPath ?? "").Trim();
                if (tp.Length == 0) return Fail("texPath is required (a content path without extension).");
                string outPath = (path ?? "").Trim();
                // Windows treats a lone separator and a drive prefix as rooted but resolves them using the current directory.
                if (!Path.IsPathRooted(outPath) ||
                    (Path.DirectorySeparatorChar == '\\' && Path.GetPathRoot(outPath).Length < 3))
                    return Fail("path must be an absolute PNG path.");
                string dir = Path.GetDirectoryName(outPath);
                if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir)) return Fail("the output folder does not exist: '" + dir + "'.");
                if (!outPath.EndsWith(".png", StringComparison.OrdinalIgnoreCase)) return Fail("path must end in .png: '" + outPath + "'.");
                if (File.Exists(outPath) && !overwrite) return Fail("a file already exists at '" + outPath + "'. Pass overwrite=true to replace it.");

                Texture2D tex = ContentFinder<Texture2D>.Get(tp, false);
                if (tex == null)
                    return Fail("the game resolves no texture at '" + tp + "'.", new { texPath = tp, resolved = false });

                int w = tex.width, h = tex.height;
                RenderTexture rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Default);
                RenderTexture prev = RenderTexture.active;
                Texture2D copy = null;
                try
                {
                    Graphics.Blit(tex, rt);
                    RenderTexture.active = rt;
                    copy = new Texture2D(w, h, TextureFormat.ARGB32, false);
                    copy.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                    copy.Apply();
                    File.WriteAllBytes(outPath, copy.EncodeToPNG());
                }
                catch (Exception ex)
                {
                    return Fail("export threw: " + ex.GetType().Name + ": " + ex.Message, new { texPath = tp, resolved = true });
                }
                finally
                {
                    RenderTexture.active = prev;
                    RenderTexture.ReleaseTemporary(rt);
                    if (copy != null) UnityEngine.Object.Destroy(copy);
                }
                if (!File.Exists(outPath)) return Fail("the PNG write returned but no file exists at '" + outPath + "'.");
                return (object)new
                {
                    success = true,
                    texPath = tp,
                    resolved = true,
                    textureName = tex.name,
                    width = w,
                    height = h,
                    format = tex.format.ToString(),
                    path = outPath,
                    fileSizeBytes = new FileInfo(outPath).Length,
                    ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }
    }
}
