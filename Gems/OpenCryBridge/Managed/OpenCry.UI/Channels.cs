// SPDX-License-Identifier: Apache-2.0 OR MIT
using NativeEngine;

namespace OpenCry.UI;

/// <summary>O3DE input channel names as s&amp;box key codes.</summary>
internal static class Channels
{
    private static readonly Dictionary<string, ButtonCode> Codes = Build();

    public static ButtonCode? Find(string channel) => Codes.TryGetValue(channel, out var code) ? code : null;

    private static Dictionary<string, ButtonCode> Build()
    {
        var codes = new Dictionary<string, ButtonCode>
        {
            ["mouse_button_left"] = ButtonCode.MouseLeft,
            ["mouse_button_right"] = ButtonCode.MouseRight,
            ["mouse_button_middle"] = ButtonCode.MouseMiddle,
            ["mouse_button_other1"] = ButtonCode.MouseBack,
            ["mouse_button_other2"] = ButtonCode.MouseForward,
            ["keyboard_key_escape"] = ButtonCode.KEY_ESCAPE,
            ["keyboard_key_edit_backspace"] = ButtonCode.KEY_BACKSPACE,
            ["keyboard_key_edit_capslock"] = ButtonCode.KEY_CAPSLOCK,
            ["keyboard_key_edit_enter"] = ButtonCode.KEY_ENTER,
            ["keyboard_key_edit_space"] = ButtonCode.KEY_SPACE,
            ["keyboard_key_edit_tab"] = ButtonCode.KEY_TAB,
            ["keyboard_key_modifier_alt_l"] = ButtonCode.KEY_LALT,
            ["keyboard_key_modifier_alt_r"] = ButtonCode.KEY_RALT,
            ["keyboard_key_modifier_ctrl_l"] = ButtonCode.KEY_LCONTROL,
            ["keyboard_key_modifier_ctrl_r"] = ButtonCode.KEY_RCONTROL,
            ["keyboard_key_modifier_shift_l"] = ButtonCode.KEY_LSHIFT,
            ["keyboard_key_modifier_shift_r"] = ButtonCode.KEY_RSHIFT,
            ["keyboard_key_navigation_arrow_down"] = ButtonCode.KEY_DOWN,
            ["keyboard_key_navigation_arrow_left"] = ButtonCode.KEY_LEFT,
            ["keyboard_key_navigation_arrow_right"] = ButtonCode.KEY_RIGHT,
            ["keyboard_key_navigation_arrow_up"] = ButtonCode.KEY_UP,
            ["keyboard_key_navigation_delete"] = ButtonCode.KEY_DELETE,
            ["keyboard_key_navigation_end"] = ButtonCode.KEY_END,
            ["keyboard_key_navigation_home"] = ButtonCode.KEY_HOME,
            ["keyboard_key_navigation_insert"] = ButtonCode.KEY_INSERT,
            ["keyboard_key_navigation_page_down"] = ButtonCode.KEY_PAGEDOWN,
            ["keyboard_key_navigation_page_up"] = ButtonCode.KEY_PAGEUP,
        };
        for (var c = 'A'; c <= 'Z'; c++) codes[$"keyboard_key_alphanumeric_{c}"] = ButtonCode.KEY_A + (c - 'A');
        for (var c = '0'; c <= '9'; c++) codes[$"keyboard_key_alphanumeric_{c}"] = ButtonCode.KEY_0 + (c - '0');
        for (var i = 1; i <= 12; i++) codes[$"keyboard_key_function_F{i:00}"] = ButtonCode.KEY_F1 + (i - 1);
        return codes;
    }
}
