"""Runs without IBus or GNOME: the key handling and the engine list."""
import importlib.util
import os

spec = importlib.util.spec_from_file_location("atpick", os.path.join(os.path.dirname(os.path.abspath(__file__)), "atpick.py"))
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)

MAILS = ["me@work.com", "me@home.org", "sales@shop.io"]


def run(keys, items=MAILS):
    """Feed keys, return (typed text as the app would end up with it, last handled flag, picker)."""
    p, out, handled = a.Picker(lambda: list(items)), [], None
    for k in keys:
        kv, state = (k if isinstance(k, tuple) else (ord(k) if isinstance(k, str) else k, 0))
        handled, ops = p.key(kv, state)
        out += [op[1] for op in ops if op[0] == "commit"]
        if not handled and not state:
            out.append(chr(kv) if kv < 0x100 else "")
    return "".join(out), handled, p


# a normal email address types through untouched
assert run("a@b.c")[0] == "a@b.c"
# @@ + Enter picks the first entry, the @@ themselves never reach the app
assert run(["@", "@", a.ENTER])[0] == "me@work.com"
# arrows move, wrap around, Tab also picks
assert run(["@", "@", a.DOWN, a.DOWN, a.TAB])[0] == "sales@shop.io"
assert run(["@", "@", a.UP, a.ENTER])[0] == "sales@shop.io"
# a digit picks directly
assert run(["@", "@", "2"])[0] == "me@home.org"
# Esc keeps what you typed
assert run(["@", "@", a.ESC])[0] == "@@"
# typing on with the menu open keeps @@ and the key goes through
assert run(["@", "@", "x"])[0] == "@@x"
# Backspace steps back: @@ -> @ -> nothing
assert run(["@", "@", a.BACKSPACE, a.BACKSPACE, "z"])[0] == "z"
# no entries configured: @@ is just @@
assert run(["@", "@"], items=[])[0] == "@@"
# shortcuts are never eaten, the waiting @ is kept
assert run(["@", (ord("v"), 4)])[0] == "@"
assert run([(a.AT, 4)])[1] is False
# releases always pass
assert a.Picker(lambda: MAILS).key(a.AT, a.RELEASE) == (False, [])
# entries file: blanks and comments skipped
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_entries_test.txt")
open(p, "w").write("# mine\nme@work.com\n\n  me@home.org  \n")
assert a.load_entries(p) == ["me@work.com", "me@home.org"]
os.remove(p)
assert a.load_entries("/nonexistent") == []
# one engine per layout, variants kept
x = a.engines_xml([("us", ""), ("sk", "qwerty")])
assert "<name>atpick-us</name>" in x and "<name>atpick-sk-qwerty</name>" in x and "<layout_variant>qwerty</layout_variant>" in x
print("ok")
# GNOME sources there and back, other input methods untouched
for src in [("xkb", "us"), ("xkb", "sk+qwerty"), ("xkb", "us+alt-intl"), ("ibus", "anthy")]:
    assert a.to_xkb(a.to_engine(src)) == src, src
assert a.to_engine(("xkb", "sk+qwerty")) == ("ibus", "atpick-sk-qwerty")
assert a.to_engine(("ibus", "anthy")) == ("ibus", "anthy")
print("ok sources")
