"""Unit tests for the parts of azahar-xr that need no display: python3 -m pytest -q"""

import importlib.machinery
import importlib.util
import os

_path = os.path.join(os.path.dirname(__file__), "azahar-xr")
_loader = importlib.machinery.SourceFileLoader("azahar_xr", _path)
_spec = importlib.util.spec_from_loader("azahar_xr", _loader)
ax = importlib.util.module_from_spec(_spec)
_loader.exec_module(ax)


XRANDR = """Screen 0: minimum 320 x 200, current 5760 x 1200, maximum 16384 x 16384
eDP connected primary 1920x1200+0+0 (normal left inverted right x axis y axis) 302mm x 188mm
   1920x1200     60.00*+
DisplayPort-0 connected 3840x1080+1920+0 (normal left inverted right x axis y axis) 120mm x 70mm
   3840x1080     60.00*+
DisplayPort-1 disconnected (normal left inverted right x axis y axis)
HDMI-A-0 connected (normal left inverted right x axis y axis)
"""


def test_parse_xrandr_and_pick():
    outs = ax.parse_xrandr(XRANDR)
    assert outs == [("eDP", 1920, 1200, 0, 0), ("DisplayPort-0", 3840, 1080, 1920, 0)]
    assert ax.pick_output(outs, None)[0] == "DisplayPort-0"
    assert ax.pick_output(outs, "eDP")[0] == "eDP"
    assert ax.pick_output(outs[:1], None) is None


def test_driver_state():
    st = ax.parse_driver_state(
        "heartbeat=100\nsbs_mode_supported=true\nsbs_mode_enabled=false\ndevice_license={}\n"
    )
    assert ax.driver_sbs_problem(st, 102) is None
    assert "not running" in ax.driver_sbs_problem(st, 200)
    assert "no glasses" in ax.driver_sbs_problem({"heartbeat": "100"}, 100)
    st["sbs_mode_enabled"] = "true"
    assert "already" in ax.driver_sbs_problem(st, 100)
    st["sbs_mode_supported"] = "false"
    assert "cannot switch" in ax.driver_sbs_problem(st, 100)
    assert "not running" in ax.driver_sbs_problem({}, 100)


INI = """[Layout]
render_3d=0
render_3d\\default=true
factor_3d=0
factor_3d\\default=true

[UI]
fullscreen=false
"""


def test_ini_set_replaces_inserts_and_removes():
    t = ax.ini_set(INI, "Layout", "render_3d", "2")
    assert ax.ini_get(t, "Layout", "render_3d") == "2"
    assert ax.ini_get(t, "Layout", "render_3d\\default") == "true"
    assert t.count("render_3d=") == 1
    t = ax.ini_set(t, "Layout", "swap_eyes_3d", "true")
    assert t.index("swap_eyes_3d=true") < t.index("[UI]")
    assert ax.ini_get(t, "UI", "fullscreen") == "false"
    t = ax.ini_set(t, "Layout", "swap_eyes_3d", None)
    assert "swap_eyes_3d" not in t
    assert ax.ini_set(INI, "Layout", "render_3d", "0") == INI
    t = ax.ini_set("", "Layout", "render_3d", "2")
    assert t == "[Layout]\nrender_3d=2\n"
    t = ax.ini_set("[UI]\nx=1\n", "Layout", "render_3d", "2")
    assert t == "[UI]\nx=1\n\n[Layout]\nrender_3d=2\n"


def test_apply_and_restore_roundtrip(tmp_path):
    p = tmp_path / "azahar-emu" / "qt-config.ini"
    p.parent.mkdir()
    p.write_text(INI)
    saved = ax.apply_config(str(p), None, None)
    t = p.read_text()
    assert ax.ini_get(t, "Layout", "render_3d") == "2"
    assert ax.ini_get(t, "Layout", "render_3d\\default") == "false"
    assert ax.ini_get(t, "Layout", "factor_3d") == "50"
    assert "swap_eyes_3d" not in t
    ax.restore_config(str(p), saved)
    t = p.read_text()
    assert ax.ini_get(t, "Layout", "render_3d") == "0"
    assert ax.ini_get(t, "Layout", "render_3d\\default") == "true"
    assert ax.ini_get(t, "Layout", "factor_3d") == "50"  # depth is kept on purpose


def test_apply_keeps_a_set_depth_and_handles_no_file(tmp_path):
    p = tmp_path / "a" / "qt-config.ini"
    saved = ax.apply_config(str(p), None, True)
    t = p.read_text()
    assert ax.ini_get(t, "Layout", "swap_eyes_3d") == "true"
    assert saved == {"render_3d": None, "render_3d\\default": None}
    ax.restore_config(str(p), saved)
    assert "render_3d" not in p.read_text()
    p.write_text("[Layout]\nfactor_3d=80\n")
    ax.apply_config(str(p), None, None)
    assert ax.ini_get(p.read_text(), "Layout", "factor_3d") == "80"
    ax.apply_config(str(p), 30, None)
    assert ax.ini_get(p.read_text(), "Layout", "factor_3d") == "30"


def test_depth_zero_in_qt_variant_form():
    zero = "@Variant(\\0\\0\\0\\x84\\0\\0\\0\\0\\0\\0\\0\\0)"
    two = "@Variant(\\0\\0\\0\\x84\\0\\0\\0\\0\\0\\0\\0\\x2)"
    assert ax.depth_is_zero(f"[Layout]\nfactor_3d={zero}\nfactor_3d\\default=false\n")
    assert not ax.depth_is_zero(f"[Layout]\nfactor_3d={two}\nfactor_3d\\default=false\n")
    assert ax.depth_is_zero(f"[Layout]\nfactor_3d={two}\nfactor_3d\\default=true\n")
    assert not ax.depth_is_zero("[Layout]\nfactor_3d=80\n")
    assert ax.depth_is_zero("")


def test_apply_sets_depth_over_a_variant_zero(tmp_path):
    p = tmp_path / "qt-config.ini"
    zero = "@Variant(\\0\\0\\0\\x84\\0\\0\\0\\0\\0\\0\\0\\0)"
    p.write_text(f"[Layout]\nfactor_3d={zero}\nfactor_3d\\default=true\n")
    ax.apply_config(str(p), None, None)
    t = p.read_text()
    assert ax.ini_get(t, "Layout", "factor_3d") == "50"
    assert ax.ini_get(t, "Layout", "factor_3d\\default") == "false"


# ---------------------------------------------------------------- installs


def _exe(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n")
    path.chmod(0o755)
    return str(path)


def _flatpak(home):
    d = home / ".local/share/flatpak/app" / ax.FLATPAK_ID / "current"
    d.mkdir(parents=True)


def _which(found):
    return lambda name: found.get(name)


def test_find_install_flatpak_uses_the_sandbox_config(tmp_path):
    _flatpak(tmp_path)
    env = {"XDG_CONFIG_HOME": "/elsewhere"}
    kind, prefix, cfg = ax.find_install(
        None, env, str(tmp_path), _which({"flatpak": "/usr/bin/flatpak"}), here=str(tmp_path))
    assert (kind, prefix) == ("flatpak", ["flatpak", "run"])
    assert cfg == str(tmp_path / ".var/app" / ax.FLATPAK_ID / "config/azahar-emu/qt-config.ini")
    # the Flatpak is there but the flatpak command is not: nothing to run
    assert ax.find_install(None, env, str(tmp_path), _which({}), here=str(tmp_path)) is None


def test_find_install_appimage_and_order(tmp_path):
    home = tmp_path / "home"
    old = _exe(home / "Applications" / "azahar-2125.AppImage")
    new = _exe(home / "Applications" / "Azahar-2127.1.1.AppImage")
    (home / "Applications" / "azahar-notes.txt").write_text("x")
    here = str(tmp_path / "nowhere")
    kind, prefix, cfg = ax.find_install(None, {}, str(home), _which({}), here=here)
    assert (kind, prefix) == ("appimage", [new]) and old != new
    assert cfg == str(home / ".config/azahar-emu/qt-config.ini")
    # the Flatpak comes before an AppImage, a binary on PATH before both
    _flatpak(home)
    which = _which({"flatpak": "/usr/bin/flatpak"})
    assert ax.find_install(None, {}, str(home), which, here=here)[0] == "flatpak"
    binary = _exe(tmp_path / "bin" / "azahar")
    which = _which({"flatpak": "/usr/bin/flatpak", "azahar": binary})
    assert ax.find_install(None, {}, str(home), which, here=here)[:2] == ("binary", [binary])
    # --azahar and $AZAHAR win, and a native install honours XDG_CONFIG_HOME
    mine = _exe(tmp_path / "mine" / "azahar")
    env = {"AZAHAR": mine, "XDG_CONFIG_HOME": str(tmp_path / "cfg")}
    kind, prefix, cfg = ax.find_install(None, env, str(home), which, here=here)
    assert prefix == [mine] and cfg == str(tmp_path / "cfg/azahar-emu/qt-config.ini")
    assert ax.find_install(binary, env, str(home), which, here=here)[1] == [binary]
    assert ax.find_install(None, {}, str(tmp_path / "empty"), _which({}), here=here) is None


def test_launch_command():
    cmd, env = ax.launch_command("flatpak", ["flatpak", "run"], {"B": "2", "A": "1"},
                                 {"HOME": "/h"}, "/r/game.3ds")
    assert cmd == ["flatpak", "run", "--env=A=1", "--env=B=2", ax.FLATPAK_ID,
                   "--fullscreen", "/r/game.3ds"]
    assert env == {"HOME": "/h"}
    cmd, env = ax.launch_command("binary", ["/usr/bin/azahar"], {"A": "1"}, {"HOME": "/h"}, None)
    assert cmd == ["/usr/bin/azahar", "--fullscreen"]
    assert env == {"HOME": "/h", "A": "1"}


# -------------------------------------------------------------- environment


def test_under_gamescope_and_kde_wayland():
    assert ax.under_gamescope({"GAMESCOPE_WAYLAND_DISPLAY": "gamescope-0"})
    assert ax.under_gamescope({"XDG_CURRENT_DESKTOP": "gamescope"})
    assert not ax.under_gamescope({"XDG_CURRENT_DESKTOP": "KDE", "WAYLAND_DISPLAY": "wayland-0"})
    assert not ax.under_gamescope({})
    assert ax.on_kde_wayland({"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "KDE"})
    assert not ax.on_kde_wayland({"XDG_SESSION_TYPE": "x11", "XDG_CURRENT_DESKTOP": "KDE"})
    assert not ax.on_kde_wayland({"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "GNOME"})
    assert not ax.on_kde_wayland({"XDG_SESSION_TYPE": "x11", "XDG_CURRENT_DESKTOP": "gamescope"})


def test_gamescope_reports_its_one_output():
    text = ("Screen 0: minimum 16 x 16, current 3840 x 1080, maximum 32767 x 32767\n"
            "gamescope connected 3840x1080+0+0 (normal left inverted right x axis y axis) "
            "120mm x 70mm\n   3840x1080     59.96*+\n")
    assert ax.parse_xrandr(text) == [("gamescope", 3840, 1080, 0, 0)]


STEAMOS = 'NAME="SteamOS"\nID=steamos\nID_LIKE=arch\nVARIANT_ID=steamdeck\n'


def test_sdl_workaround_only_on_steamos_and_never_over_your_own_value():
    assert ax.sdl_workaround({}, STEAMOS) == {"SDL_JOYSTICK_HIDAPI": "0"}
    assert ax.sdl_workaround({"SDL_JOYSTICK_HIDAPI": "1"}, STEAMOS) == {}
    assert ax.sdl_workaround({}, "NAME=Gentoo\nID=gentoo\n") == {}
    assert ax.sdl_workaround({}, "NAME=x\nVERSION_ID=steamos\n") == {}
    assert ax.sdl_workaround({}, "") == {}


# -------------------------------------------------------------------- games


def _games(tmp_path):
    roms = tmp_path / "roms"
    (roms / "sub").mkdir(parents=True)
    names = ["Super Mario 3D Land (USA) (En,Fr,Es) (Rev 1).3ds", "Mario Kart 7 (USA).cci",
             "sub/Zelda - A Link Between Worlds.3DS", "Mario notes.txt"]
    for n in names:
        (roms / n).write_text("x")
    return roms


def test_game_dirs_reads_azahar_list_and_skips_what_is_not_a_directory(tmp_path):
    roms = _games(tmp_path)
    home = tmp_path / "home"
    (home / "Emulation/roms/3ds").mkdir(parents=True)
    (home / "Emulation/roms/n3ds").symlink_to("3ds")
    text = ("[UI]\nPaths\\gamedirs\\1\\path=INSTALLED\nPaths\\gamedirs\\2\\path=SYSTEM\n"
            f"Paths\\gamedirs\\3\\path={roms}\nPaths\\gamedirs\\3\\deep_scan=false\n"
            "Paths\\gamedirs\\4\\path=/no/such/dir\nPaths\\gamedirs\\size=4\n")
    assert ax.game_dirs(text, str(home)) == [str(roms), str(home / "Emulation/roms/3ds")]
    assert ax.game_dirs("", str(tmp_path / "nobody")) == []


def test_find_and_resolve_game_by_title(tmp_path):
    roms = _games(tmp_path)
    dirs = [str(roms)]
    land = str(roms / "Super Mario 3D Land (USA) (En,Fr,Es) (Rev 1).3ds")
    assert ax.find_games("mario 3d land", dirs) == [land]
    assert ax.find_games("LAND  Mario", dirs) == [land]
    assert ax.find_games("link between", dirs) == [str(roms / "sub/Zelda - A Link Between Worlds.3DS")]
    assert len(ax.find_games("mario", dirs)) == 2  # the .txt is not a game
    assert ax.find_games("", dirs) == [] and ax.find_games("metroid", dirs) == []
    assert ax.resolve_game("mario 3d land", dirs) == (land, None)
    assert ax.resolve_game(land, []) == (land, None)  # a path is used as it is
    path, why = ax.resolve_game("mario", dirs)
    assert path is None and "matches 2 games" in why and "Mario Kart 7" in why
    path, why = ax.resolve_game("metroid", dirs)
    assert path is None and "no game with those words" in why and str(roms) in why
    # a title that is exactly one game's name wins over longer names that contain it
    (roms / "Mario Kart 7 (USA) (Rev 2).cci").write_text("x")
    assert ax.resolve_game("mario kart 7 usa", dirs)[0] == str(roms / "Mario Kart 7 (USA).cci")


def test_find_games_stops_at_max_depth(tmp_path):
    deep = tmp_path / "a/b/c"
    deep.mkdir(parents=True)
    (tmp_path / "a/b/near.3ds").write_text("x")
    (deep / "far.3ds").write_text("x")
    assert ax.find_games("near", [str(tmp_path)]) == [str(tmp_path / "a/b/near.3ds")]
    assert ax.find_games("far", [str(tmp_path)]) == []


# ------------------------------------------------------------------ glasses


class _Args:
    output = None
    sbs_switch = "auto"


def test_no_driver_asks_for_the_button_and_waits(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XRD_XRDRIVER_DIR", str(tmp_path))  # no state file: driver not running
    deck = [("eDP-1", 1280, 800, 0, 0)]
    glasses = ("DP-1", 3840, 1080, 1280, 0)
    calls = {"n": 0}

    def outputs():
        calls["n"] += 1
        return deck + ([glasses] if calls["n"] > 2 else [])  # the button is pressed after a moment

    monkeypatch.setattr(ax, "list_outputs", outputs)
    monkeypatch.setattr(ax.time, "sleep", lambda s: None)
    out, switched = ax.find_glasses(_Args())
    assert out == glasses and switched is False
    err = capsys.readouterr().err
    assert "XRLinuxDriver is not running" in err and "glasses' own button" in err


def test_no_driver_and_no_button_press_gives_up_with_the_outputs(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XRD_XRDRIVER_DIR", str(tmp_path))
    monkeypatch.setattr(ax, "list_outputs", lambda: [("eDP-1", 1280, 800, 0, 0)])
    monkeypatch.setattr(ax, "BUTTON_WAIT_S", 0.05)
    out, switched = ax.find_glasses(_Args())
    assert out is None and switched is False
    assert "eDP-1 (1280x800)" in capsys.readouterr().err


def test_glasses_already_in_sbs_need_no_driver(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XRD_XRDRIVER_DIR", str(tmp_path))
    glasses = ("DP-1", 3840, 1080, 1280, 0)
    monkeypatch.setattr(ax, "list_outputs", lambda: [("eDP-1", 1280, 800, 0, 0), glasses])
    assert ax.find_glasses(_Args()) == (glasses, False)
    assert capsys.readouterr().err == ""


def test_kwin_script_names_the_output_and_its_position():
    js = ax.kwin_script(("DP-1", 3840, 1080, 1280, 0))
    assert 'NAME = "DP-1", X = 1280, Y = 0;' in js
    assert "%(" not in js and "sendClientToScreen" in js
    assert 'NAME = "DPx1"' in ax.kwin_script(('DP"x;1', 3840, 1080, 0, 0))  # nothing can break out


# -------------------------------------------------------------------- Steam

STOCK_CONTROLS = (
    "[Controls]\nprofile=0\nprofile\\default=true\n"
    'profiles\\1\\button_a="code:65,engine:keyboard"\nprofiles\\1\\button_a\\default=true\n'
    'profiles\\1\\button_home="code:66,engine:keyboard"\nprofiles\\1\\button_home\\default=true\n'
    "profiles\\1\\name=Default\n\n[Layout]\nrender_3d=0\n"
)


def test_map_steam_pad_binds_an_untouched_profile_once():
    text, changed = ax.map_steam_pad(STOCK_CONTROLS)
    assert changed
    guid = ax.STEAM_PAD_GUID
    get = lambda k: ax.ini_get(text, "Controls", "profiles\\1\\" + k)
    assert get("button_a") == f'"button:1,engine:sdl,guid:{guid},port:0"'
    assert get("button_a\\default") == "false"
    assert get("button_l") == f'"axis:2,direction:+,engine:sdl,guid:{guid},port:0,threshold:0.5"'
    assert get("button_up") == f'"direction:up,engine:sdl,guid:{guid},hat:0,port:0"'
    assert get("circle_pad") == f'"axis_x:0,axis_y:1,deadzone:0.100000,engine:sdl,guid:{guid},port:0"'
    assert get("button_home") == '"code:66,engine:keyboard"'  # no pad button for it: left alone
    assert ax.ini_get(text, "Layout", "render_3d") == "0"
    assert text.index("circle_pad") < text.index("[Layout]")
    assert ax.map_steam_pad(text) == (text, False)


def test_map_steam_pad_leaves_your_own_bindings_and_missing_files_alone():
    mine = STOCK_CONTROLS.replace("button_a\\default=true", "button_a\\default=false")
    assert ax.map_steam_pad(mine) == (mine, False)
    pad = STOCK_CONTROLS.replace('"code:65,engine:keyboard"', '"button:1,engine:sdl,guid:x,port:0"')
    assert ax.map_steam_pad(pad) == (pad, False)
    assert ax.map_steam_pad("") == ("", False)
    assert ax.map_steam_pad("[Layout]\nrender_3d=2\n")[1] is False
    second = STOCK_CONTROLS.replace("profile=0", "profile=1")  # profile 2 is active, and absent
    assert ax.map_steam_pad(second)[1] is False


def test_shortcut_title():
    assert ax.shortcut_title("/r/Super Mario 3D Land (USA) (En,Fr,Es) (Rev 1).3ds") == "Super Mario 3D Land"
    assert ax.shortcut_title("Zelda - A Link Between Worlds [b].cci") == "Zelda - A Link Between Worlds"
    assert ax.shortcut_title("(USA).3ds") == "(USA)"


def test_write_shortcut(tmp_path):
    game = tmp_path / "roms" / "Mario's Game (USA).3ds"
    game.parent.mkdir()
    game.write_text("x")
    path = ax.write_shortcut(str(game), "/home/x/.local/bin/azahar-xr", str(tmp_path / "home"), {})
    assert path == str(tmp_path / "home/.local/share/azahar-xr/shortcuts/Mario's Game (3D)")
    body = open(path).read()
    assert body.startswith("#!/bin/sh\n") and os.access(path, os.X_OK)
    last = body.strip().splitlines()[-1]
    import shlex
    assert shlex.split(last) == ["exec", "/home/x/.local/bin/azahar-xr", str(game)]
    again = ax.write_shortcut(str(game), "/elsewhere/azahar-xr", str(tmp_path / "home"),
                              {"XDG_DATA_HOME": str(tmp_path / "data")})
    assert again == str(tmp_path / "data/azahar-xr/shortcuts/Mario's Game (3D)")


def test_installer_installs_and_refuses_a_bad_download(tmp_path):
    import subprocess
    here = os.path.dirname(os.path.abspath(__file__))
    dest = tmp_path / "bin"
    env = {**os.environ, "AZAHAR_XR_DEST": str(dest), "AZAHAR_XR_URL": "file://" + _path}
    r = subprocess.run(["sh", os.path.join(here, "install.sh")], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert open(dest / "azahar-xr").read() == open(_path).read()
    assert os.access(dest / "azahar-xr", os.X_OK)
    bad = tmp_path / "bad"
    bad.write_text("<html>404</html>\n")
    env["AZAHAR_XR_URL"] = "file://" + str(bad)
    r = subprocess.run(["sh", os.path.join(here, "install.sh")], env=env, capture_output=True, text=True)
    assert r.returncode != 0 and "nothing was installed" in r.stderr
    assert open(dest / "azahar-xr").read() == open(_path).read()  # the working copy is kept
    assert [f for f in os.listdir(dest) if f != "azahar-xr"] == []
