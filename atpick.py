#!/usr/bin/env python3
"""atpick: type @@ in any text field, pick one of your email addresses, press Enter.

An IBus input method that types exactly like your normal keyboard layout, plus one trick:
two @ in a row open a menu with your addresses (or any snippets). It runs as you, inside
IBus, like the input methods for Japanese or Chinese: no root, no keyboard grabbing.

  atpick --ibus   started by ibus-daemon: serve the engines
  atpick --xml    print one engine per keyboard layout you have in GNOME
  atpick --on     switch your GNOME layouts to their atpick versions (after the re-login)
  atpick --off    switch them back
  atpick --edit   open the list of entries in your text editor

Entries: ~/.config/atpick/entries.txt, one per line, # starts a comment.
"""
import os, sys
from xml.sax.saxutils import escape

CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "atpick", "entries.txt")

# Keyvals and modifier bits (X11 / IBus values), so the logic below runs without IBus.
AT, BACKSPACE, TAB, ENTER, KP_ENTER, ESC, UP, DOWN = 0x40, 0xff08, 0xff09, 0xff0d, 0xff8d, 0xff1b, 0xff52, 0xff54
RELEASE = 1 << 30
COMBO = 4 | 8 | 64 | (1 << 26) | (1 << 28)   # Ctrl, Alt, Mod4, Super, Meta: shortcuts pass straight through


def load_entries(path=None):
    try:
        with open(path or CONF, encoding="utf-8") as f:
            return [s for s in (line.strip() for line in f) if s and not s.startswith("#")]
    except FileNotFoundError:
        return []


class Picker:
    """The whole behaviour, as a state machine. key() returns (handled, ops) where ops are
    ("pre", text) show uncommitted text, ("commit", text), ("menu", items, sel), ("hide",)."""

    def __init__(self, load=load_entries):
        self.load, self.n, self.items, self.sel = load, 0, [], 0   # n: how many @ are waiting

    def reset(self):
        self.n = 0

    def _done(self, handled, commit, menu_open):
        self.n = 0
        ops = ([("hide",)] if menu_open else []) + [("pre", "")]
        return handled, ops + ([("commit", commit)] if commit else [])

    def key(self, kv, state):
        if state & RELEASE:
            return False, []
        if self.n == 0:
            if kv == AT and not state & COMBO:
                self.n = 1
                return True, [("pre", "@")]
            return False, []
        if state & COMBO:                     # Ctrl+something while waiting: keep the @, let the shortcut work
            return self._done(False, "@" * self.n, self.n == 2)

        if self.n == 1:
            if kv == AT:
                self.items = self.load()
                if not self.items:
                    return self._done(True, "@@", False)
                self.n, self.sel = 2, 0
                return True, [("pre", "@@"), ("menu", self.items, 0)]
            if kv == BACKSPACE:
                return self._done(True, "", False)
            return self._done(False, "@", False)   # an ordinary @ followed by anything else

        # n == 2: the menu is open
        if kv in (UP, DOWN):
            self.sel = (self.sel + (1 if kv == DOWN else -1)) % len(self.items)
            return True, [("menu", self.items, self.sel)]
        if kv in (ENTER, KP_ENTER, TAB):
            return self.pick(self.sel)
        if ord("1") <= kv <= ord("9") and kv - ord("1") < len(self.items):
            return self.pick(kv - ord("1"))
        if kv == BACKSPACE:
            self.n = 1
            return True, [("hide",), ("pre", "@")]
        if kv == ESC:
            return self._done(True, "@@", True)
        return self._done(False, "@@", True)

    def pick(self, i):
        return self._done(True, self.items[i], True)


def engine_name(layout, variant):
    return "atpick-" + layout + ("-" + variant if variant else "")


def to_engine(source):
    """GNOME input source ('xkb', 'sk+qwerty') -> ('ibus', 'atpick-sk-qwerty'). Others unchanged."""
    t, s = source
    return ("ibus", engine_name(*(s.split("+", 1) + [""])[:2])) if t == "xkb" else source


def to_xkb(source):
    """The way back: ('ibus', 'atpick-sk-qwerty') -> ('xkb', 'sk+qwerty'). Others unchanged."""
    t, s = source
    if t == "ibus" and s.startswith("atpick-"):
        lay, _, var = s[len("atpick-"):].partition("-")
        return ("xkb", lay + ("+" + var if var else ""))
    return source


def sources_setting():
    from gi.repository import Gio
    return Gio.Settings.new("org.gnome.desktop.input-sources")


def layouts():
    """Your GNOME keyboard layouts as (layout, variant), whether atpick is switched on or not. Falls back to us."""
    try:
        src = sources_setting().get_value("sources").unpack()
        out = [tuple((to_xkb(x)[1].split("+") + [""])[:2]) for x in src if to_xkb(x)[0] == "xkb"]
    except Exception:
        out = []
    return out or [("us", "")]


def switch(on):
    """Swap your GNOME layouts for their atpick versions (on) or back (off)."""
    from gi.repository import GLib
    st = sources_setting()
    new = [to_engine(x) if on else to_xkb(x) for x in st.get_value("sources").unpack()]
    st.set_value("sources", GLib.Variant("a(ss)", new))
    st.sync()
    return new


def engines_xml(lays):
    rows = []
    for lay, var in lays:
        shown = lay + (" " + var if var else "")
        rows.append(
            "<engine>"
            f"<name>{escape(engine_name(lay, var))}</name>"
            f"<longname>{escape(shown)} + @@ emails</longname>"
            "<description>Your keyboard layout, plus @@ for a menu of your email addresses</description>"
            "<language>other</language><license>MIT</license><author>Bohdan Sulyma</author>"
            f"<layout>{escape(lay)}</layout><layout_variant>{escape(var)}</layout_variant>"
            f"<symbol>{escape(lay)}</symbol><rank>0</rank>"
            "</engine>")
    return "<engines>" + "".join(rows) + "</engines>"


def serve():
    import gi
    gi.require_version("IBus", "1.0")
    from gi.repository import IBus, GLib

    class Engine(IBus.Engine):
        __gtype_name__ = "AtpickEngine"

        def __init__(self, **kw):
            super().__init__(**kw)
            self.p = Picker()
            self.table = IBus.LookupTable.new(9, 0, True, True)
            self.table.set_orientation(IBus.Orientation.VERTICAL)

        def apply(self, ops):
            for op in ops:
                if op[0] == "pre":
                    # COMMIT: if you click away, IBus types the waiting @ instead of dropping it
                    self.update_preedit_text_with_mode(IBus.Text.new_from_string(op[1]), len(op[1]), bool(op[1]),
                                                       IBus.PreeditFocusMode.COMMIT)
                elif op[0] == "commit":
                    self.commit_text(IBus.Text.new_from_string(op[1]))
                elif op[0] == "menu":
                    self.table.clear()
                    for s in op[1]:
                        self.table.append_candidate(IBus.Text.new_from_string(s))
                    self.table.set_cursor_pos(op[2])
                    self.update_lookup_table(self.table, True)
                elif op[0] == "hide":
                    self.hide_lookup_table()

        def do_process_key_event(self, keyval, keycode, state):
            handled, ops = self.p.key(keyval, state)
            self.apply(ops)
            return handled

        def do_candidate_clicked(self, index, button, state):
            if self.p.n == 2:
                self.apply(self.p.pick(index)[1])

        def do_focus_out(self):
            self.p.reset()
            self.hide_lookup_table()

        def do_reset(self):
            self.p.reset()
            self.hide_lookup_table()

    IBus.init()
    bus = IBus.Bus()
    loop = GLib.MainLoop()
    bus.connect("disconnected", lambda *_: loop.quit())
    factory = IBus.Factory.new(bus.get_connection())
    for lay, var in layouts():
        factory.add_engine(engine_name(lay, var), Engine.__gtype__)
    bus.request_name("io.github.fogerqwak.atpick", 0)
    loop.run()


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--xml":
        print(engines_xml(layouts()))
    elif arg == "--ibus":
        serve()
    elif arg in ("--on", "--off"):
        print("Input sources:", ", ".join(s for _, s in switch(arg == "--on")))
    elif arg == "--edit":
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        if not os.path.exists(CONF):
            with open(CONF, "w", encoding="utf-8") as f:
                f.write("# One entry per line. Type @@ anywhere to pick one.\n")
        os.execvp("xdg-open", ["xdg-open", CONF])
    else:
        print(__doc__.strip())


if __name__ == "__main__":
    main()
