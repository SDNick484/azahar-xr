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
