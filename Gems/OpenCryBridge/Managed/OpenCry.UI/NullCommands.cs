// SPDX-License-Identifier: Apache-2.0 OR MIT
using Sandbox;
using Sandbox.Rendering;
using Sandbox.UI;

namespace OpenCry.UI;

/// <summary>Panels ask for a GPU command list when they are made. PanelPainter draws them, so nothing is recorded.</summary>
internal sealed class NullCommands : PaintCommandList
{
    private readonly Lock _lock = new();
    public override bool Enabled { get; set; }
    public override PaintAttributes Attributes => throw Unsupported();
    internal override Lock SyncRoot => _lock;

    public override void Reset() { }
    public override void InsertList(PaintCommandList list) { }
    public override void ReleaseRenderTarget(RenderTargetHandle target) { }
    internal override void Execute() { }
    internal override void ExecuteOnRenderThread() { }
    internal override int GetCheckpoint() => 0;
    internal override void Rewind(int checkpoint) { }
    internal override T FindResource<T>() => null!;
    internal override void RegisterResource(IResource resource) { }

    public override void Clear(Color color, bool clearColor, bool clearDepth, bool clearStencil) => throw Unsupported();
    public override void DrawQuad(Rect rect, Material material, Color color) => throw Unsupported();
    public override void SetRenderTarget(RenderTargetHandle target) => throw Unsupported();
    internal override void PushRenderTarget() => throw Unsupported();
    internal override void PopRenderTarget() => throw Unsupported();
    internal override RenderTargetHandle GetRenderTarget(string name, int width, int height, ImageFormat colorFormat, ImageFormat depthFormat, MultisampleAmount msaa, int numMips, bool engineOwned) => throw Unsupported();
    internal override PaintAttributes BeginDrawAttributes() => throw Unsupported();
    internal override void DrawQuad(Rect rect, Material material, Color color, PaintAttributes attributes) => throw Unsupported();
    internal override void DrawIndexedInstanced(GpuBuffer indices, Material material, int count, PaintAttributes attributes) => throw Unsupported();
    internal override void DrawText(TextRendering.TextBlock block, Rect rect, TextFlag flags, float angleDegrees) => throw Unsupported();
    internal override void GenerateMipMaps(RenderTargetHandle target, PaintMipmapFilter filter) => throw Unsupported();
    internal override void AddAction(Action action) => throw Unsupported();

    private static NotSupportedException Unsupported() => new("Custom GPU drawing is not available in O3DE panels.");
}
