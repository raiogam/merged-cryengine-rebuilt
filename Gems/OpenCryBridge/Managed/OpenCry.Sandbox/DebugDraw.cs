// SPDX-License-Identifier: Apache-2.0 OR MIT
using OpenCry;

namespace Sandbox;

/// <summary>Lines that last one frame, in inches. O3DE draws them, so they show wherever its debug lines do.</summary>
public static class DebugDraw
{
    public static void Line(Vector3 from, Vector3 to, Color color) => Lines([from, to], color);

    public static void Box(BBox box, Color color)
    {
        Span<Vector3> points = stackalloc Vector3[24];
        var next = 0;
        for (var axis = 0; axis < 3; axis++)
            for (var corner = 0; corner < 4; corner++)
            {
                // The two other axes pick the edge. This axis runs along it.
                var (a, b) = ((axis + 1) % 3, (axis + 2) % 3);
                var from = box.Mins;
                if ((corner & 1) != 0) from[a] = box.Maxs[a];
                if ((corner & 2) != 0) from[b] = box.Maxs[b];
                var to = from;
                to[axis] = box.Maxs[axis];
                (points[next++], points[next++]) = (from, to);
            }
        Lines(points, color);
    }

    public static void Sphere(Vector3 centre, float radius, Color color, int segments = 24)
    {
        var points = new Vector3[segments * 6];
        for (var i = 0; i < segments; i++)
        {
            var (s0, c0) = MathF.SinCos(MathF.Tau * i / segments);
            var (s1, c1) = MathF.SinCos(MathF.Tau * (i + 1) / segments);
            (points[i * 6], points[i * 6 + 1]) = (new(c0, s0, 0), new(c1, s1, 0));
            (points[i * 6 + 2], points[i * 6 + 3]) = (new(c0, 0, s0), new(c1, 0, s1));
            (points[i * 6 + 4], points[i * 6 + 5]) = (new(0, c0, s0), new(0, c1, s1));
        }
        for (var i = 0; i < points.Length; i++) points[i] = centre + points[i] * radius;
        Lines(points, color);
    }

    /// <summary>One line through all points.</summary>
    public static void Path(IReadOnlyList<Vector3> points, Color color)
    {
        if (points.Count < 2) return;
        var lines = new Vector3[(points.Count - 1) * 2];
        for (var i = 0; i + 1 < points.Count; i++) (lines[i * 2], lines[i * 2 + 1]) = (points[i], points[i + 1]);
        Lines(lines, color);
    }

    /// <summary>Every two points make one line.</summary>
    public static void Lines(ReadOnlySpan<Vector3> points, Color color)
    {
        var converted = new System.Numerics.Vector3[points.Length];
        for (var i = 0; i < points.Length; i++) converted[i] = Units.ToO3de(points[i]);
        Engine.DrawLines(converted, new System.Numerics.Vector4(color.r, color.g, color.b, color.a));
    }
}
