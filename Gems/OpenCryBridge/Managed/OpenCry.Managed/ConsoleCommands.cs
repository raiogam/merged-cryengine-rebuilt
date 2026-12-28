// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;
using System.Text;

namespace OpenCry;

/// <summary>Adds a static method to the engine console, or a static property as a variable.</summary>
[AttributeUsage(AttributeTargets.Method | AttributeTargets.Property)]
public sealed class ConsoleCommandAttribute(string? name = null) : Attribute
{
    public string? Name { get; } = name;
    public string? Help { get; init; }
}

/// <summary>Commands of the current scripts. s&amp;box's ConCmd and ConVar attributes work as well.</summary>
internal static class ConsoleCommands
{
    private static readonly string[] Attributes = [nameof(ConsoleCommandAttribute), "ConCmdAttribute", "ConVarAttribute"];
    private static Dictionary<string, MemberInfo> _commands = new(StringComparer.OrdinalIgnoreCase);

    internal static void Load(IEnumerable<Type> types)
    {
        const BindingFlags Statics = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
        var found = new Dictionary<string, MemberInfo>(StringComparer.OrdinalIgnoreCase);
        foreach (var member in types.Where(t => !t.ContainsGenericParameters).SelectMany(t => t.GetMembers(Statics)))
        {
            if (member is not (MethodInfo or PropertyInfo)) continue;
            if (member.GetCustomAttributes().FirstOrDefault(a => Attributes.Contains(a.GetType().Name)) is not { } attribute) continue;
            var name = Text(attribute, "Name") is { Length: > 0 } given ? given : member.Name.ToLowerInvariant();
            if (!found.TryAdd(name, member)) { Log.Warning($"Two C# console commands are named '{name}'. The first one is used."); continue; }
            Engine.RegisterCommand(name, Text(attribute, "Help") ?? "");
        }
        _commands = found;
    }

    internal static void Clear() => _commands = new(StringComparer.OrdinalIgnoreCase);

    internal static bool Run(string line)
    {
        var words = Split(line);
        if (words.Count == 0 || !_commands.TryGetValue(words[0], out var member))
        {
            Log.Warning($"C# console command '{words.FirstOrDefault()}' no longer exists.");
            return false;
        }
        try
        {
            if (member is PropertyInfo property)
            {
                if (words.Count > 1) property.SetValue(null, PropertyText.Parse(property.PropertyType, words[1]));
                Log.Info($"{words[0]} = {PropertyText.Format(property.GetValue(null))}");
                return true;
            }
            var method = (MethodInfo)member;
            var parameters = method.GetParameters();
            var arguments = new object?[parameters.Length];
            for (var i = 0; i < parameters.Length; i++)
            {
                if (i + 1 < words.Count)
                {
                    // The last text parameter takes the rest of the line, so chat needs no quotes.
                    var last = i == parameters.Length - 1 && parameters[i].ParameterType == typeof(string);
                    arguments[i] = PropertyText.Parse(parameters[i].ParameterType, last ? string.Join(' ', words.Skip(i + 1)) : words[i + 1]);
                }
                else if (parameters[i].HasDefaultValue) arguments[i] = parameters[i].DefaultValue;
                else throw new ArgumentException($"usage: {words[0]} {string.Join(' ', parameters.Select(p => $"<{p.Name}>"))}");
            }
            method.Invoke(null, arguments);
            return true;
        }
        catch (Exception e)
        {
            Log.Error($"{words[0]}: {(e is TargetInvocationException { InnerException: { } inner } ? inner.ToString() : e.Message)}");
            return false;
        }
    }

    private static string? Text(Attribute attribute, string property) =>
        attribute.GetType().GetProperty(property)?.GetValue(attribute) as string;

    private static List<string> Split(string line)
    {
        var words = new List<string>();
        var word = new StringBuilder();
        bool quoted = false, any = false;
        foreach (var c in line)
        {
            if (c == '"') { quoted = !quoted; any = true; }
            else if (char.IsWhiteSpace(c) && !quoted) { if (any) words.Add(word.ToString()); word.Clear(); any = false; }
            else { word.Append(c); any = true; }
        }
        if (any) words.Add(word.ToString());
        return words;
    }
}
