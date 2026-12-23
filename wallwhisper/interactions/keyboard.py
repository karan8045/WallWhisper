"""Virtual invisible keyboard layouts, hit testing, modifier handling, and word suggestions."""

from __future__ import annotations

from dataclasses import dataclass

from wallwhisper.automation.keyboard_controller import KeyboardController


@dataclass
class KeyDef:
    label: str
    value: str
    x: float
    y: float
    w: float
    h: float


def _build_rows(rows: list[list[tuple[str, str, float]]], y_pad: float = 0.06, gap: float = 0.012) -> list[KeyDef]:
    keys: list[KeyDef] = []
    usable_h = 1.0 - 2.0 * y_pad
    row_h = (usable_h - gap * (len(rows) - 1)) / len(rows)
    for r_idx, row in enumerate(rows):
        total_units = sum(item[2] for item in row)
        usable_w = 0.96 - gap * (len(row) - 1)
        x = 0.02
        y = y_pad + r_idx * (row_h + gap)
        for label, value, weight in row:
            w = usable_w * (weight / total_units)
            keys.append(KeyDef(label=label, value=value, x=x, y=y, w=w, h=row_h))
            x += w + gap
    return keys


def build_layout(name: str = "qwerty") -> list[KeyDef]:
    """Generate normalized [0..1]² keyboard layouts."""
    n = name.lower()
    if n == "numpad":
        return _build_rows([
            [("7", "7", 1), ("8", "8", 1), ("9", "9", 1), ("/", "/", 1)],
            [("4", "4", 1), ("5", "5", 1), ("6", "6", 1), ("*", "*", 1)],
            [("1", "1", 1), ("2", "2", 1), ("3", "3", 1), ("-", "-", 1)],
            [("0", "0", 2), (".", ".", 1), ("↵", "enter", 1)],
        ])
    if n == "calculator":
        return _build_rows([
            [("C", "clear", 1), ("⌫", "backspace", 1), ("%", "%", 1), ("/", "/", 1)],
            [("7", "7", 1), ("8", "8", 1), ("9", "9", 1), ("*", "*", 1)],
            [("4", "4", 1), ("5", "5", 1), ("6", "6", 1), ("-", "-", 1)],
            [("1", "1", 1), ("2", "2", 1), ("3", "3", 1), ("+", "+", 1)],
            [("0", "0", 2), (".", ".", 1), ("=", "=", 1)],
        ])
    if n == "shortcuts":
        return _build_rows([
            [("Undo", "shortcut:undo", 1), ("Redo", "shortcut:redo", 1), ("Copy", "shortcut:copy", 1), ("Paste", "shortcut:paste", 1)],
            [("Cut", "shortcut:cut", 1), ("Save", "shortcut:save", 1), ("Find", "shortcut:find", 1), ("Esc", "escape", 1)],
            [("Prev", "left", 1), ("Play", "space", 1), ("Next", "right", 1), ("Enter", "enter", 1)],
        ])
    if n == "compact":
        return _build_rows([
            [(c.upper(), c, 1.0) for c in "qwertyuiop"],
            [(c.upper(), c, 1.0) for c in "asdfghjkl"] + [("⌫", "backspace", 1.3)],
            [("⇧", "shift", 1.3)] + [(c.upper(), c, 1.0) for c in "zxcvbnm"] + [("↵", "enter", 1.5)],
            [("SPACE", "space", 5.0)],
        ])
    # Full QWERTY
    return _build_rows([
        [(c, c, 1.0) for c in "1234567890"] + [("⌫", "backspace", 1.6)],
        [(c.upper(), c, 1.0) for c in "qwertyuiop"],
        [(c.upper(), c, 1.0) for c in "asdfghjkl"] + [("↵", "enter", 1.6)],
        [("CAPS", "caps", 1.4)] + [(c.upper(), c, 1.0) for c in "zxcvbnm"] + [("⇧", "shift", 1.4)],
        [(",", ",", 1.0), ("SPACE", "space", 5.5), (".", ".", 1.0), ("?", "?", 1.0)],
    ])


COMMON_WORDS = [
    "wall", "whisper", "world", "welcome", "hello", "computer", "vision",
    "surface", "camera", "trackpad", "keyboard", "music", "canvas", "gesture",
    "calibration", "interactive", "touch", "press", "piano", "studio",
]


class VirtualKeyboardEngine:
    """Hit-tests normalized coordinates against key regions and routes to test buffer or OS."""

    def __init__(self, kb_controller: KeyboardController, layout_name: str = "qwerty") -> None:
        self.kb = kb_controller
        self.layout_name = layout_name
        self.keys: list[KeyDef] = build_layout(layout_name)
        self.shift = False
        self.caps_lock = False
        self.text_buffer = ""
        self.hovered_key: str | None = None
        self.last_pressed: str | None = None

    def set_layout(self, layout_name: str) -> None:
        self.layout_name = layout_name
        self.keys = build_layout(layout_name)

    def hit_test(self, norm_x: float, norm_y: float) -> KeyDef | None:
        for key in self.keys:
            if key.x <= norm_x <= key.x + key.w and key.y <= norm_y <= key.y + key.h:
                return key
        return None

    def update_hover(self, norm_x: float, norm_y: float) -> KeyDef | None:
        k = self.hit_test(norm_x, norm_y)
        self.hovered_key = k.label if k else None
        return k

    def press_at(self, norm_x: float, norm_y: float) -> KeyDef | None:
        key = self.hit_test(norm_x, norm_y)
        if key is None:
            return None
        self.press_key(key)
        return key

    def press_key(self, key: KeyDef) -> None:
        self.last_pressed = key.label
        val = key.value
        if val == "shift":
            self.shift = not self.shift
            return
        if val == "caps":
            self.caps_lock = not self.caps_lock
            return
        if val == "clear":
            self.text_buffer = ""
            return
        if val == "backspace":
            self.text_buffer = self.text_buffer[:-1]
            self.kb.tap_key("backspace")
            return
        if val == "space":
            self.text_buffer += " "
            self.kb.tap_key("space")
            return
        if val == "enter":
            self.text_buffer += "\n"
            self.kb.tap_key("enter")
            return
        if val.startswith("shortcut:"):
            action = val.split(":", 1)[1]
            keymap = {
                "undo": ["cmd", "z"],
                "redo": ["cmd", "shift", "z"],
                "copy": ["cmd", "c"],
                "paste": ["cmd", "v"],
                "cut": ["cmd", "x"],
                "save": ["cmd", "s"],
                "find": ["cmd", "f"],
            }
            if action in keymap:
                self.kb.send_shortcut(keymap[action])
            return
        if val in ("escape", "left", "right", "up", "down"):
            self.kb.tap_key(val)
            return

        ch = val.upper() if (self.shift ^ self.caps_lock) and val.isalpha() else val
        self.text_buffer += ch
        self.kb.type_text(ch)
        if self.shift:
            self.shift = False

    def suggestions(self) -> list[str]:
        if not self.text_buffer:
            return []
        last = self.text_buffer.split()[-1].lower() if self.text_buffer.strip() else ""
        if not last or self.text_buffer.endswith(" "):
            return []
        return [w for w in COMMON_WORDS if w.startswith(last) and w != last][:4]
