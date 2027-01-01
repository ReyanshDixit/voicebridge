import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

from voicebridge.settings.schema import Settings
from voicebridge.ui.avatar_state import AvatarState, dot_style

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="AppKit loop tests run on macOS")


def _spawn_if_needed(test_name: str) -> bool:
    if os.environ.get("VB_APPKIT_CHILD") == "1":
        return False
    env = os.environ.copy()
    env["VB_APPKIT_CHILD"] = "1"
    env["COVERAGE_PROCESS_START"] = str(Path(__file__).resolve().parents[2] / "pyproject.toml")
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", f"{Path(__file__).resolve()}::{test_name}", "-q"],
        check=False,
        env=env,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    return True


def _require_appkit():
    pytest.importorskip("AppKit")
    from voicebridge.ui.macos_ui import appkit_available

    if not appkit_available():
        pytest.skip("AppKit is unavailable")


def _drive_avatar(avatar, steps, timeout: float = 8.0) -> None:
    from voicebridge.ui import macos_ui

    _appkit, foundation = macos_ui._load_appkit()
    state = {"index": 0, "error": None, "started": time.time()}

    def tick_(_self, _timer):
        if state["error"] is not None:
            avatar.stop()
            return
        if time.time() - state["started"] > timeout:
            state["error"] = TimeoutError("AppKit harness timed out")
            avatar.stop()
            return
        if state["index"] >= len(steps):
            avatar.stop()
            return
        try:
            finished = steps[state["index"]]()
        except Exception as exc:
            state["error"] = exc
            avatar.stop()
            return
        if finished is False:
            return
        state["index"] += 1
        if state["index"] >= len(steps):
            avatar.stop()

    driver_cls = type(f"VBLoopDriver{uuid.uuid4().hex}", (foundation.NSObject,), {"tick_": tick_})
    driver = driver_cls.alloc().init()
    timer = foundation.NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
        0.08,
        driver,
        "tick:",
        None,
        True,
    )
    macos_ui.track_timer(timer)
    try:
        avatar.run_forever(lambda: False)
    finally:
        timer.invalidate()
    if state["error"] is not None:
        raise state["error"]


def test_appkit_loop_animates_drags_menu_settings_and_quits(monkeypatch, tmp_path: Path) -> None:
    if _spawn_if_needed("test_appkit_loop_animates_drags_menu_settings_and_quits"):
        return
    _require_appkit()
    from voicebridge.config import load_settings, save_settings
    from voicebridge.ui.macos_ui import MacOSAvatar, build_settings_window

    monkeypatch.setattr("voicebridge.config.config_dir", lambda: tmp_path)
    save_settings(Settings(target_language="en", launch_at_login=False, source_languages=["en"]))

    events: dict[str, object] = {
        "toggle": 0,
        "settings": 0,
        "quit": 0,
        "moved": None,
        "ticks": [],
        "radii": [],
    }

    avatar = MacOSAvatar(
        on_toggle=lambda: events.__setitem__("toggle", int(events["toggle"]) + 1),
        on_settings=lambda: events.__setitem__("settings", int(events["settings"]) + 1),
        on_language=lambda _code: None,
        on_quit=lambda: events.__setitem__("quit", int(events["quit"]) + 1),
        favorites=["en", "hi"],
        x=80,
        y=80,
        on_move=lambda x, y: events.__setitem__("moved", (x, y)),
    )
    avatar.set_state(AvatarState.LISTENING)
    avatar.build()

    origin = {"x": 0.0, "y": 0.0}
    mouse = {"x": 120.0, "y": 140.0}
    avatar._screen_mouse = lambda: (mouse["x"], mouse["y"])

    def step_animate():
        events["ticks"].append(avatar._tick)
        radius, _color = dot_style(AvatarState.LISTENING, 0, avatar._tick)
        events["radii"].append(radius)
        return avatar._tick >= 4

    def step_check_animation():
        ticks = events["ticks"]
        radii = events["radii"]
        assert ticks[-1] > ticks[0]
        assert len(set(radii)) > 1
        return True

    def step_drag():
        panel = avatar._panel
        frame = panel.frame()
        origin["x"] = float(frame.origin.x)
        origin["y"] = float(frame.origin.y)
        mouse["x"] = 200.0
        mouse["y"] = 220.0
        avatar.begin_drag(None)
        mouse["x"] = 248.0
        mouse["y"] = 266.0
        avatar.continue_drag(None)
        avatar.end_drag(None)
        moved = panel.frame()
        assert abs(float(moved.origin.x) - (origin["x"] + 48.0)) < 1.0
        assert abs(float(moved.origin.y) - (origin["y"] + 46.0)) < 1.0
        assert events["moved"] == (int(origin["x"] + 48.0), int(origin["y"] + 46.0))
        return True

    def step_open_menu():
        avatar._toggle_menu()
        assert avatar._menu is not None
        return True

    def step_toggle_and_settings():
        menu = avatar._menu
        content = menu.contentView()
        titles = []
        toggle_button = None
        gear_button = None
        for view in content.subviews():
            title = ""
            if hasattr(view, "title"):
                title = str(view.title() or "")
            titles.append(title)
            if title in {"Turn On", "Turn Off"}:
                toggle_button = view
            if (
                gear_button is None
                and hasattr(view, "image")
                and view.image() is not None
                and title == ""
            ):
                gear_button = view
        assert "Turn Off" in titles
        assert toggle_button is not None
        toggle_button.performClick_(None)
        assert events["toggle"] == 1
        avatar._toggle_menu()
        content = avatar._menu.contentView()
        gear_button = None
        for view in content.subviews():
            title = str(view.title() or "") if hasattr(view, "title") else ""
            if hasattr(view, "image") and view.image() is not None and title == "":
                gear_button = view
                break
        assert gear_button is not None
        gear_button.performClick_(None)
        assert events["settings"] == 1
        return True

    def step_settings_roundtrip():
        window = build_settings_window()
        window.makeKeyAndOrderFront_(None)
        content = window.contentView()
        save_button = None
        target_popup = None
        for view in content.subviews():
            class_name = view.className()
            if class_name == "NSPopUpButton" and target_popup is None:
                target_popup = view
            if hasattr(view, "title") and str(view.title() or "") == "Save":
                save_button = view
        assert target_popup is not None
        assert save_button is not None
        hindi_title = None
        for index in range(int(target_popup.numberOfItems())):
            title = str(target_popup.itemTitleAtIndex_(index) or "")
            if title.startswith("hi "):
                hindi_title = title
                break
        assert hindi_title is not None
        target_popup.selectItemWithTitle_(hindi_title)
        save_button.performClick_(None)
        loaded = load_settings()
        assert loaded.target_language == "hi"
        return True

    def step_quit():
        avatar._handle_quit()
        assert events["quit"] == 1
        return True

    _drive_avatar(
        avatar,
        [
            step_animate,
            step_check_animation,
            step_drag,
            step_open_menu,
            step_toggle_and_settings,
            step_settings_roundtrip,
            step_quit,
        ],
    )
    assert avatar._timer is None


def test_settings_window_opens_after_loop_starts() -> None:
    if _spawn_if_needed("test_settings_window_opens_after_loop_starts"):
        return
    _require_appkit()
    from voicebridge.ui.macos_ui import MacOSAvatar, loop_is_running, show_macos_settings

    avatar = MacOSAvatar(
        on_toggle=lambda: None,
        on_settings=lambda: None,
        on_quit=lambda: None,
        favorites=["en"],
        x=60,
        y=60,
    )
    avatar.build()
    shown = {"window": None, "loop": False}

    def open_settings():
        shown["loop"] = loop_is_running()
        show_macos_settings()

    avatar.schedule(open_settings)

    def wait_for_settings():
        from voicebridge.ui import macos_ui

        app = macos_ui.ensure_application()
        for candidate in app.windows():
            if str(candidate.title() or "") == "VoiceBridge Settings" and candidate.isVisible():
                shown["window"] = candidate
                return True
        return False

    def check_settings():
        assert shown["loop"] is True
        window = shown["window"]
        assert window is not None
        assert window.isVisible()
        window.orderOut_(None)
        return True

    _drive_avatar(avatar, [wait_for_settings, check_settings])
    assert shown["window"] is not None


def test_permission_dialog_buttons_work_after_loop_starts() -> None:
    if _spawn_if_needed("test_permission_dialog_buttons_work_after_loop_starts"):
        return
    _require_appkit()
    from voicebridge.ui.macos_ui import MacOSAvatar, build_permission_window, loop_is_running

    opened: list[str] = []
    avatar = MacOSAvatar(
        on_toggle=lambda: None,
        on_settings=lambda: None,
        on_quit=lambda: None,
        favorites=["en"],
        x=60,
        y=60,
    )
    avatar.build()
    shown = {"window": None, "loop": False}

    def show_dialog():
        shown["loop"] = loop_is_running()
        window = build_permission_window()
        window.makeKeyAndOrderFront_(None)
        shown["window"] = window
        content = window.contentView()
        for view in content.subviews():
            if hasattr(view, "title") and str(view.title() or "") == "Open Settings":
                view.performClick_(None)
                break

    avatar.schedule(show_dialog)

    def wait_for_dialog():
        return shown["window"] is not None

    def check_dialog():
        assert shown["loop"] is True
        window = shown["window"]
        assert window is not None
        assert window.isVisible()
        return True

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(
        "voicebridge.ui.macos_ui.open_permission_pane",
        lambda name: opened.append(name) or True,
    )
    try:
        _drive_avatar(avatar, [wait_for_dialog, check_dialog])
    finally:
        monkeypatch.undo()
    assert opened


def test_live_partial_panel_and_preview_confirm() -> None:
    if _spawn_if_needed("test_live_partial_panel_and_preview_confirm"):
        return
    _require_appkit()
    from voicebridge.core.pipeline import PipelineResult
    from voicebridge.ui.live_preview import LivePreview
    from voicebridge.ui.macos_ui import LivePartialPanel, MacOSAvatar, confirm_macos_preview
    from voicebridge.ui.preview_window import confirm_preview

    avatar = MacOSAvatar(
        on_toggle=lambda: None,
        on_settings=lambda: None,
        on_quit=lambda: None,
        favorites=["en"],
        x=40,
        y=40,
    )
    avatar.build()
    panel = LivePartialPanel(language="en")
    preview = LivePreview(language="en")
    seen = {"partial": "", "preview": None}

    def show_partial():
        preview.start()
        preview.update("mera naam")
        panel.show("mera naam")
        seen["partial"] = "mera naam"
        return True

    def confirm():
        result = PipelineResult("namaste", "hi", "hello", "en", True)

        def accept_soon():
            from voicebridge.ui import macos_ui

            appkit, foundation = macos_ui._load_appkit()

            def click_(_self, timer):
                app = macos_ui.ensure_application()
                window = None
                for candidate in app.windows():
                    if str(candidate.title() or "") == "VoiceBridge Preview":
                        window = candidate
                        break
                if window is None:
                    return
                for view in window.contentView().subviews():
                    if hasattr(view, "title") and str(view.title() or "") == "Insert":
                        timer.invalidate()
                        view.performClick_(None)
                        return

            clicker = (
                type(
                    f"VBPreviewClick{uuid.uuid4().hex}",
                    (foundation.NSObject,),
                    {"click_": click_},
                )
                .alloc()
                .init()
            )
            timer = foundation.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
                0.15,
                clicker,
                "click:",
                None,
                True,
            )
            macos_ui.track_timer(timer)
            loop = foundation.NSRunLoop.currentRunLoop()
            loop.addTimer_forMode_(timer, foundation.NSDefaultRunLoopMode)
            loop.addTimer_forMode_(timer, "kCFRunLoopCommonModes")

        avatar.schedule(accept_soon)
        seen["preview"] = confirm_preview(result)
        return True

    def finish():
        preview.close()
        panel.close()
        assert seen["partial"] == "mera naam"
        assert seen["preview"] == "hello"
        return True

    _drive_avatar(avatar, [show_partial, confirm, finish])
    assert confirm_macos_preview is not None
