"""Unit tests for the parts of azahar-xr that need no display: python3 -m pytest -q"""

import importlib.machinery
import importlib.util
import os

import pytest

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
    env = {"HOME": "/h", "VK_ICD_FILENAMES": "/x.json", "VK_DRIVER_FILES": "/y.json"}
    cmd, child = ax.launch_command("flatpak", ["flatpak", "run"], env, "/r/game.3ds")
    assert cmd == ["flatpak", "run", "--command=azahar", ax.FLATPAK_ID, "--fullscreen",
                   "/r/game.3ds"]
    assert child == {"HOME": "/h"}  # as the Flatpak's own wrapper script would leave it
    cmd, child = ax.launch_command("binary", ["/usr/bin/azahar"], env, None)
    assert cmd == ["/usr/bin/azahar", "--fullscreen"]
    assert child == env


def test_crashed_early():
    assert ax.crashed_early(134, 2.0) and ax.crashed_early(139, 2.0)  # through flatpak run
    assert ax.crashed_early(-11, 2.0) and ax.crashed_early(-6, 2.0)   # a direct child
    assert not ax.crashed_early(0, 2.0) and not ax.crashed_early(1, 2.0)
    assert not ax.crashed_early(143, 2.0) and not ax.crashed_early(-15, 2.0)  # stopped, not crashed
    assert not ax.crashed_early(139, ax.EARLY_CRASH_S + 1)  # a crash in the middle of play


def _fake_cpus(tmp_path, siblings):
    for n, text in enumerate(siblings):
        d = tmp_path / "cpu" / f"cpu{n}" / "topology"
        d.mkdir(parents=True)
        (d / "thread_siblings_list").write_text(text + "\n")
    (tmp_path / "cpu" / "cpufreq").mkdir()
    return str(tmp_path / "cpu")


def test_parse_cpu_list():
    assert ax.parse_cpu_list("0-1\n") == {0, 1}
    assert ax.parse_cpu_list("0,4") == {0, 4}
    assert ax.parse_cpu_list("2-3,6") == {2, 3, 6}
    assert ax.parse_cpu_list("") == set()


def test_sibling_pairs(tmp_path):
    deck = _fake_cpus(tmp_path, ["0-1", "0-1", "2-3", "2-3", "4-5", "4-5", "6-7", "6-7"])
    assert ax.sibling_pairs(range(8), deck) == [(0, 1), (2, 3), (4, 5), (6, 7)]
    assert ax.sibling_pairs({0, 2, 3, 4}, deck) == [(2, 3)]  # only CPUs this process may use
    assert ax.sibling_pairs(range(8), str(tmp_path / "missing")) == []


def test_sibling_pairs_numbered_the_other_way_and_without_smt(tmp_path):
    split = _fake_cpus(tmp_path / "a", ["0,4", "1,5", "2,6", "3,7", "0,4", "1,5", "2,6", "3,7"])
    assert ax.sibling_pairs(range(8), split) == [(0, 4), (1, 5), (2, 6), (3, 7)]
    plain = _fake_cpus(tmp_path / "b", ["0", "1", "2", "3"])
    assert ax.sibling_pairs(range(4), plain) == []


def test_start_cpus_takes_turns():
    pairs = [(0, 1), (2, 3), (4, 5), (6, 7)]
    assert ax.start_cpus(1, pairs) == {6, 7}
    assert ax.start_cpus(2, pairs) is None  # every CPU, in case the pair is the trouble
    assert ax.start_cpus(3, pairs) == {4, 5}
    assert ax.start_cpus(5, pairs) == {2, 3}
    assert ax.start_cpus(1, []) is None
    assert ax.start_cpus(3, [(0, 1)]) == {0, 1}


def _wait_for(check, seconds=5.0):
    import time
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.02)
    return False


def test_has_pool_thread():
    import subprocess
    import sys
    code = ("import ctypes, time; ctypes.CDLL(None).prctl(15, %r, 0, 0, 0); time.sleep(30)"
            % ax.POOL_THREAD.encode())
    named = subprocess.Popen([sys.executable, "-c", code])
    plain = subprocess.Popen(["sleep", "30"])
    try:
        assert _wait_for(lambda: ax.has_pool_thread(named.pid))
        assert not ax.has_pool_thread(plain.pid)
    finally:
        named.kill(), plain.kill()
        named.wait(), plain.wait()
    assert not ax.has_pool_thread(named.pid)  # gone


@pytest.mark.parametrize("pool_thread", [True, False])
def test_azahar_starts_on_few_cpus_and_gets_them_all_back(monkeypatch, pool_thread):
    import sys
    import threading
    import time
    every = os.sched_getaffinity(0)
    if len(every) < 2:
        pytest.skip("needs two CPUs")
    few = {min(every)}
    monkeypatch.setattr(ax, "WIDEN_AFTER_S", 0.3)
    monkeypatch.setattr(ax, "WIDEN_LATEST_S", 30.0 if pool_thread else 0.6)
    code = "import ctypes, time; time.sleep(0.4);"
    if pool_thread:
        code += "ctypes.CDLL(None).prctl(15, %r, 0, 0, 0);" % ax.POOL_THREAD.encode()
    proc = ax.start_azahar([sys.executable, "-c", code + "time.sleep(30)"], dict(os.environ), few)
    stop = threading.Event()
    try:
        assert _wait_for(lambda: os.sched_getaffinity(proc.pid) == few)
        t0 = time.monotonic()
        th = threading.Thread(target=ax.widen_when_started, args=(proc, every, stop), daemon=True)
        th.start()
        time.sleep(0.25)
        assert os.sched_getaffinity(proc.pid) == few  # not before its risky moment is over
        assert _wait_for(lambda: os.sched_getaffinity(proc.pid) == every)
        assert time.monotonic() - t0 >= (0.6 if pool_thread else 0.5)
    finally:
        stop.set()
        proc.kill()
        proc.wait()
    th.join(timeout=5)
    assert not th.is_alive()


def test_widening_stops_when_azahar_ends(monkeypatch):
    import threading
    proc = ax.start_azahar(["true"], dict(os.environ), None)
    proc.wait()
    th = threading.Thread(target=ax.widen_when_started,
                          args=(proc, os.sched_getaffinity(0), threading.Event()), daemon=True)
    th.start()
    th.join(timeout=5)
    assert not th.is_alive()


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


# ------------------------------------------------------------- running it


def _fake_azahar(tmp_path, body):
    exe = tmp_path / "fake" / "azahar"
    exe.parent.mkdir()
    exe.write_text("#!/bin/sh\n" + body)
    exe.chmod(0o755)
    return str(exe)


def _run_launcher(tmp_path, exe, **kw):
    import subprocess
    cfg = tmp_path / "qt-config.ini"
    cfg.write_text(INI)
    env = {k: v for k, v in os.environ.items()
           if k not in ("GAMESCOPE_WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP")}
    cmd = [_path, "--no-place", "--azahar", exe, "--config", str(cfg)]
    return cfg, subprocess.Popen(cmd, env=env, stderr=subprocess.PIPE, text=True, **kw)


def test_a_startup_crash_is_retried_and_settings_are_put_back(tmp_path):
    count = tmp_path / "count"
    exe = _fake_azahar(tmp_path, f"""
n=$(cat {count} 2>/dev/null || echo 0); n=$((n + 1)); echo $n > {count}
grep -q '^render_3d=2' {tmp_path}/qt-config.ini || exit 9
[ $n -le 2 ] && kill -SEGV $$
exit 0
""")
    cfg, p = _run_launcher(tmp_path, exe)
    _, err = p.communicate(timeout=60)
    assert p.returncode == 0, err
    assert count.read_text().strip() == "3"
    assert err.count("starting it again") == 2
    assert ax.ini_get(cfg.read_text(), "Layout", "render_3d") == "0"


def test_it_gives_up_after_max_starts(tmp_path):
    count = tmp_path / "count"
    exe = _fake_azahar(tmp_path, f"echo x >> {count}\nkill -ABRT $$\n")
    cfg, p = _run_launcher(tmp_path, exe)
    _, err = p.communicate(timeout=60)
    assert p.returncode == 134 and "giving up" in err
    assert len(count.read_text().split()) == ax.MAX_STARTS
    assert ax.ini_get(cfg.read_text(), "Layout", "render_3d") == "0"


def test_an_ordinary_failure_is_not_retried(tmp_path):
    count = tmp_path / "count"
    exe = _fake_azahar(tmp_path, f"echo x >> {count}\nexit 3\n")
    cfg, p = _run_launcher(tmp_path, exe)
    p.communicate(timeout=60)
    assert p.returncode == 3 and len(count.read_text().split()) == 1


def test_being_stopped_by_steam_stops_azahar_and_puts_settings_back(tmp_path):
    import signal
    import time
    pidfile = tmp_path / "pid"
    exe = _fake_azahar(tmp_path, f"echo $$ > {pidfile}\nexec sleep 60\n")
    cfg, p = _run_launcher(tmp_path, exe)
    for _ in range(100):
        if pidfile.exists() and pidfile.read_text().strip():
            break
        time.sleep(0.05)
    assert ax.ini_get(cfg.read_text(), "Layout", "render_3d") == "2"
    child = int(pidfile.read_text())
    p.send_signal(signal.SIGTERM)
    p.communicate(timeout=30)
    assert ax.ini_get(cfg.read_text(), "Layout", "render_3d") == "0"
    time.sleep(0.2)
    try:
        os.kill(child, 0)
        alive = open(f"/proc/{child}/stat").read().split()[2] != "Z"
    except (OSError, IndexError):
        alive = False
    assert not alive
