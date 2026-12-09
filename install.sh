#!/usr/bin/env bash
# atpick installer for GNOME. No sudo, no root service: atpick runs inside IBus, as you.
#   ./install.sh               install, then log out and back in, then: atpick --on
#   ./install.sh --uninstall
set -euo pipefail

DIR="$HOME/.local/share/atpick"
BIN="$HOME/.local/bin/atpick"
ENVD="$HOME/.config/environment.d/60-atpick.conf"
ENTRIES="${XDG_CONFIG_HOME:-$HOME/.config}/atpick/entries.txt"
PY=/usr/bin/python3   # the system Python: it has the IBus bindings

if [[ "${1:-}" == "--uninstall" ]]; then
  [[ -x "$BIN" ]] && "$BIN" --off >/dev/null 2>&1 || true
  rm -rf "$DIR" "$BIN" "$ENVD"
  echo "atpick removed. Your entries stay in $ENTRIES. Log out and back in to finish."
  exit 0
fi

# --- dependencies
if ! $PY -c 'import gi; gi.require_version("IBus", "1.0"); gi.require_version("Gio", "2.0")' 2>/dev/null; then
  echo "Missing: IBus with its Python bindings"
  echo "  Fedora: sudo dnf install ibus python3-gobject"
  echo "  Ubuntu: sudo apt install ibus gir1.2-ibus-1.0 python3-gi"
  exit 1
fi

# --- program and its IBus component (IBus looks for it through IBUS_COMPONENT_PATH)
here="$(cd "$(dirname "$0")" && pwd)"
install -Dm644 "$here/atpick.py" "$DIR/atpick.py"
mkdir -p "$(dirname "$BIN")" "$DIR/component" "$(dirname "$ENVD")"
printf '#!/bin/sh\nexec %s "%s/atpick.py" "$@"\n' "$PY" "$DIR" > "$BIN"
chmod 755 "$BIN"
cat > "$DIR/component/atpick.xml" <<EOF
<?xml version="1.0" encoding="utf-8"?>
<component>
  <name>io.github.fogerqwak.atpick</name>
  <description>atpick: @@ for a menu of your email addresses</description>
  <exec>$BIN --ibus</exec>
  <version>1.0</version>
  <author>Bohdan Sulyma</author>
  <license>MIT</license>
  <homepage>https://github.com/Fogerqwak/atpick</homepage>
  <textdomain>atpick</textdomain>
  <engines exec="$BIN --xml"/>
</component>
EOF
# IBUS_COMPONENT_PATH replaces the default folder, so the system one stays first.
sys_dir=$(pkg-config --variable=pkgdatadir ibus-1.0 2>/dev/null || echo /usr/share/ibus)/component
echo "IBUS_COMPONENT_PATH=$sys_dir:$DIR/component" > "$ENVD"

# --- a starter list
if [[ ! -f "$ENTRIES" ]]; then
  mkdir -p "$(dirname "$ENTRIES")"
  printf '# One entry per line. Type @@ in any text field to pick one.\nyou@example.com\n' > "$ENTRIES"
fi

echo "atpick installed."
echo "  1. Put your addresses in $ENTRIES (or run: atpick --edit)"
echo "  2. Log out and back in once, so IBus finds atpick"
echo "  3. Run: atpick --on     (atpick --off switches back)"
