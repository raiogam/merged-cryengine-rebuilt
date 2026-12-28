// SPDX-License-Identifier: Apache-2.0 OR MIT
using Nav;
using OpenCry;

namespace Sandbox;

/// <summary>
/// Path finding with the s&amp;box navigation library on O3DE's static collision. Distances are in inches.
/// Build reads the collision on the main thread and can take a moment on a large area, so call it when a level starts.
/// </summary>
public sealed class Navigation
{
    public float AgentHeight { get; init; } = 72;
    public float AgentRadius { get; init; } = 16;
    public float AgentStep { get; init; } = 18;
    public float AgentMaxSlope { get; init; } = 45;
    public float CellSize { get; init; } = 4;

    private NavMesh? _mesh;
    private NavQuery? _query;
    private readonly NavPath _path = new();

    public bool IsBuilt => _query is not null;

    /// <summary>Returns false when there is nothing to walk on in the box.</summary>
    public bool Build(BBox area)
    {
        // The axis swap can flip which corner is smaller.
        var (a, b) = (Units.ToO3de(area.Mins), Units.ToO3de(area.Maxs));
        return Build(Engine.CollectTriangles(System.Numerics.Vector3.Min(a, b), System.Numerics.Vector3.Max(a, b)));
    }

    /// <summary>Builds from triangles in O3DE coordinates, counter-clockwise from outside.</summary>
    internal bool Build(System.Numerics.Vector3[] triangles)
    {
        var vertices = Array.ConvertAll(triangles, v => (System.Numerics.Vector3)Units.FromO3de(v));
        var indices = Enumerable.Range(0, vertices.Length).ToArray();
        var settings = NavSettings.Create(new NavSettingsDesc
        {
            AgentHeight = AgentHeight, AgentRadius = AgentRadius, AgentClimb = AgentStep, AgentMaxSlope = AgentMaxSlope,
            CellSize = CellSize, CellHeight = CellSize / 2, TileSize = 128,
        });
        var mesh = new NavMesh(settings, NavMeshOptions.Create(settings));
        var failures = new List<(int X, int Y, string Error)>();
        mesh.Build(new NavBuilder(), vertices, indices, failures);
        foreach (var (x, y, error) in failures.Take(3)) Log.Warning($"Navigation tile {x},{y} was left out: {error}");

        var found = mesh.GetStats().Polygons > 0;
        (_mesh, _query) = found ? (mesh, new NavQuery(mesh)) : (null, null);
        return found;
    }

    /// <summary>The corners of the way, start and end included. When the end cannot be reached it goes as near as
    /// possible, and complete is false. Empty when a point is not near walkable ground.</summary>
    public IReadOnlyList<Vector3> FindPath(Vector3 from, Vector3 to, out bool complete)
    {
        complete = false;
        if (_query is null) return [];
        var status = _query.FindPath(from, to, Reach, NavFilter.Create(), _path);
        complete = status == PathStatus.Complete;
        if (status < PathStatus.Partial) return [];
        return Array.ConvertAll(_path.Corners.ToArray(), v => (Vector3)v);
    }

    public IReadOnlyList<Vector3> FindPath(Vector3 from, Vector3 to) => FindPath(from, to, out _);

    /// <summary>The closest walkable point, or null when there is none nearby.</summary>
    public Vector3? ClosestPoint(Vector3 point) =>
        _query is not null && _query.FindNearest(point, Reach, NavFilter.Create(), out _, out var nearest) ? (Vector3)nearest : null;

    /// <summary>Outlines the walkable polygons for this frame.</summary>
    public void DebugDraw(Color color)
    {
        if (_mesh is null) return;
        var tiles = new (int X, int Y)[_mesh.GetTiles([])];
        _mesh.GetTiles(tiles);
        var (vertices, counts, areas) = (new List<System.Numerics.Vector3>(), new List<int>(), new List<byte>());
        foreach (var (x, y) in tiles) _mesh.GetPolygons(x, y, vertices, counts, areas);
        var lines = new List<Vector3>();
        var first = 0;
        foreach (var count in counts)
        {
            for (var i = 0; i < count; i++) lines.AddRange([vertices[first + i], vertices[first + (i + 1) % count]]);
            first += count;
        }
        Sandbox.DebugDraw.Lines(lines.ToArray(), color);
    }

    private System.Numerics.Vector3 Reach => new(AgentRadius * 2.1f, AgentRadius * 2.1f, AgentHeight * 1.5f);
}
