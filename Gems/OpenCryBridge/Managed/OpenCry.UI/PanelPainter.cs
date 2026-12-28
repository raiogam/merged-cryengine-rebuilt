// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Runtime.CompilerServices;
using Sandbox;
using Sandbox.UI;
using SkiaSharp;
using Topten.RichTextKit;
using RichText = Topten.RichTextKit.TextBlock;
using TextBlock = Sandbox.UI.TextBlock;

namespace OpenCry.UI;

/// <summary>
/// Draws a laid out panel tree with Skia. Covers backgrounds, gradients, images, borders, rounded corners,
/// box shadows, outlines, text with effects, selection, carets, clipping, opacity and transforms.
/// Filters, masks, border images and OnDraw overrides in game code need the GPU painter and are skipped.
/// </summary>
internal sealed class PanelPainter : IDisposable
{
    private SKSurface? _surface;
    private byte[] _pixels = [];
    private byte[] _shown = [];
    private readonly ConditionalWeakTable<byte[], SKImage> _images = [];
    private readonly SKPaint _paint = new() { IsAntialias = true };

    public int Width { get; private set; }
    public int Height { get; private set; }
    public ReadOnlySpan<byte> Pixels => _pixels;

    /// <summary>Returns true when the picture differs from the last one.</summary>
    public bool Paint(RootPanel root, int width, int height)
    {
        if (_surface is null || width != Width || height != Height)
        {
            _surface?.Dispose();
            _surface = SKSurface.Create(new SKImageInfo(width, height, SKColorType.Rgba8888, SKAlphaType.Premul))
                ?? throw new InvalidOperationException($"Could not make a {width}x{height} surface.");
            (Width, Height) = (width, height);
            _pixels = new byte[width * height * 4];
            _shown = [];
        }

        _surface.Canvas.Clear(SKColors.Transparent);
        Draw(_surface.Canvas, root);
        foreach (var overlay in root.FixedOverlays) Draw(_surface.Canvas, overlay);

        var info = new SKImageInfo(width, height, SKColorType.Rgba8888, SKAlphaType.Unpremul);
        unsafe
        {
            fixed (byte* pixels = _pixels)
                if (!_surface.ReadPixels(info, (nint)pixels, info.RowBytes, 0, 0)) throw new InvalidOperationException("Could not read the panels.");
        }
        if (_pixels.AsSpan().SequenceEqual(_shown)) return false;
        if (_shown.Length != _pixels.Length) _shown = new byte[_pixels.Length];
        _pixels.CopyTo(_shown, 0);
        return true;
    }

    private void Draw(SKCanvas canvas, Panel panel)
    {
        if (panel.ComputedStyle is not { } style || !panel.IsVisible) return;
        // A fixed panel is drawn apart from its parents, so it needs their opacity as well.
        var opacity = Math.Clamp(panel.IsFixed ? panel.Opacity : style.Opacity ?? 1, 0, 1);
        if (opacity <= 0) return;

        var saved = canvas.Save();
        // The global matrix takes the screen to the panel, which is what hit tests need. Drawing goes the other way.
        canvas.SetMatrix(panel.GlobalMatrixInverted is { } matrix ? ToSkia(matrix) : SKMatrix.Identity);
        // Opacity covers the panel and everything in it as one picture.
        if (opacity < 1)
        {
            using var layer = new SKPaint { Color = SKColors.White.WithAlpha((byte)(opacity * 255 + 0.5f)) };
            canvas.SaveLayer(layer);
        }

        var box = panel.Box.Rect;
        if (panel.LayoutTree?.IsInlineParticipant != true && box.Width > 0 && box.Height > 0)
        {
            var radii = style.GetBorderRadii(box);
            var outer = Rounded(box, radii);
            Shadows(canvas, style, box, outer, inset: false);
            Background(canvas, panel, style, box, outer);
            Border(canvas, style, box, radii);
            Content(canvas, panel, style);
            var padding = panel.Box.ClipRect;
            Shadows(canvas, style, padding, Rounded(padding, radii.Inner(style.GetBorderWidths(1))), inset: true);
            Outline(canvas, panel, style, box, radii);
        }

        if (panel.HasChildren)
        {
            var clipped = style.Overflow is { } overflow && overflow != OverflowMode.Visible;
            var clip = canvas.Save();
            if (clipped)
                canvas.ClipRoundRect(Rounded(panel.Box.ClipRect, style.GetBorderRadii(box).Inner(style.GetBorderWidths(1))), antialias: true);
            panel.SortRenderChildren();
            foreach (var child in panel._renderChildren ?? [])
                if (!child.IsFixed) Draw(canvas, child);
            canvas.RestoreToCount(clip);
        }
        canvas.RestoreToCount(saved);
    }

    // ---- Boxes ---------------------------------------------------------------------------

    private void Background(SKCanvas canvas, Panel panel, Styles style, Rect box, SKRoundRect shape)
    {
        if (style.BackgroundColor is { a: > 0 } color) canvas.DrawRoundRect(shape, Fill(color));

        var gradient = style.BackgroundGradient;
        if (!gradient.ColorOffsets.IsDefaultOrEmpty)
        {
            using var shader = Gradient(gradient, box);
            var paint = Fill(style.BackgroundTint ?? Color.White);
            paint.Shader = shader;
            canvas.DrawRoundRect(shape, paint);
            paint.Shader = null;
        }
        else if (style.BackgroundImage is { } texture && texture != Texture.Invalid) Image(canvas, panel, style, texture, box, shape, Length.Auto);
    }

    private void Image(SKCanvas canvas, Panel panel, Styles style, Texture texture, Rect box, SKRoundRect shape, Length fit)
    {
        if (!texture.IsValid() || Load(texture) is not { } image) return;
        static Length Or(Length? value, Length other) => value is { } v && v.Unit != LengthUnit.Undefined ? v : other;
        var tile = ImageRect.Calculate(new ImageRect.Input
        {
            Image = texture,
            PanelRect = new Rect(Vector2.Zero, box.Size),
            ScaleToScreen = panel.ScaleToScreen,
            DefaultSize = fit,
            ImageSizeX = Or(style.BackgroundSizeX, fit),
            ImageSizeY = Or(style.BackgroundSizeY, fit),
            ImagePositionX = style.BackgroundPositionX,
            ImagePositionY = style.BackgroundPositionY,
        }).Rect;
        if (tile.z <= 0 || tile.w <= 0) return;

        var saved = canvas.Save();
        canvas.ClipRoundRect(shape, antialias: true);
        var sampling = style.ImageRendering == ImageRendering.Point
            ? new SKSamplingOptions(SKFilterMode.Nearest)
            : new SKSamplingOptions(SKFilterMode.Linear, SKMipmapMode.Linear);
        var tint = style.BackgroundTint ?? Color.White;
        using var filter = tint == Color.White ? null : SKColorFilter.CreateBlendMode(ToSkia(tint), SKBlendMode.Modulate);
        var paint = Fill(Color.White);
        paint.ColorFilter = filter;

        var repeat = style.BackgroundRepeat ?? BackgroundRepeat.Repeat;
        var (acrossX, acrossY) = (repeat is BackgroundRepeat.Repeat or BackgroundRepeat.RepeatX, repeat is BackgroundRepeat.Repeat or BackgroundRepeat.RepeatY);
        var matrix = SKMatrix.CreateScale(tile.z / image.Width, tile.w / image.Height)
            .PostConcat(SKMatrix.CreateTranslation(box.Left + tile.x, box.Top + tile.y));
        using var shader = image.ToShader(acrossX ? SKShaderTileMode.Repeat : SKShaderTileMode.Decal,
            acrossY ? SKShaderTileMode.Repeat : SKShaderTileMode.Decal, sampling, matrix);
        paint.Shader = shader;
        canvas.DrawRect(ToSkia(box), paint);
        (paint.Shader, paint.ColorFilter) = (null, null);
        canvas.RestoreToCount(saved);
    }

    /// <summary>Pixels are decoded once and kept as long as the texture keeps them.</summary>
    private SKImage? Load(Texture texture)
    {
        if (texture.InitialPixels is not { } pixels) return null;
        if (_images.TryGetValue(pixels, out var known)) return known;
        var type = texture.ImageFormat switch
        {
            ImageFormat.RGBA8888 => SKColorType.Rgba8888,
            ImageFormat.BGRA8888 => SKColorType.Bgra8888,
            _ => SKColorType.Unknown,
        };
        var info = new SKImageInfo(texture.Width, texture.Height, type, SKAlphaType.Unpremul);
        if (type == SKColorType.Unknown || pixels.Length < info.BytesSize) return null;
        var image = SKImage.FromPixelCopy(info, pixels);
        _images.Add(pixels, image);
        return image;
    }

    private void Border(SKCanvas canvas, Styles style, Rect box, in BorderRadii radii)
    {
        var width = style.GetBorderWidths(1); // left, top, right, bottom
        if (width.x <= 0 && width.y <= 0 && width.z <= 0 && width.w <= 0) return;
        Color left = style.BorderLeftColor ?? default, top = style.BorderTopColor ?? default;
        Color right = style.BorderRightColor ?? default, bottom = style.BorderBottomColor ?? default;
        var inside = new Rect(box.Left + width.x, box.Top + width.y, MathF.Max(0, box.Width - width.x - width.z), MathF.Max(0, box.Height - width.y - width.w));
        var (outer, inner) = (Rounded(box, radii), Rounded(inside, radii.Inner(width)));

        if (left == top && top == right && right == bottom)
        {
            if (left.a > 0) canvas.DrawRoundRectDifference(outer, inner, Fill(left));
            return;
        }
        // Each side is the ring cut along the lines that join the outer and inner corners.
        Side(left, box.TopLeft, inside.TopLeft, inside.BottomLeft, box.BottomLeft);
        Side(top, box.TopRight, inside.TopRight, inside.TopLeft, box.TopLeft);
        Side(right, box.BottomRight, inside.BottomRight, inside.TopRight, box.TopRight);
        Side(bottom, box.BottomLeft, inside.BottomLeft, inside.BottomRight, box.BottomRight);

        void Side(Color color, Vector2 a, Vector2 b, Vector2 c, Vector2 d)
        {
            if (color.a <= 0) return;
            using var builder = new SKPathBuilder();
            builder.MoveTo(a.x, a.y);
            builder.LineTo(b.x, b.y);
            builder.LineTo(c.x, c.y);
            builder.LineTo(d.x, d.y);
            builder.Close();
            using var part = builder.Detach();
            var saved = canvas.Save();
            canvas.ClipPath(part, antialias: true);
            canvas.DrawRoundRectDifference(outer, inner, Fill(color));
            canvas.RestoreToCount(saved);
        }
    }

    private void Outline(SKCanvas canvas, Panel panel, Styles style, Rect box, in BorderRadii radii)
    {
        var width = style.OutlineWidth?.GetPixels(1) ?? 0;
        if (width <= 0 || style.OutlineColor is not { a: > 0 } color) return;
        var offset = style.OutlineOffset?.GetPixels(1) ?? 0;
        canvas.DrawRoundRectDifference(Rounded(box.Grow(offset + width), radii.Grow(offset + width)), Rounded(box.Grow(offset), radii.Grow(offset)), Fill(color));
    }

    private void Shadows(SKCanvas canvas, Styles style, Rect box, SKRoundRect shape, bool inset)
    {
        if (style.BoxShadow is not { Count: > 0 } shadows) return;
        // The first shadow in the list is on top.
        for (var i = shadows.Count - 1; i >= 0; i--)
        {
            var shadow = shadows[i];
            if (shadow.Inset != inset || shadow.Color.a <= 0) continue;
            var saved = canvas.Save();
            canvas.ClipRoundRect(shape, inset ? SKClipOperation.Intersect : SKClipOperation.Difference, antialias: true);
            using var blur = shadow.Blur > 0 ? SKMaskFilter.CreateBlur(SKBlurStyle.Normal, shadow.Blur * 0.5f) : null;
            var paint = Fill(shadow.Color);
            paint.MaskFilter = blur;
            using var moved = new SKRoundRect(shape);
            var grow = inset ? -shadow.Spread : shadow.Spread;
            moved.Inflate(grow, grow);
            moved.Offset(shadow.OffsetX, shadow.OffsetY);
            if (inset)
            {
                // The shadow comes from a frame around the box that is larger than any blur or offset.
                var reach = shadow.Blur * 2 + MathF.Abs(shadow.OffsetX) + MathF.Abs(shadow.OffsetY) + MathF.Abs(shadow.Spread) + 1;
                using var frame = new SKRoundRect(ToSkia(box.Grow(reach)));
                canvas.DrawRoundRectDifference(frame, moved, paint);
            }
            else canvas.DrawRoundRect(moved, paint);
            paint.MaskFilter = null;
            canvas.RestoreToCount(saved);
        }
    }

    // ---- Content -------------------------------------------------------------------------

    private void Content(SKCanvas canvas, Panel panel, Styles style)
    {
        if (panel is Label words && words._textBlock is { } text)
        {
            if (text.BlockSize == default && !string.IsNullOrEmpty(text.Text)) text.SizeFinalized(words.Box.RectInner.Width, words.Box.RectInner.Height);
            if (BlockOf(text) is { } block && !string.IsNullOrEmpty(text.Text))
                Text(canvas, text, block, BlockOrigin(text, style, TextLayoutRect(words)));
        }
        else if (panel is Sandbox.UI.Image { Texture: { } texture })
        {
            var fit = style.ObjectFit switch
            {
                ObjectFit.Contain => Length.Contain,
                ObjectFit.Cover => Length.Cover,
                ObjectFit.Fill => Length.Percent(100)!.Value,
                _ => Length.Auto,
            };
            Image(canvas, panel, style, texture, panel.Box.Rect, Rounded(panel.Box.Rect, style.GetBorderRadii(panel.Box.Rect)), fit);
        }
        else if (panel is TextEntry { HasFocus: true } entry)
        {
            var label = LabelOf(entry);
            label.ShouldDrawSelection = true;
            if (label.HasSelection() || RealTime.NowDouble % 1.0 > 0.5) return;
            var caret = Rect.Intersect(label.GetCaretRect(entry.CaretPosition), entry.Box.RectInner);
            if (caret.Height > 0)
                canvas.DrawRect(MathF.Floor(caret.Left), caret.Top, MathF.Max(1, panel.ScaleToScreen), caret.Height, Fill(style.CaretColor ?? style.FontColor ?? Color.White));
        }
    }

    private void Text(SKCanvas canvas, TextBlock text, RichText block, Vector2 origin)
    {
        foreach (var line in block.Lines)
            foreach (var run in line.Runs)
            {
                if (run.RunKind == FontRunKind.TrailingWhitespace) continue;
                if (run.Style.BackgroundColor.Alpha > 0 && run.RunKind == FontRunKind.Normal)
                    canvas.DrawRect(origin.x + run.XCoord, origin.y + line.YCoord, run.Width, line.Height, Fill(run.Style.BackgroundColor));
                foreach (var effect in run.Style.TextEffects ?? [])
                {
                    var paint = Fill(effect.Color);
                    using var blur = effect.BlurSize > 0 ? SKMaskFilter.CreateBlur(SKBlurStyle.Normal, effect.BlurSize) : null;
                    paint.MaskFilter = blur;
                    if (effect.Width > 0) (paint.Style, paint.StrokeWidth, paint.StrokeJoin) = (SKPaintStyle.StrokeAndFill, effect.Width, SKStrokeJoin.Round);
                    Glyphs(canvas, run, origin + new Vector2(effect.Offset.X, effect.Offset.Y), paint);
                    (paint.MaskFilter, paint.Style) = (null, SKPaintStyle.Fill);
                }
            }

        if (text.ShouldDrawSelection && text.SelectionStart != text.SelectionEnd)
        {
            var (from, to) = (Math.Min(text.SelectionStart, text.SelectionEnd), Math.Max(text.SelectionStart, text.SelectionEnd));
            for (var i = from; i < to; i++)
            {
                Rect a = text.CaretRect(i), b = text.CaretRect(i + 1);
                if (b.Left > a.Left && b.Top == a.Top)
                    canvas.DrawRect(origin.x + block.MeasuredPadding.Left + a.Left, origin.y + a.Top, b.Left - a.Left, a.Height, Fill(text.SelectionColor));
            }
        }

        foreach (var line in block.Lines)
            foreach (var run in line.Runs)
            {
                if (run.RunKind == FontRunKind.TrailingWhitespace) continue;
                var paint = Fill(run.Style.TextColor);
                Glyphs(canvas, run, origin, paint);
                Decorations(canvas, run, line, origin);
            }
    }

    private static void Glyphs(SKCanvas canvas, FontRun run, Vector2 origin, SKPaint paint)
    {
        if (run.RunKind == FontRunKind.Tabs || run.Glyphs.Length == 0 || run.Typeface is null) return;
        using var font = new SKFont(run.Typeface, run.Style.FontSize) { Subpixel = true, Edging = SKFontEdging.Antialias, Hinting = SKFontHinting.None };
        using var builder = new SKTextBlobBuilder();
        builder.AddPositionedRun(run.Glyphs.AsSpan(), font, run.GlyphPositions.AsSpan());
        using var blob = builder.Build();
        if (blob is not null) canvas.DrawText(blob, origin.x, origin.y, paint);
    }

    private void Decorations(SKCanvas canvas, FontRun run, TextLine line, Vector2 origin)
    {
        var baseline = origin.y + line.YCoord + line.BaseLine;
        var thickness = MathF.Max(1, run.Style.FontSize / 14);
        var paint = Fill(run.Style.UnderlineColor ?? run.Style.TextColor);
        if (run.Style.Underline != UnderlineStyle.None)
            canvas.DrawRect(origin.x + run.XCoord, baseline + thickness * 1.5f, run.Width, thickness, paint);
        if (run.Style.StrikeThrough != StrikeThroughStyle.None)
            canvas.DrawRect(origin.x + run.XCoord, baseline - run.Style.FontSize * 0.3f, run.Width, thickness, paint);
    }

    // The panel system keeps these to itself, since its own painter is the only expected reader.
    [UnsafeAccessor(UnsafeAccessorKind.Field, Name = "Block")] private static extern ref RichText? BlockOf(TextBlock text);
    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "get_Label")] private static extern Label LabelOf(TextEntry entry);
    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "GetBlockOrigin")] private static extern Vector2 BlockOrigin(TextBlock text, Styles style, Rect rect);
    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "get_TextLayoutRect")] private static extern Rect TextLayoutRect(Label label);

    // ---- Conversions ---------------------------------------------------------------------

    private static SKShader Gradient(in GradientInfo info, Rect box)
    {
        var count = info.ColorOffsets.Length;
        var (colors, stops) = (new SKColorF[count], new float[count]);
        var size = box.Size;
        var centre = new SKPoint(box.Left + info.OffsetX.GetPixels(size.x), box.Top + info.OffsetY.GetPixels(size.y));

        SKPoint start = default, end = default;
        var length = 1f;
        var radius = Vector2.One;
        if (info.GradientType == GradientInfo.GradientTypes.Linear)
        {
            // CSS: the line runs through the centre and is long enough for the corners to get the end colours.
            var direction = info.Corner switch
            {
                GradientInfo.Corners.TopLeft => new Vector2(-size.y, -size.x),
                GradientInfo.Corners.TopRight => new Vector2(size.y, -size.x),
                GradientInfo.Corners.BottomLeft => new Vector2(-size.y, size.x),
                GradientInfo.Corners.BottomRight => new Vector2(size.y, size.x),
                _ => new Vector2(MathF.Sin(info.Angle), MathF.Cos(info.Angle)),
            };
            direction = direction.Normal;
            length = MathF.Abs(direction.x) * size.x + MathF.Abs(direction.y) * size.y;
            var middle = box.Center;
            (start, end) = (ToPoint(middle - direction * length / 2), ToPoint(middle + direction * length / 2));
        }
        else if (info.GradientType != GradientInfo.GradientTypes.Conic)
        {
            radius = Radius(info, new Vector2(centre.X - box.Left, centre.Y - box.Top), size);
            length = radius.x;
        }

        for (var i = 0; i < count; i++)
        {
            var stop = info.ColorOffsets[i];
            colors[i] = new SKColorF(stop.color.r, stop.color.g, stop.color.b, stop.color.a);
            stops[i] = stop.offset is { } offset ? stop.offsetIsPixels ? offset / MathF.Max(length, 1e-3f) : offset : float.NaN;
        }
        FillStops(stops);

        return info.GradientType switch
        {
            GradientInfo.GradientTypes.Linear => SKShader.CreateLinearGradient(start, end, colors, SKColorSpace.CreateSrgb(), stops, SKShaderTileMode.Clamp),
            GradientInfo.GradientTypes.Conic => SKShader.CreateSweepGradient(centre, colors, SKColorSpace.CreateSrgb(), stops,
                SKMatrix.CreateRotation(info.Angle - MathF.PI / 2, centre.X, centre.Y)),
            _ => SKShader.CreateRadialGradient(centre, MathF.Max(radius.x, 1e-3f), colors, SKColorSpace.CreateSrgb(), stops, SKShaderTileMode.Clamp,
                SKMatrix.CreateScale(1, radius.y / MathF.Max(radius.x, 1e-3f), centre.X, centre.Y)),
        };
    }

    private static Vector2 Radius(in GradientInfo info, Vector2 at, Vector2 size)
    {
        var far = new Vector2(MathF.Max(at.x, size.x - at.x), MathF.Max(at.y, size.y - at.y));
        var near = new Vector2(MathF.Min(at.x, size.x - at.x), MathF.Min(at.y, size.y - at.y));
        var closest = info.SizeMode is GradientInfo.RadialSizeMode.ClosestSide or GradientInfo.RadialSizeMode.ClosestCorner;
        var side = closest ? near : far;
        var corner = info.SizeMode is GradientInfo.RadialSizeMode.ClosestCorner or GradientInfo.RadialSizeMode.FarthestCorner;
        if (info.Circle) return new Vector2(corner ? side.Length : closest ? MathF.Min(side.x, side.y) : MathF.Max(side.x, side.y));
        return corner ? side * MathF.Sqrt(2) : side;
    }

    /// <summary>Stops without a position are spread between their neighbours, and none goes backwards.</summary>
    internal static void FillStops(float[] stops)
    {
        if (stops.Length == 0) return;
        if (float.IsNaN(stops[0])) stops[0] = 0;
        if (float.IsNaN(stops[^1])) stops[^1] = 1;
        for (var i = 1; i < stops.Length; i++)
        {
            if (float.IsNaN(stops[i]))
            {
                var next = i;
                while (float.IsNaN(stops[next])) next++;
                stops[i] = stops[i - 1] + (stops[next] - stops[i - 1]) / (next - i + 1);
            }
            stops[i] = MathF.Max(stops[i], stops[i - 1]);
        }
    }

    private SKPaint Fill(Color color) { _paint.Color = ToSkia(color); return _paint; }
    private SKPaint Fill(SKColorF color) { _paint.ColorF = color; return _paint; }

    private static SKRoundRect Rounded(Rect rect, in BorderRadii radii)
    {
        var shape = new SKRoundRect();
        shape.SetRectRadii(ToSkia(rect), [ToPoint(radii.TopLeft), ToPoint(radii.TopRight), ToPoint(radii.BottomRight), ToPoint(radii.BottomLeft)]);
        return shape;
    }

    private static SKMatrix ToSkia(Matrix matrix)
    {
        System.Numerics.Matrix4x4 m = matrix; // row vectors, so translation is in the last row
        return new SKMatrix(m.M11, m.M21, m.M41, m.M12, m.M22, m.M42, m.M14, m.M24, m.M44);
    }

    private static SKRect ToSkia(Rect rect) => new(rect.Left, rect.Top, rect.Right, rect.Bottom);
    private static SKPoint ToPoint(Vector2 v) => new(v.x, v.y);
    private static SKColor ToSkia(Color color)
    {
        static byte Byte(float v) => (byte)(Math.Clamp(v, 0, 1) * 255 + 0.5f);
        return new SKColor(Byte(color.r), Byte(color.g), Byte(color.b), Byte(color.a));
    }

    public void Dispose()
    {
        _surface?.Dispose();
        _paint.Dispose();
    }
}
