<img src="./assets/banner.svg" alt="atpick: type @@ in any text field, pick one of your email addresses, press Enter" width="100%" />

**atpick** puts your email addresses one keystroke away on GNOME. Type `@@` in any text
field: a browser form, a mail client, a terminal, a chat. A small menu with your addresses
opens right under the cursor. Arrows and Enter, or just the number, and the address is in.

## Why I built it

I use several addresses: work, personal, one for each project. Sign up forms, invoices and
"send it to me" messages ask for one of them all day, and I was tired of typing
`firstname.lastname@` by hand and fixing typos.

My first version read the keyboard directly, as root, and grabbed it while the menu was
open. It worked, but it was a root process seeing every key I pressed, and if it crashed at
the wrong moment the keyboard got stuck. Not something I would ask anyone else to run.

atpick is the rewrite done the proper way: it is an **input method** for IBus, the same
mechanism GNOME uses for Japanese or Chinese typing. It runs as you, it only sees keys typed
into text fields, and the menu is GNOME's own candidate popup.

## What it does

- **`@@` opens the menu.** One `@` types as usual, so writing a normal address is unchanged.
- **Picks fast.** Up and Down, then Enter or Tab. Or press 1 to 9 to pick directly. A click
  works too.
- **Gets out of your way.** Esc keeps `@@` as typed. Any other key closes the menu and goes
  through. Backspace steps back. Ctrl and Alt shortcuts are never eaten.
- **Your layouts stay yours.** atpick makes one version of each keyboard layout you already
  have in GNOME (English, Slovak QWERTY, German...). They type exactly the same.
- **No root, no service, no network.** IBus starts it when needed. Nothing is sent anywhere.
- **Not only emails.** Every line of the list is an entry: phone numbers, IBANs, your
  company address, a link you paste ten times a day.

## Install

Needs GNOME with IBus (the default on Fedora and Ubuntu).

```bash
# Fedora
sudo dnf install ibus python3-gobject
# Ubuntu
sudo apt install ibus gir1.2-ibus-1.0 python3-gi

git clone https://github.com/Fogerqwak/atpick && cd atpick && ./install.sh
```

Then:

1. Put your addresses in `~/.config/atpick/entries.txt`, one per line (`atpick --edit`
   opens it). Changes work right away.
2. Log out and back in once, so IBus finds atpick.
3. Run `atpick --on`. Your layouts in the top bar are now their atpick versions.

`atpick --off` switches back to the plain layouts. `./install.sh --uninstall` removes
everything except your list.

Added a new keyboard layout later? Run `atpick --off`, add it in Settings, run
`atpick --on`, then `ibus restart`.

## How it works

- `install.sh` copies `atpick.py` to `~/.local/share/atpick` and writes an IBus component
  file there. IBus only reads components from a system folder, so the installer adds
  `IBUS_COMPONENT_PATH` (the system folder first, then this one) to
  `~/.config/environment.d`. That is why the one re-login is needed, and why no sudo is.
- IBus asks `atpick --xml` which engines exist: one per layout in your GNOME settings.
- `atpick --on` swaps each layout in GNOME's input sources for its atpick engine.
- While you type, an `@` is held as preedit text (shown underlined, not yet in the app).
  A second `@` opens the candidate menu; anything else releases the `@` as normal.

Every key decision lives in one small state machine, `Picker`, tested without IBus in
`test_atpick.py`.

## License

MIT
