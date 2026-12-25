# azahar-xr

Play Nintendo 3DS games in stereoscopic 3D on XR glasses (VITURE, XREAL) with the
[Azahar](https://azahar-emu.org) emulator on Linux.

Azahar can already draw the two eyes side by side. `azahar-xr` is a small launcher that does the
rest: it puts the glasses in their 3840x1080 side by side (SBS) mode, turns on Azahar's stereo
output, sends the game full screen to the glasses, and puts everything back when you quit. Azahar
itself is not patched: any stock build, AppImage, or distribution package works.

The picture is fixed to your head, like a 3DS held in front of you. There is no head tracking yet.

## Status

Early. Written and unit tested on a ThinkPad (Gentoo, Xorg, MATE) for the VITURE Pro XR.

| | State |
|---|---|
| Output detection, SBS switch checks, config edit and restore | unit tested |
| Stereo picture on VITURE Pro XR | confirmed 2026-12-24 with Super Mario 3D Land (Xorg, Azahar built from source) |
| Moving the full screen game to the glasses (X11) | confirmed 2026-12-24 (Xorg, MATE) |
| XREAL (Air 2 Pro and others with a 3840x1080 SBS mode) | untested; nothing in the launcher is VITURE specific |
| Steam Deck, Desktop Mode and Game Mode | untested; see below |
| Wayland desktops | no window placement; use `--no-place` |

## Requirements

- Linux and Python 3.11 or later (standard library only).
- Azahar, any recent version with the "Side by Side Full Width" stereo mode.
- XR glasses with a 3840x1080 SBS mode.
- Optional: [XRLinuxDriver](https://github.com/wheaney/XRLinuxDriver), so that the launcher can
  switch the glasses to SBS and back for you. Without it, switch them with the glasses' own
  button before you start.
- For window placement: an X11 session with `xrandr` and `libX11`.

## Use

```
./azahar-xr                    # pick a game from Azahar's list
./azahar-xr path/to/game.3ds   # start one game
./azahar-xr --depth 70 --swap-eyes path/to/game.3ds
```

With no game given, Azahar's window stays on your ordinary display so you can read the game
list. When a game starts and goes full screen, the launcher moves it to the glasses.

| Option | What it does |
|---|---|
| `--depth 0-100` | The 3D slider. Default: keep Azahar's value, or 50 if it is 0 (which is flat). |
| `--swap-eyes`, `--no-swap-eyes` | Swap the two eyes, for when depth looks inside out. |
| `--output NAME` | Use this `xrandr` output, whatever its size. Default: the 3840x1080 one. |
| `--sbs-switch auto\|off` | Ask XRLinuxDriver to switch the glasses to SBS when needed. Default `auto`. |
| `--no-place` | Do not look for an output or move the window (gamescope, Wayland). |
| `--azahar PATH` | The Azahar binary or AppImage. Default: `$AZAHAR`, then `azahar` on `PATH`. |
| `--config FILE` | Azahar's `qt-config.ini`. Default: `~/.config/azahar-emu/qt-config.ini`. |

In Azahar, Ctrl++ and Ctrl+- change the 3D depth while you play, Ctrl+3 toggles 3D, F10 cycles
the screen layout, and F11 or Esc leaves full screen.

## What it changes, and what it puts back

- In Azahar's `qt-config.ini`, section `[Layout]`: `render_3d` is set to side by side full width
  for the session and restored at exit, so Azahar is back to 2D on an ordinary screen. The depth
  (`factor_3d`) and, if you passed the option, `swap_eyes_3d` are kept.
- The glasses: if the launcher switched them to SBS, it switches them back to 1080p at exit.

## Steam Deck

Not tested yet. What is expected:

- Desktop Mode: a Wayland session (Plasma) by default since SteamOS 3.8, so the launcher cannot
  place the window; use `--no-place` and put the game on the glasses yourself. An X11 session can
  still be chosen in Steam's developer settings, and there it should work as on any X11 desktop.
- Game Mode: gamescope owns the display, so run with `--no-place` and switch the glasses to SBS
  yourself. Whether gamescope passes a 3840x1080 frame to the glasses unscaled is the open
  question.

## Tests

```
python3 -m pytest -q
```

## License

GPL-2.0, see `LICENSE`. Not affiliated with the Azahar project, VITURE, XREAL, or Nintendo.
