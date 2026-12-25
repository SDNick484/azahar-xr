# azahar-xr

Play Nintendo 3DS games in stereoscopic 3D on XR glasses (VITURE, XREAL) with the
[Azahar](https://azahar-emu.org) emulator on Linux.

Azahar can already draw the two eyes side by side. `azahar-xr` is a small launcher that does the
rest: it puts the glasses in their 3840x1080 side by side (SBS) mode, turns on Azahar's stereo
output, sends the game full screen to the glasses, and puts everything back when you quit. Azahar
itself is not patched: the Flatpak from Flathub, an AppImage, a distribution package, or your own
build all work.

The picture is fixed to your head, like a 3DS held in front of you. There is no head tracking yet.

## Status

Early, but it plays. Written on a ThinkPad (Gentoo, Xorg, MATE) for the VITURE Pro XR, then tried
on a Steam Deck OLED.

| | State |
|---|---|
| Output detection, SBS switch checks, config edit and restore, install and game lookup | unit tested |
| Stereo picture on VITURE Pro XR | confirmed 2026-12-24 with Super Mario 3D Land (Xorg, Azahar built from source) |
| Moving the full screen game to the glasses (X11) | confirmed 2026-12-24 (Xorg, MATE) |
| Steam Deck, Game Mode | confirmed 2026-12-24, started from a Steam shortcut: correct 3D, unscaled, controls work, about 60 FPS. See [Steam Deck](#steam-deck) |
| Steam Deck, Desktop Mode | picture confirmed 2026-12-24 (60 FPS), including the automatic move to the glasses; the Deck's own controls do not reach the game yet |
| Moving the game to the glasses on KDE Wayland | confirmed 2026-12-24 (Plasma 6.7, Steam Deck Desktop Mode) |
| Switching the glasses through XRLinuxDriver | confirmed on the ThinkPad; not tried on the Deck, where the driver was not running |
| XREAL (Air 2 Pro and others with a 3840x1080 SBS mode) | untested; nothing in the launcher is VITURE specific |
| Other Wayland desktops (GNOME, Sway, and so on) | no window placement; use `--no-place` and move the window yourself |

## Requirements

- Linux and Python 3.11 or later (standard library only).
- Azahar, any recent version with the "Side by Side Full Width" stereo mode. The launcher looks
  for it in this order: `--azahar`, `$AZAHAR`, `azahar` on `PATH`, the Flatpak
  (`org.azahar_emu.Azahar`), then an `azahar*.AppImage` in `~/Applications`, `~/AppImages`, or
  `~/.local/bin`. It edits the config file of the install it found: the Flatpak keeps its own
  under `~/.var/app/org.azahar_emu.Azahar/config`.
- Games as decrypted images. Azahar does not load encrypted ones.
- XR glasses with a 3840x1080 SBS mode.
- Optional: [XRLinuxDriver](https://github.com/wheaney/XRLinuxDriver), so that the launcher can
  switch the glasses to SBS and back for you. Without it, switch them with the glasses' own
  button before you start.
- For window placement: `xrandr`, and either an X11 session with `libX11` or KDE Plasma on
  Wayland (the launcher loads a small KWin script through `dbus-send` and removes it at exit).
  Under gamescope there is nothing to place.

## Install

```
curl -fsSL https://raw.githubusercontent.com/SDNick484/azahar-xr/main/install.sh | sh
```

That puts the one script in `~/.local/bin/azahar-xr` and touches nothing else; run it again to
update. Or copy `azahar-xr` anywhere yourself: it has no other files.

## Use

```
azahar-xr                      # pick a game from Azahar's list
azahar-xr path/to/game.3ds     # start one game
azahar-xr "mario 3d land"      # or name it: words from the file name, in any order
azahar-xr --depth 70 --swap-eyes "mario 3d land"
azahar-xr --steam-shortcut "mario 3d land"   # add it to Steam (for Game Mode)
```

A title is looked up in the game directories set in Azahar and in EmuDeck's
`~/Emulation/roms/3ds`. It has to match exactly one game; if it matches several, the launcher
lists them.

With no game given, Azahar's window stays on your ordinary display so you can read the game
list. When a game starts and goes full screen, the launcher moves it to the glasses.

| Option | What it does |
|---|---|
| `--depth 0-100` | The 3D slider. Default: keep Azahar's value, or 50 if it is 0 (which is flat). |
| `--swap-eyes`, `--no-swap-eyes` | Swap the two eyes, for when depth looks inside out. |
| `--output NAME` | Use this `xrandr` output, whatever its size. Default: the 3840x1080 one. |
| `--sbs-switch auto\|off` | Ask XRLinuxDriver to switch the glasses to SBS when needed. Default `auto`. |
| `--no-place` | Do not look for an output or move the window. Automatic under gamescope. |
| `--steam-shortcut` | Do not start the game: make a Steam shortcut for it. |
| `--azahar PATH` | The Azahar binary or AppImage. Default: see Requirements. |
| `--config FILE` | Azahar's `qt-config.ini`. Default: the one that belongs to the Azahar found. |

If the glasses are not in SBS mode and XRLinuxDriver is not running, the launcher says so and
waits a minute for you to switch them with the glasses' own button.

In Azahar, Ctrl++ and Ctrl+- change the 3D depth while you play, Ctrl+3 toggles 3D, F10 cycles
the screen layout, and F11 or Esc leaves full screen.

## What it changes, and what it puts back

- In Azahar's `qt-config.ini`, section `[Layout]`: `render_3d` is set to side by side full width
  for the session and restored at exit, so Azahar is back to 2D on an ordinary screen. The depth
  (`factor_3d`) and, if you passed the option, `swap_eyes_3d` are kept.
- The glasses: if the launcher switched them to SBS, it switches them back to 1080p at exit.
- Under gamescope only, and only if Azahar's controls are still its keyboard defaults: the active
  control profile is bound to Steam's virtual gamepad, as Azahar's own "Auto Map" would do. This
  is kept. A profile you have set up yourself is not touched.
- On SteamOS, Azahar is started with `SDL_JOYSTICK_HIDAPI=0` (see below). Set the variable
  yourself to override that.

## Steam Deck

Tried on 2026-12-24 on a Steam Deck OLED with SteamOS 3.9.10, Azahar 2127.1.1 from Flathub, and
a VITURE Pro XR. The glasses show up as `DP-1` with a single 3840x1080 at 60 Hz mode while in SBS.

Set up, in Desktop Mode:

1. Install Azahar from Discover (or `flatpak install flathub org.azahar_emu.Azahar`).
2. Install `azahar-xr` with the line under [Install](#install).
3. `~/.local/bin/azahar-xr --steam-shortcut "mario 3d land"` for each game. The shortcut appears
   in your library under Non-Steam, named after the game with "(3D)" added.

**Game Mode** works. With the glasses in SBS, gamescope drives them at 3840x1080 and gives the
game a 3840x1080 window, so the frame arrives unscaled and each eye gets its half. Super Mario 3D
Land ran at about 60 FPS with stereo on, and the Deck's controls worked through Steam's default
gamepad layout. The launcher notices gamescope and skips the output lookup and window move.

- Azahar's own small dialogs (the Mii picker on a game's first start, for one) appear as a
  separate little window that gamescope shows by itself. Press A to accept it.
- Have the glasses in SBS when you start the game. gamescope sets the game's size when it
  starts: 3840x1080 if the glasses are in SBS at that moment. Switching the glasses to 1080p and
  back while the game ran was fine: the game kept its 3840x1080 window and the 3D picture came
  back. Starting the game in 1080p and switching to SBS afterwards has not been tried.
- The Steam interface is drawn across the whole 3840x1080 frame while the glasses are in SBS, so
  each eye sees a different half of it. Find the game with the glasses in 1080p, switch them to
  SBS, then press A to start it.
- gamescope lights one display at a time: with the glasses plugged in, the Deck's own screen is
  off.

**Desktop Mode** is KDE Plasma on Wayland, the default since SteamOS 3.8 (an X11 session can
still be chosen in Steam's developer settings). It shows the picture correctly, and the launcher
moves the game to the glasses by itself, but the Deck's own controls do not reach the game:
Steam keeps sending them as its desktop keyboard and mouse layout, even when the game is started
from a Steam shortcut. B is Esc in that layout, which makes Azahar leave full screen.

**Startup crash.** On the Deck, stock Azahar from Flathub crashed at startup in 8 of 16 runs
(`malloc(): unaligned tcache chunk detected`, or a segmentation fault), with or without a game.
With SDL's raw HID controller drivers turned off (`SDL_JOYSTICK_HIDAPI=0`) it started 16 times
out of 16, and 10 times out of 10 with no access to input devices at all. The launcher therefore
sets that variable on SteamOS. Steam's virtual gamepad does not need those drivers: it is what
the game was played with. Which HID device sets the crash off (the Deck's own controller or the
glasses) has not been narrowed down.

**Top screen on the glasses, bottom screen on the Deck.** Tried by hand in Desktop Mode, and it
works: with Azahar's "Separate Windows" layout the top screen fills each eye in stereo and the
bottom screen, drawn once, fills the Deck's own panel. The launcher does not set this up yet.

## Tests

```
python3 -m pytest -q
```

## License

GPL-2.0, see `LICENSE`. Not affiliated with the Azahar project, VITURE, XREAL, or Nintendo.
