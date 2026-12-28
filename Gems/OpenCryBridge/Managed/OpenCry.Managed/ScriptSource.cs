// SPDX-License-Identifier: Apache-2.0 OR MIT
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Emit;
using Microsoft.CodeAnalysis.Text;
using System.Text;

namespace OpenCry;

internal sealed record ScriptImage(byte[] Code, byte[]? Symbols, string? Directory);

/// <summary>A compiled script assembly, or a directory of .cs files that is rebuilt when it changes.</summary>
internal sealed class ScriptSource(string path)
{
    private const int PollMilliseconds = 500;
    private const string DefaultUsings =
        "global using System; global using System.Collections.Generic; global using System.Linq; global using OpenCry;";

    // The alias settles the one short name that both layers could provide.
    private const string SandboxUsings = " global using Sandbox; global using Log = OpenCry.Log;";

    // Razor files need the panel system. Each one becomes a class that knows where its stylesheet is.
    private static readonly Lazy<Func<string, string, string>?> Razor = new(() =>
    {
        var file = Path.Combine(ScriptRuntime.RuntimeDirectory, "Sandbox.Razor.dll");
        if (!File.Exists(file)) return null;
        var context = System.Runtime.Loader.AssemblyLoadContext.GetLoadContext(typeof(ScriptSource).Assembly)!;
        var method = context.LoadFromAssemblyPath(file).GetType("Sandbox.Razor.RazorProcessor")?.GetMethod("GenerateFromSource");
        return method is null ? null : (text, name) => (string)method.Invoke(null, [text, name, "Game", false])!;
    });

    private static int _builds;
    private readonly string _path = Path.GetFullPath(path);
    private string _stamp = "";
    private long _nextPoll;
    private Task<ScriptImage?>? _build;

    public string? Directory => System.IO.Directory.Exists(_path) ? _path : Path.GetDirectoryName(_path);

    /// <summary>Builds now, on the calling thread.</summary>
    public ScriptImage? Build()
    {
        _stamp = Stamp();
        return Read();
    }

    /// <summary>Returns a new build once, when files changed and compiled. Never blocks the frame.</summary>
    public ScriptImage? TakeRebuilt()
    {
        if (_build is { IsCompleted: true })
        {
            var finished = _build;
            _build = null;
            if (finished.Exception is { } error) Log.Error($"C# rebuild failed: {error.InnerException?.Message}");
            return finished.IsCompletedSuccessfully ? finished.Result : null;
        }
        if (_build is not null || Environment.TickCount64 < _nextPoll) return null;
        _nextPoll = Environment.TickCount64 + PollMilliseconds;
        var stamp = Stamp();
        if (stamp == _stamp) return null;
        _stamp = stamp;
        _build = Task.Run(() => Read(collectOnly: true));
        return null;
    }

    private IEnumerable<string> Files() => System.IO.Directory.Exists(_path)
        ? System.IO.Directory.EnumerateFiles(_path, "*", SearchOption.AllDirectories)
            .Where(f => Path.GetExtension(f) is ".cs" or ".razor")
            .Where(f => !Path.GetRelativePath(_path, f).Split(Path.DirectorySeparatorChar).Any(p => p is "bin" or "obj"))
            .Order(StringComparer.Ordinal)
        : File.Exists(_path) ? [_path] : [];

    private string Stamp() => string.Join('|', Files().Select(f => $"{f}:{File.GetLastWriteTimeUtc(f).Ticks}:{new FileInfo(f).Length}"));

    private ScriptImage? Read(bool collectOnly = false)
    {
        if (!System.IO.Directory.Exists(_path))
        {
            if (!File.Exists(_path)) { Log.Error($"C# scripts were not found at {_path}"); return null; }
            var symbols = Path.ChangeExtension(_path, ".pdb");
            return new ScriptImage(File.ReadAllBytes(_path), File.Exists(symbols) ? File.ReadAllBytes(symbols) : null, Path.GetDirectoryName(_path));
        }

        var options = new CSharpParseOptions(LanguageVersion.Preview);
        var sandbox = File.Exists(Path.Combine(ScriptRuntime.RuntimeDirectory, "OpenCry.Sandbox.dll"));
        var usings = sandbox ? DefaultUsings + SandboxUsings : DefaultUsings;
        if (File.Exists(Path.Combine(ScriptRuntime.RuntimeDirectory, "OpenCry.UI.dll"))) usings += " global using Sandbox.UI;";
        var trees = Files()
            .SelectMany(f => Parse(f, options))
            .Append(CSharpSyntaxTree.ParseText(SourceText.From(usings, Encoding.UTF8), options, "GlobalUsings.cs"));

        var platform = ((string?)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES") ?? "").Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries);
        var known = platform.Select(Path.GetFileName).ToHashSet();
        var beside = System.IO.Directory.EnumerateFiles(ScriptRuntime.RuntimeDirectory, "*.dll").Where(f => !known.Contains(Path.GetFileName(f)));

        var compilation = CSharpCompilation.Create($"Scripts.{Interlocked.Increment(ref _builds)}", trees,
            platform.Concat(beside).Where(IsManaged).Select(f => MetadataReference.CreateFromFile(f)),
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, optimizationLevel: OptimizationLevel.Debug));

        using var code = new MemoryStream();
        using var pdb = new MemoryStream();
        var result = compilation.Emit(code, pdb, options: new EmitOptions(debugInformationFormat: DebugInformationFormat.PortablePdb));
        if (result.Success) return new ScriptImage(code.ToArray(), pdb.ToArray(), null);

        var errors = string.Join('\n', result.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error).Take(20));
        if (collectOnly) throw new InvalidOperationException(errors); // reported on the main thread
        Log.Error($"C# scripts did not compile:\n{errors}");
        return null;
    }

    private IEnumerable<SyntaxTree> Parse(string file, CSharpParseOptions options)
    {
        var text = File.ReadAllText(file);
        if (Path.GetExtension(file) == ".cs")
        {
            yield return CSharpSyntaxTree.ParseText(SourceText.From(text, Encoding.UTF8), options, file);
            yield break;
        }
        if (Razor.Value is not { } razor) throw new InvalidOperationException($"{file} needs the s&box libraries. Run Scripts/setup.py.");

        var generated = CSharpSyntaxTree.ParseText(SourceText.From(razor(text, file), Encoding.UTF8), options, file + ".g.cs");
        yield return generated;
        var type = generated.GetRoot().DescendantNodes().OfType<Microsoft.CodeAnalysis.CSharp.Syntax.ClassDeclarationSyntax>().First();
        var space = type.Ancestors().OfType<Microsoft.CodeAnalysis.CSharp.Syntax.BaseNamespaceDeclarationSyntax>().FirstOrDefault()?.Name.ToString();
        var path = "/" + Path.GetRelativePath(_path, file).Replace('\\', '/');
        var checksum = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(Encoding.UTF8.GetBytes(text)));
        var location = $$"""
            {{(space is null ? "" : $"namespace {space};")}}
            [global::Sandbox.Internal.ClassFileLocation({{SymbolDisplay.FormatLiteral(path, true)}})]
            partial class {{type.Identifier.Text}} { protected override string GetRenderTreeChecksum() => "{{checksum}}"; }
            """;
        yield return CSharpSyntaxTree.ParseText(SourceText.From(location, Encoding.UTF8), options, file + ".location.cs");
    }

    private static bool IsManaged(string file)
    {
        try { System.Reflection.AssemblyName.GetAssemblyName(file); return true; }
        catch (BadImageFormatException) { return false; }
    }
}
