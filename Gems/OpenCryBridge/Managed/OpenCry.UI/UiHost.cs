// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;
using System.Text.Json;
using System.Text.Json.Serialization;
using NativeEngine;
using Sandbox;
using Sandbox.Internal;
using Sandbox.Tasks;
using Sandbox.UI;
using SkiaSharp;

namespace OpenCry.UI;

/// <summary>
/// Runs the s&amp;box panel system for the game screen. It starts with the first panel, feeds it O3DE input and
/// time, and hands the finished picture to the engine, which shows it through LyShine.
/// </summary>
internal sealed class UiHost : IUIContext, IDisposable
{
    private const double PaintInterval = 1 / 30.0;
    private const float DesignHeight = 1080; // panel sizes are written for this height, as in s&box

    private static UiHost? _current;

    private readonly AggregateFileSystem _files = new();
    private readonly Dictionary<(string, DateTime), WeakReference<Texture>> _textures = [];
    private readonly PanelPainter _painter = new();
    private readonly UISurface _surface;
    private readonly HashSet<string> _held = [], _repeating = [];
    private Assembly? _scripts;
    private string? _mounted;
    private double _painted = double.NegativeInfinity;
    private long _paintClock;
    private ulong _frame;
    private bool _shown;
    private InputCapture _captured;
    private Panel? _focus;
    private (double Time, Vector2 Position, int Count) _click;

    public TypeLibrary TypeLibrary { get; }
    public BaseFileSystem FileMount => _files;
    public UISystem UISystem => _surface.System;
    public Panel Root => _surface.Root;

    /// <summary>Null when there is no screen.</summary>
    public static UiHost? Start() => _current ??= Engine.Screen is { } screen ? new UiHost(screen) : null;

    private UiHost(in ScreenInfo screen)
    {
        ThreadSafe.MarkMainThread();
        SyncContext.Init();
        var json = new JsonSerializerOptions { NumberHandling = JsonNumberHandling.AllowReadingFromString, PropertyNameCaseInsensitive = true, ReadCommentHandling = JsonCommentHandling.Skip };
        BaseFileSystem.JsonSerializerOptions = json;
        UIContext.GetCurrent = UIContext.GetGame = UIContext.GetMenu = () => this;
        UIHost.CreateCommands = _ => new NullCommands();
        UIHost.FrameCount = () => _frame;
        UIHost.JsonOptions = () => json;
        UIHost.ScreenSize = () => _surface?.Size ?? new Vector2(1920, 1080);
        UIHost.MousePosition = () => _surface?.MousePosition ?? default;
        TextureServices.FileSystem = () => _files;
        TextureServices.Load = TextureServices.TryLoad = Load;
        TextureServices.LoadResource = (id, warn) => Load(_files, id.Path, warn);
        TextureServices.LoadCompiled = (path, _) => Load(_files, path, true);

        _files.Mount(new LocalFileSystem(Path.Combine(ScriptRuntime.RuntimeDirectory, "ui")));
        TypeLibrary = new TypeLibrary(typeof(Panel));
        SetScripts(ScriptRuntime.Scripts);
        FontManager.Instance.LoadAll(_files, isMenu: true);

        _surface = new UISurface { Size = new Vector2(screen.Width, screen.Height), MouseInside = false };
        _surface.Root.ElementName = "rootpanel"; // the name the default styles are written for
        Sandbox.Diagnostics.Logging.OnMessage += Forward;
        ScriptRuntime.ScriptsChanged += ScriptsChanged;
        ScriptRuntime.AfterUpdate += Frame;
        Engine.InputChanged += Input;
        Engine.TextEntered += Text;
    }

    private void ScriptsChanged(Assembly? scripts)
    {
        if (scripts is null) Dispose();
        else SetScripts(scripts);
    }

    /// <summary>Panels are found by tag name, so the library follows the script code.</summary>
    private void SetScripts(Assembly? scripts)
    {
        if (_scripts is not null) TypeLibrary.RemoveAssembly(_scripts);
        _scripts = scripts;
        if (scripts is not null) TypeLibrary.AddAssembly(scripts, true);
        if (ScriptRuntime.ScriptDirectory is { } directory && directory != _mounted)
        {
            _files.Mount(new LocalFileSystem(directory));
            _mounted = directory;
        }
    }

    /// <summary>What the panel system reports, such as a mistake in a stylesheet, belongs in the engine log.</summary>
    private static void Forward(LogEvent message)
    {
        if (message.Level == LogLevel.Error) Log.Error(message.Message);
        else if (message.Level == LogLevel.Warn) Log.Warning(message.Message);
        else if (message.Level == LogLevel.Info) Log.Info(message.Message);
    }

    // ---- Frame ---------------------------------------------------------------------------

    private void Frame(double now, float delta)
    {
        if (Engine.Screen is not { } screen) return;
        _frame++;
        Panel.PaintClock++;
        RealTime.Update(now);
        Time.Update(now, delta);
        PanelRealTime.Update();
        FileWatch.Tick();
        SyncContext.MainThread?.ProcessQueue();
        MainThread.RunQueues();
        Sandbox.Diagnostics.Logging.PushQueuedMessages();
        TextRendering.Tick();

        var size = new Vector2(screen.Width, screen.Height);
        var resized = _surface.Size != size;
        _surface.Size = size;
        _surface.Scale = screen.Height / DesignHeight;
        _surface.MouseMoved(new Vector2(screen.CursorX, screen.CursorY) * size);

        var system = _surface.System;
        system.TickPanels();
        system.TickSurfaceInput(_surface.MouseInside);
        system.PreLayout();
        system.RunDeferredDeletion();
        system.Layout();
        system.PostLayout();
        system.RunDeferredDeletion();

        Capture(system.CurrentFocus);

        if (!resized && now >= _painted && now - _painted < PaintInterval) return;
        var changed = _surface.Root.PaintChangedAt;
        // Carets and moving pictures change without a new layout.
        if (!resized && changed == _paintClock && _focus is null && _shown) return;
        (_painted, _paintClock) = (now, changed);
        if (_surface.Root.ChildrenCount == 0)
        {
            Hide();
            return;
        }
        if (_painter.Paint(_surface.Root, screen.Width, screen.Height) || !_shown)
            _shown = Engine.ShowOverlay(_painter.Pixels, screen.Width, screen.Height);
    }

    private void Hide()
    {
        if (_shown) Engine.ShowOverlay([], 0, 0);
        _shown = false;
    }

    // ---- Input ---------------------------------------------------------------------------

    /// <summary>
    /// The rules of s&amp;box. A panel that takes clicks brings the cursor. A press goes to the panel under the cursor, or
    /// to the game when there is none. Keys go to the panel that has the focus, or to the game.
    /// </summary>
    private void Capture(Panel? focus)
    {
        if (focus is not { AcceptsFocus: true, IsVisible: true, ButtonInput: not PanelInputType.Game }) focus = null;
        if (focus != _focus)
        {
            // A key that is still down from before repeats, and its text is not meant for the new panel.
            _repeating.Clear();
            _repeating.UnionWith(_held.Where(channel => !channel.StartsWith("mouse_")));
            _focus = focus;
        }
        var captured = focus is null ? InputCapture.None : InputCapture.Keyboard;
        if (_surface.MouseInside = _surface.Root.WantsMouseInput())
        {
            captured |= InputCapture.Cursor;
            if (_surface.Hovered is IPanel { WantsPointerEvents: true, ButtonInput: not PanelInputType.Game }) captured |= InputCapture.Mouse;
        }
        if (captured != _captured) Engine.CaptureInput(_captured = captured);
    }

    private void Input(string channel, float value)
    {
        var down = value > 0;
        if (channel == "mouse_delta_z")
        {
            if (value != 0) _surface.SetMouseWheel(new Vector2(0, -Math.Sign(value)), Modifiers);
            return;
        }
        if (Channels.Find(channel) is not { } code) return;
        if (down ? !_held.Add(channel) : !_held.Remove(channel)) return;
        // Releases always go through, so nothing stays pressed after the focus or the cursor went away.
        if (!channel.StartsWith("mouse_"))
        {
            if (!down) _repeating.Remove(channel);
            else if (!channel.StartsWith("keyboard_key_modifier_")) _repeating.Clear(); // only the last key repeats
            if (!down || _focus is not null) _surface.SetKey(code, down, Modifiers);
            return;
        }
        if (down && !_surface.MouseInside) return;
        if (down)
        {
            BasePopup.CloseAll(_surface.Hovered);
            var again = ScriptRuntime.Now - _click.Time is >= 0 and < 0.4 && _click.Position.Distance(_surface.MousePosition) < 6;
            _click = (ScriptRuntime.Now, _surface.MousePosition, again ? _click.Count + 1 : 1);
        }
        _surface.SetMouseButton(code, down, Modifiers, _click.Count);
        if (down && code == ButtonCode.MouseLeft)
        {
            if (_click.Count == 2) _surface.SetDoubleClick(MouseButtons.Left);
            if (_click.Count == 3) _surface.SetTripleClick(MouseButtons.Left);
        }
    }

    private void Text(string text)
    {
        // Control characters arrive as keys.
        if (_focus is not null && _repeating.Count == 0) _surface.TypeText(string.Concat(text.Where(c => !char.IsControl(c))));
    }

    private KeyboardModifiers Modifiers
    {
        get
        {
            bool Either(string key) => _held.Contains($"keyboard_key_modifier_{key}_l") || _held.Contains($"keyboard_key_modifier_{key}_r");
            return (Either("ctrl") ? KeyboardModifiers.Ctrl : 0) | (Either("shift") ? KeyboardModifiers.Shift : 0) | (Either("alt") ? KeyboardModifiers.Alt : 0);
        }
    }

    // ---- Images --------------------------------------------------------------------------

    /// <summary>PNG, JPEG, WebP, GIF (first frame) and SVG files from the script folder. Nothing is fetched from the web.</summary>
    private Texture? Load(BaseFileSystem? files, string path, bool warn)
    {
        files ??= _files;
        var file = path.Split('?')[0].Replace('\\', '/').TrimStart('/');
        try
        {
            if (file.Contains("://") || !files.FileExists(file))
            {
                if (warn) Log.Warning($"Panel image not found: {path}");
                return null;
            }
            var key = (path, files.GetFullPath(file) is { } full ? File.GetLastWriteTimeUtc(full) : default);
            if (_textures.TryGetValue(key, out var known) && known.TryGetTarget(out var texture) && texture.IsValid) return texture;
            texture = Decode(files, file);
            if (texture is not null) _textures[key] = new(texture);
            else if (warn) Log.Warning($"Panel image could not be read: {path}");
            return texture;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or FormatException)
        {
            if (warn) Log.Warning($"Panel image could not be read: {path}. {e.Message}");
            return null;
        }
    }

    private static Texture? Decode(BaseFileSystem files, string file)
    {
        if (file.EndsWith(".svg", StringComparison.OrdinalIgnoreCase)) return Texture.RenderSvg(files.ReadAllText(file), null, null, null);
        using var bitmap = SKBitmap.Decode(files.ReadAllBytes(file).ToArray());
        if (bitmap is null) return null;
        using var pixels = new SKBitmap(new SKImageInfo(bitmap.Width, bitmap.Height, SKColorType.Rgba8888, SKAlphaType.Unpremul));
        return bitmap.CopyTo(pixels, SKColorType.Rgba8888) ? Texture.Create(pixels.Width, pixels.Height).WithData(pixels.Bytes).Finish() : null;
    }

    public void Dispose()
    {
        Sandbox.Diagnostics.Logging.OnMessage -= Forward;
        ScriptRuntime.ScriptsChanged -= ScriptsChanged;
        ScriptRuntime.AfterUpdate -= Frame;
        Engine.InputChanged -= Input;
        Engine.TextEntered -= Text;
        Hide();
        if (_captured != InputCapture.None) Engine.CaptureInput(InputCapture.None);
        _surface.Dispose();
        _painter.Dispose();
        _files.Dispose();
        _current = null;
    }
}
