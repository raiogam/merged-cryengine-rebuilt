// SPDX-License-Identifier: Apache-2.0 OR MIT
//
// An independent, small implementation of the component style that s&box scripts are written in,
// backed by O3DE entities. It covers lifecycle, objects, transforms, lookup, traces, input and rigid
// body velocity. Navigation.cs and DebugDraw.cs add paths and debug lines, and OpenCry.UI adds panels. It is not the s&box scene system: networking, prefabs and rendering calls are absent.
using OpenCry;

namespace Sandbox;

/// <summary>An O3DE entity seen from s&amp;box style code. Positions are in inches, X forward.</summary>
public sealed record GameObject(Entity Entity) : IValid
{
    public bool IsValid => Entity.IsValid;
    public string Name => Entity.Name;
    public GameObject Parent => new(Entity.Parent);

    public Transform WorldTransform
    {
        get => Units.FromO3de(Entity.Transform);
        set => Entity.SetTransform(Units.ToO3de(value));
    }

    public Vector3 WorldPosition
    {
        get => WorldTransform.Position;
        set => WorldTransform = WorldTransform with { Position = value };
    }

    public Rotation WorldRotation
    {
        get => WorldTransform.Rotation;
        set => WorldTransform = WorldTransform with { Rotation = value };
    }

    public Vector3 WorldScale
    {
        get => WorldTransform.Scale;
        set => WorldTransform = WorldTransform with { Scale = value };
    }

    public Transform LocalTransform
    {
        get => Parent is { IsValid: true } parent ? parent.WorldTransform.ToLocal(WorldTransform) : WorldTransform;
        set => WorldTransform = Parent is { IsValid: true } parent ? parent.WorldTransform.ToWorld(value) : value;
    }

    public Vector3 LocalPosition
    {
        get => LocalTransform.Position;
        set => LocalTransform = LocalTransform with { Position = value };
    }

    public Rotation LocalRotation
    {
        get => LocalTransform.Rotation;
        set => LocalTransform = LocalTransform with { Rotation = value };
    }

    /// <summary>Creates an empty O3DE entity. It has a transform and can hold scripts.</summary>
    public static GameObject Create(string name, Vector3 position) => Create(name, new Transform(position));

    public static GameObject Create(string name, Transform? transform = null) =>
        new(Engine.CreateEntity(name, Units.ToO3de(transform ?? Transform.Zero)));

    /// <summary>Removes the object and its children at the end of the frame.</summary>
    public void Destroy() => Entity.Destroy();

    /// <summary>Keeps the world transform. Null detaches.</summary>
    public void SetParent(GameObject? parent) => Entity.SetParent(parent?.Entity ?? default);

    public T AddComponent<T>(bool startEnabled = true) where T : Component => Entity.AddBehaviour<T>(startEnabled);
    public T GetOrAddComponent<T>(bool startEnabled = true) where T : Component => GetComponent<T>(true) ?? AddComponent<T>(startEnabled);

    public T? GetComponent<T>(bool includeDisabled = false) where T : class => GetComponents<T>(includeDisabled).FirstOrDefault();
    public IEnumerable<T> GetComponents<T>(bool includeDisabled = false) where T : class =>
        Entity.GetBehaviours<T>().Where(c => includeDisabled || c is Behaviour { Enabled: true });

    public static GameObject Find(string name) => new(Entity.Find(name));
}

/// <summary>Base class for s&amp;box style scripts. Mark editable members with [Property].</summary>
public abstract class Component : Behaviour, IValid
{
    static Component()
    {
        ScriptRuntime.BeforeUpdate += (now, delta) => (Time.NowDouble, Time.Now, Time.Delta) = (now, (float)now, delta);
        PropertyText.Register(Vector3.Parse, v => PropertyText.Join(v.x, v.y, v.z));
        PropertyText.Register(Vector2.Parse, v => PropertyText.Join(v.x, v.y));
        PropertyText.Register(Rotation.Parse, r => PropertyText.Join(r.x, r.y, r.z, r.w));
        PropertyText.Register(Angles.Parse, a => PropertyText.Join(a.pitch, a.yaw, a.roll));
        PropertyText.Register(text => Color.Parse(text) ?? throw new FormatException($"'{text}' is not a colour."),
            c => PropertyText.Join(c.r, c.g, c.b, c.a));
        PropertyText.Register(text => new GameObject(new Entity(ulong.Parse(text))), o => o.Entity.Id.ToString());
    }

    public GameObject GameObject => new(Entity);
    public bool IsValid => IsAlive && Entity.IsValid;

    public Transform WorldTransform { get => GameObject.WorldTransform; set => Entity.SetTransform(Units.ToO3de(value)); }
    public Vector3 WorldPosition { get => GameObject.WorldPosition; set => WorldTransform = WorldTransform with { Position = value }; }
    public Rotation WorldRotation { get => GameObject.WorldRotation; set => WorldTransform = WorldTransform with { Rotation = value }; }
    public Vector3 WorldScale { get => GameObject.WorldScale; set => WorldTransform = WorldTransform with { Scale = value }; }

    public Transform LocalTransform { get => GameObject.LocalTransform; set => GameObject.LocalTransform = value; }
    public Vector3 LocalPosition { get => LocalTransform.Position; set => LocalTransform = LocalTransform with { Position = value }; }
    public Rotation LocalRotation { get => LocalTransform.Rotation; set => LocalTransform = LocalTransform with { Rotation = value }; }

    /// <summary>Rigid body velocity in inches per second. Zero without a rigid body.</summary>
    public Vector3 Velocity { get => Units.FromO3de(Entity.Velocity); set => Entity.SetVelocity(Units.ToO3de(value)); }

    public T AddComponent<T>(bool startEnabled = true) where T : Component => GameObject.AddComponent<T>(startEnabled);
    public T GetOrAddComponent<T>(bool startEnabled = true) where T : Component => GameObject.GetOrAddComponent<T>(startEnabled);
    public T? GetComponent<T>(bool includeDisabled = false) where T : class => GameObject.GetComponent<T>(includeDisabled);
    public IEnumerable<T> GetComponents<T>(bool includeDisabled = false) where T : class => GameObject.GetComponents<T>(includeDisabled);

    /// <summary>First surface between two points, ignoring this object.</summary>
    protected TraceHit? Trace(Vector3 from, Vector3 to)
    {
        var path = Units.ToO3de(to - from);
        return Engine.Raycast(Units.ToO3de(from), path, path.Length(), Entity) is { } hit
            ? new TraceHit(new GameObject(hit.Entity), Units.FromO3de(hit.Position), Units.DirectionFromO3de(hit.Normal), hit.Distance / Units.MetresPerInch)
            : null;
    }
}

public readonly record struct TraceHit(GameObject GameObject, Vector3 Position, Vector3 Normal, float Distance);

/// <summary>Input by action name, mapped onto O3DE input channels.</summary>
public static class Input
{
    private static readonly Dictionary<string, string> Actions = new(StringComparer.OrdinalIgnoreCase)
    {
        ["forward"] = "keyboard_key_alphanumeric_W",
        ["backward"] = "keyboard_key_alphanumeric_S",
        ["left"] = "keyboard_key_alphanumeric_A",
        ["right"] = "keyboard_key_alphanumeric_D",
        ["use"] = "keyboard_key_alphanumeric_E",
        ["jump"] = "keyboard_key_edit_space",
        ["run"] = "keyboard_key_modifier_shift_l",
        ["duck"] = "keyboard_key_modifier_ctrl_l",
        ["attack1"] = "mouse_button_left",
        ["attack2"] = "mouse_button_right",
    };

    public static void Bind(string action, string channel) => Actions[action] = channel;

    public static bool Down(string action) => Engine.GetInput(Actions.GetValueOrDefault(action, action)) > 0.5f;

    /// <summary>Movement from the four direction actions: X forward, Y left.</summary>
    public static Vector3 AnalogMove => new(Axis("forward", "backward"), Axis("left", "right"), 0);

    private static float Axis(string positive, string negative) => (Down(positive) ? 1 : 0) - (Down(negative) ? 1 : 0);
}
