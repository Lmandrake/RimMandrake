# Patterns: short code for the parts of a menu

All blocks of this page were compiled together, with `using System; System.Collections.Generic; RimWorld; UnityEngine;
Verse; Verse.Sound`, against the DLLs of 1.6.4871 (net472, as our mods build) and of 1.7.5041 (net10.0): no error, no
warning. None was run in a game. The names (`MenuTex`, `Kit`, `Slide`) are samples; the real kit is described in
`~/hansolo/concepts/MenuCraft/DESIGN.md`.

## A label that measures itself and tells of a cut

In dev mode this names each text that its place cuts. So a walk through the menus in each language and scale is a test.

```csharp
/// <summary>A label that takes the height it needs and gives it back. In dev mode it names a text that its place cuts.</summary>
internal static float Words(float x, float y, float width, string text, Color? colour = null, float room = 0f)
{
    float tall = Text.CalcHeight(text, width);
    if (Prefs.DevMode && room > 0f && tall > room + 0.5f)
        Log.WarningOnce($"[Menu] CUT TEXT: needs {tall:0}, has {room:0}, wide {width:0}: {text}", text.GetHashCode() ^ (int)width);
    using (new TextBlock(GameFont.Small, TextAnchor.UpperLeft, true)) // puts font, anchor and wrap back, also after an exception
    {
        GUI.color = colour ?? Color.white;
        Widgets.Label(new Rect(x, y, width, tall), text);
        GUI.color = Color.white;
    }
    return tall;
}
```

## Motion on the real clock

Ask `At(now)` as often as you like: it depends on the time only, so several events in one frame do no harm.

```csharp
/// <summary>One motion on the real clock. It is a function of the time, so it may be asked in every event of a frame.
/// No game type: an offline test can run it.</summary>
public sealed class Slide
{
    private float from, to, start, seconds;
    public Slide(float at) { from = to = at; }
    public float Target => to;
    public void Go(float target, float now, float inSeconds)
    {
        if (target == to) return;
        from = At(now);              // from where it stands now: a change of mind halfway makes no jump
        to = target; start = now; seconds = inSeconds;
    }
    public float At(float now)
    {
        if (seconds <= 0f || now - start >= seconds) return to;
        float left = 1f - Math.Max(0f, now - start) / seconds;
        return from + (to - from) * (1f - left * left * left);      // fast at first, then slow
    }
}
```

## A veil: a fade that holds for every widget

```csharp
/// <summary>Fades what is already drawn, whatever drew it. t runs from 0 (hidden) to 1 (plain).</summary>
internal static void Veil(Rect r, Color ground, float t)
{
    if (t >= 1f || Event.current.type != EventType.Repaint) return;
    ground.a = 1f - Mathf.Clamp01(t);
    Widgets.DrawBoxSolid(r, ground);
}
```

## Textures and colours, loaded once

```csharp
[StaticConstructorOnStartup]                                       // textures load on the main thread, once
internal static class MenuTex
{
    internal static readonly Texture2D Proud = ContentFinder<Texture2D>.Get("RM_Menu/Proud", false) ?? BaseContent.WhiteTex;
    internal static readonly Color Card = new ColorInt(32, 36, 40).ToColor, CardEdge = new ColorInt(66, 73, 82).ToColor,
        Gold = new ColorInt(222, 178, 96).ToColor, Quiet = new ColorInt(172, 172, 172).ToColor;
}
```

## A list whose rows open in place and are answered in place

- The open row is a field, so the page comes back as the player left it.
- After an answer the next row takes the same place, and it is open at once: the button lies under the same mouse when
  the opened parts are alike in height. Give the answers a fixed distance from the head of the row.
- Rows out of sight are measured, not drawn. When `OpenHeight` is costly, keep its value for each row, and drop it when
  the width, the language or the row changes.
- The list changes after the loop, never in it.

```csharp
/// <summary>Rows that open where they stand and are answered there. The list itself lives with the caller.</summary>
public sealed class OpenRows<T> where T : class
{
    public Func<T, float, float> OpenHeight;        // (row, width) -> height of the opened part; measured with CalcHeight
    public Action<Rect, T> DrawClosed;              // the head of a row, always seen
    public Func<Rect, T, bool> DrawOpen;            // the opened part; true = answered, the row goes
    public float Head = 54f, Gap = 6f, Seconds = 0.15f;
    public T Open;                                  // kept between two openings of the window
    private Vector2 scroll;
    private readonly Slide slide = new Slide(1f);

    public void Draw(Rect view, List<T> rows)
    {
        float now = Time.realtimeSinceStartup;      // runs on while the game is paused
        float grown = slide.At(now), width = view.width - GenUI.ScrollBarWidth;
        float total = 0f;
        foreach (T row in rows) total += Height(row, width, grown);
        T answered = null, clicked = null;

        Widgets.BeginScrollView(view, ref scroll, new Rect(0f, 0f, width, total));
        try
        {
            float y = 0f;
            foreach (T row in rows)
            {
                float h = Height(row, width, grown);
                if (y + h > scroll.y && y < scroll.y + view.height)          // what is out of sight costs nothing
                {
                    Rect all = new Rect(0f, y, width, h - Gap), head = new Rect(0f, y, width, Head);
                    Widgets.DrawBoxSolidWithOutline(all, MenuTex.Card, row == Open ? MenuTex.Gold : MenuTex.CardEdge);
                    if (Mouse.IsOver(head)) Widgets.DrawLightHighlight(head);
                    DrawClosed(head, row);
                    if (row == Open)
                    {
                        // The words stand at their last place from the start. The group cuts what is not yet open.
                        Rect part = new Rect(0f, y + Head, width, all.height - Head);
                        Widgets.BeginGroup(part);
                        try
                        {
                            Rect whole = new Rect(0f, 0f, width, OpenHeight(row, width));
                            if (DrawOpen(whole, row)) answered = row;        // clicks count from the first frame
                            Kit.Veil(new Rect(1f, 0f, width - 2f, part.height - 1f), MenuTex.Card, grown);
                        }
                        finally { Widgets.EndGroup(); }
                    }
                    else if (Widgets.ButtonInvisible(head)) clicked = row;
                }
                y += h;
            }
        }
        finally { Widgets.EndScrollView(); }

        // Only now may the list change: a change inside the loop breaks this very event.
        if (answered != null)
        {
            int i = rows.IndexOf(answered);
            rows.RemoveAt(i);
            Open = rows.Count == 0 ? null : rows[Math.Min(i, rows.Count - 1)];  // the next one stands under the same mouse
        }
        else if (clicked != null)
        {
            Open = clicked;
            slide.Go(0f, now, 0f);
            slide.Go(1f, now, Seconds);
            SoundDefOf.TabOpen.PlayOneShotOnCamera();
        }
    }

    private float Height(T row, float width, float grown) => Head + Gap + (row == Open ? OpenHeight(row, width) * grown : 0f);
}
```

For a page with one large card instead of a list, keep the index and use the same rule: remove, clamp the index, and draw
the next card in the same rect.

## Answers that share a row by the length of their words

```csharp
/// <summary>A row of answers that share the width by the length of their words, in every language. Returns the pressed one, or -1.</summary>
internal static int Answers(Rect row, IList<string> words, float gap = 8f)
{
    float need = 0f;
    for (int i = 0; i < words.Count; i++) need += words[i].GetWidthCached() + 24f;   // GetWidthCached measures in the font of now
    float spare = (row.width - gap * (words.Count - 1) - need) / words.Count;
    if (spare < 0f)                                                 // too narrow: one under the other, never cut
    {
        int hit = -1;
        for (int i = 0; i < words.Count; i++)
            if (Widgets.ButtonText(new Rect(row.x, row.y + i * (row.height + 4f), row.width, row.height), words[i])) hit = i;
        return hit;                                                 // the caller asked AnswersHeight with the same width before
    }
    int pressed = -1;
    float x = row.x;
    for (int i = 0; i < words.Count; i++)
    {
        float w = words[i].GetWidthCached() + 24f + spare;
        if (Widgets.ButtonText(new Rect(x, row.y, w, row.height), words[i])) pressed = i;
        x += w + gap;
    }
    return pressed;
}
```

## A living portrait

```csharp
/// <summary>A living portrait. One fixed size for each use: every new size makes the game a new picture.</summary>
internal static void Face(Rect r, Pawn pawn)
{
    Widgets.DrawBoxSolidWithOutline(r, new ColorInt(14, 17, 20).ToColor, MenuTex.CardEdge);
    if (pawn == null || pawn.Discarded) return;
    // the camera a little up and nearer: head and shoulders fill the square
    RenderTexture face = PortraitsCache.Get(pawn, new Vector2(84f, 84f), Rot4.South, new Vector3(0f, 0f, 0.28f), 1.55f);
    GUI.DrawTexture(r.ContractedBy(1f), face, ScaleMode.ScaleToFit);
    if (Mouse.IsOver(r)) TooltipHandler.TipRegion(r, new TipSignal(() => pawn.LabelShortCap, pawn.thingIDNumber ^ 0x51A7));
}
```

## A main tab with tabs, a safe draw and one honest error

```csharp
public class MainTabWindow_Sample : MainTabWindow
{
    private enum Page { Waiting, People, Aside }
    private static Page page;                                       // static: the page that you left is the page that you find
    private readonly List<TabRecord> tabs = new List<TabRecord>();
    private bool broken;

    // Never larger than the smallest screen that the game allows: 1024 x 768 less the bottom bar of 35.
    public override Vector2 RequestedTabSize => new Vector2(1010f, 684f);

    public override void PreOpen()
    {
        base.PreOpen();
        broken = false;
        tabs.Clear();                                               // once for each opening, not once for each event
        tabs.Add(new TabRecord("RM_Menu_Waiting".Translate(), () => page = Page.Waiting, () => page == Page.Waiting));
        tabs.Add(new TabRecord("RM_Menu_People".Translate(), () => page = Page.People, () => page == Page.People));
        tabs.Add(new TabRecord("RM_Menu_Aside".Translate(), () => page = Page.Aside, () => page == Page.Aside));
    }

    public override void DoWindowContents(Rect rect)
    {
        if (broken) { Widgets.Label(rect, "RM_Menu_Broken".Translate()); return; }
        try
        {
            Rect body = rect;
            body.yMin += TabDrawer.TabHeight;                       // tabs are drawn ABOVE the rect that you give
            Widgets.DrawMenuSection(body);
            TabDrawer.DrawTabs(body, tabs);
            // ... one method for each page, each with its own scroll position
        }
        catch (Exception e)
        {
            broken = true;                                          // one error and one honest sentence, not one error each frame
            Log.Error("[Menu] the page stopped drawing: " + e);
        }
        finally
        {
            Text.Font = GameFont.Small; Text.Anchor = TextAnchor.UpperLeft; Text.WordWrap = true; GUI.color = Color.white;
        }
    }
}
```

The `finally` puts the Text state right. The scroll views and groups inside have their own `finally` (the list above).

## Two rivals side by side

```csharp
/// <summary>Two rivals side by side: each line takes the height of the taller one, so that like stands beside like.</summary>
internal static float SideBySide(Rect r, IList<string> left, IList<string> right)
{
    float half = (r.width - 24f) / 2f, y = r.y;
    for (int i = 0; i < left.Count; i++)
    {
        float h = Mathf.Max(Text.CalcHeight(left[i], half), Text.CalcHeight(right[i], half));
        if (left[i] != right[i]) Widgets.DrawBoxSolid(new Rect(r.x, y, r.width, h), new Color(1f, 1f, 1f, 0.04f)); // only what differs
        Widgets.Label(new Rect(r.x, y, half, h), left[i]);
        Widgets.Label(new Rect(r.x + half + 24f, y, half, h), right[i]);
        y += h + 4f;
    }
    return y - r.y;
}
```

## Drag to put in order

```csharp
private static int group = -1;                                      // kept: NewGroup answers -1 in every event but Repaint
internal static void DragList(Rect r, List<string> order)
{
    if (Event.current.type == EventType.Repaint)
        group = ReorderableWidget.NewGroup((from, to) =>
        {
            string moved = order[from];
            order.Insert(to, moved);                                // "to" counts before the old place is taken out
            order.RemoveAt(from < to ? from : from + 1);
        }, ReorderableDirection.Vertical, r);
    for (int i = 0; i < order.Count; i++)
    {
        Rect line = new Rect(r.x, r.y + i * 30f, r.width, 28f);
        if (Mouse.IsOver(line)) Widgets.DrawLightHighlight(line);
        GUI.DrawTexture(new Rect(line.x + 4f, line.y + 2f, 24f, 24f), TexButton.DragHash);   // the sign that a row can be dragged
        Widgets.Label(new Rect(line.x + 34f, line.y + 3f, line.width - 34f, 24f), order[i]);
        ReorderableWidget.Reorderable(group, line);
    }
}
```

## Search

```csharp
private static readonly QuickSearchWidget search = new QuickSearchWidget();
private static readonly List<ThingDef> found = new List<ThingDef>();
internal static void SearchBox(Rect r, List<ThingDef> all)
{
    void Refill()                                                   // when the words change, not in every frame
    {
        found.Clear();
        foreach (ThingDef d in all) if (search.filter.Matches(d.label)) found.Add(d);
        search.noResultsMatched = found.Count == 0;                 // the box turns red
    }
    search.OnGUI(r, Refill, Refill);
    if (search.noResultsMatched && search.filter.Active)
        Widgets.Label(new Rect(r.x, r.yMax + 8f, r.width, 44f), "RM_Menu_NothingFound".Translate(search.filter.Text));
}
```

Search the label, the tooltip and the words of the section. When nothing matches, say so and offer to clear the words.

## One setting

```csharp
/// <summary>One setting: the words on the left, the switch in one column on the right, and the way back beside it.</summary>
internal static float Setting(float x, float y, float width, string label, string says, ref bool value, bool shipped, string needs = null)
{
    const float Column = 208f;
    float words = width - Column - 34f;
    float tall = Text.CalcHeight(label, words), h = tall + (says == null ? 0f : Text.CalcHeight(says, words) - 4f) + 16f;
    Rect row = new Rect(x, y, width, h);
    Widgets.DrawHighlightIfMouseover(row);
    Kit.Words(x + 12f, y + 7f, words, label, needs == null ? Color.white : Color.grey);
    if (says != null) Kit.Words(x + 12f, y + 4f + tall, words, says, MenuTex.Quiet);
    if (needs != null) { Kit.Words(row.xMax - Column, row.center.y - 11f, Column - 8f, needs, Color.grey); return h; }  // it says what it waits for
    Vector2 box = new Vector2(row.xMax - 34f, row.center.y - 12f);
    if (value != shipped && Widgets.ButtonImage(new Rect(box.x - 200f, box.y, 24f, 24f), TexUI.RotLeftTex)) value = shipped;
    else if (Widgets.ButtonInvisible(new Rect(row.xMax - Column + 32f, y, Column - 32f, h)))        // a large place to hit
    {
        value = !value;
        (value ? SoundDefOf.Checkbox_TurnedOn : SoundDefOf.Checkbox_TurnedOff).PlayOneShotOnCamera();
    }
    Widgets.CheckboxDraw(box.x, box.y, value, false);
    return h;
}
```

A slider row has the same shape: `Widgets.HorizontalSlider` in the right column, the value beside it, and a two-pixel mark
at the shipped value. Use `Listing_Standard` for a page of plain rows: set `maxOneColumn = true` before `Begin`.
