// SPDX-License-Identifier: Apache-2.0 OR MIT
using Microsoft.AspNetCore.Components.Rendering;
using OpenCry;
using OpenCry.UI;
using Sandbox.Internal;
using Sandbox.UI;

namespace Sandbox;

/// <summary>
/// A panel on the game screen that lives with a script. Write it as a .razor file with
/// "@inherits PanelComponent" and an optional .razor.scss beside it, or override BuildRenderTree.
/// Panel is null until the screen is ready, which can be after OnStart. On a server the script runs and Panel stays null.
/// </summary>
public abstract class PanelComponent : Component
{
    private Panel? _panel;

    public Panel? Panel => _panel;

    internal override void EnabledByHost()
    {
        if (!CreatePanel()) ScriptRuntime.AfterUpdate += WaitForScreen;
    }

    // Levels can start their scripts before the renderer has a screen.
    private void WaitForScreen(double now, float delta)
    {
        if (CreatePanel()) ScriptRuntime.AfterUpdate -= WaitForScreen;
    }

    private bool CreatePanel()
    {
        if (UiHost.Start() is not { } host) return false;
        var panel = new TreePanel(this) { ElementName = GetType().Name.ToLowerInvariant(), Parent = host.Root };
        // The shortest path is the class's own file when it is split over several.
        var file = GetType().GetCustomAttributes(typeof(ClassFileLocationAttribute), true).Cast<ClassFileLocationAttribute>().MinBy(l => l.Path.Length);
        if (file is not null) panel.StyleSheet.Load(BaseFileSystem.NormalizeFilename(file.Path + ".scss"), failSilently: true);
        _panel = panel;
        return true;
    }

    internal override void DisabledByHost()
    {
        ScriptRuntime.AfterUpdate -= WaitForScreen;
        _panel?.Delete(immediate: true);
        _panel = null;
    }

    /// <summary>Redraws the tree now. Needed only for changes that BuildHash does not cover.</summary>
    public void StateHasChanged() => _panel?.StateHasChanged();

    /// <summary>The tree is built again whenever this value changes. Combine what the markup shows.</summary>
    protected virtual int BuildHash() => 0;
    protected virtual void BuildRenderTree(RenderTreeBuilder tree) { }
    protected virtual string GetRenderTreeChecksum() => "";
    protected virtual void OnTreeFirstBuilt() { }
    protected virtual void OnTreeBuilt() { }

    public void SetClass(string name, bool enabled) => _panel?.SetClass(name, enabled);
    public bool HasClass(string name) => _panel?.HasClass(name) == true;

    private sealed class TreePanel(PanelComponent owner) : Panel
    {
        protected override void BuildRenderTree(RenderTreeBuilder tree) => owner?.BuildRenderTree(tree);
        protected override string GetRenderTreeChecksum() => owner?.GetRenderTreeChecksum() ?? "";
        protected override int BuildHash() => owner?.BuildHash() ?? 0;
        protected override void OnAfterTreeRender(bool firstTime)
        {
            if (firstTime) owner.OnTreeFirstBuilt();
            owner.OnTreeBuilt();
        }
    }
}
