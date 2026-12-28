/// <summary>Walks to a target entity around obstacles. Needs static PhysX colliders to walk on.</summary>
public class Guard : Component
{
    [Property] public string Target { get; set; } = "Player";
    [Property] public float Speed { get; set; } = 120; // inches per second
    [Property] public float Reach { get; set; } = 2000; // half the size of the area that is searched for ground
    [Property] public bool ShowPath { get; set; }

    private Navigation _navigation;
    private IReadOnlyList<Vector3> _path = [];
    private float _nextSearch;

    protected override void OnStart()
    {
        _navigation = new Navigation();
        if (!_navigation.Build(BBox.FromPositionAndSize(WorldPosition, Reach * 2)))
            OpenCry.Log.Warning($"{GameObject.Name} found no ground to walk on.");
    }

    protected override void OnUpdate()
    {
        var target = GameObject.Find(Target);
        if (!target.IsValid || !_navigation.IsBuilt) return;

        if (Time.Now >= _nextSearch)
        {
            _path = _navigation.FindPath(WorldPosition, target.WorldPosition);
            _nextSearch = Time.Now + 0.5f;
        }
        if (ShowPath) DebugDraw.Path(_path, Color.Yellow);

        // The first corner is where the search began.
        var next = _path.Skip(1).Select(p => (Vector3?)p).FirstOrDefault(p => p.Value.Distance(WorldPosition) > 8);
        if (next is not { } corner) return;
        var way = corner - WorldPosition;
        var step = Speed * Time.Delta;
        WorldPosition += way.Length <= step ? way : way.Normal * step;
        if (way.WithZ(0).Length > 1) WorldRotation = Rotation.LookAt(way.WithZ(0));
    }

    // Built from the level, so new code builds it again.
    protected override void OnReloaded() => OnStart();
}
