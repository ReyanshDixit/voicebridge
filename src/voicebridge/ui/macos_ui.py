import sys
import threading
from collections.abc import Callable
from typing import Any

from voicebridge.config import load_settings, save_settings
from voicebridge.languages import ARGOS_LANGUAGES, WHISPER_LANGUAGES, language_label
from voicebridge.logging_setup import get_logger
from voicebridge.platform.autostart import set_launch_at_login
from voicebridge.platform.permissions import macos_permission_report
from voicebridge.platform.settings_urls import open_permission_pane
from voicebridge.ui.avatar_state import AvatarState, dot_style

log = get_logger(__name__)

CORNER_RADIUS = 28.0
AVATAR_WIDTH = 168.0
AVATAR_HEIGHT = 92.0
MENU_WIDTH = 248.0
MENU_HEIGHT = 196.0
DOT_POSITIONS = ((28.0, 34.0), (46.0, 26.0), (64.0, 34.0), (36.0, 54.0), (54.0, 54.0))

_APPKIT: Any = None
_FOUNDATION: Any = None
_CLASSES: dict[str, Any] = {}
_RETAINED: list[Any] = []
_TIMERS: list[Any] = []
_STATUS_ITEMS: list[Any] = []
_WINDOWS: list[Any] = []
_LOOP_RUNNING = False
_HALT_TARGET: Any = None
_SHUTTING_DOWN = False
_SETTINGS_UI: dict[str, Any] = {}


def _retain(obj: Any) -> Any:
    _RETAINED.append(obj)
    return obj


def appkit_available() -> bool:
    if sys.platform != "darwin":
        return False
    try:
        _load_appkit()
    except Exception:
        return False
    return True


def _load_appkit() -> tuple[Any, Any]:
    global _APPKIT, _FOUNDATION
    if _APPKIT is None or _FOUNDATION is None:
        import AppKit
        import Foundation

        _APPKIT = AppKit
        _FOUNDATION = Foundation
    return _APPKIT, _FOUNDATION


def _rgb(value: str) -> tuple[float, float, float]:
    raw = value.lstrip("#")
    red = int(raw[0:2], 16) / 255.0
    green = int(raw[2:4], 16) / 255.0
    blue = int(raw[4:6], 16) / 255.0
    return red, green, blue


def _hex_color(value: str) -> Any:
    appkit, _foundation = _load_appkit()
    red, green, blue = _rgb(value)
    return appkit.NSColor.colorWithCalibratedRed_green_blue_alpha_(red, green, blue, 1.0)


def _cg_color(value: str) -> Any:
    red, green, blue = _rgb(value)
    try:
        from Quartz import CGColorCreateGenericRGB

        return CGColorCreateGenericRGB(red, green, blue, 1.0)
    except Exception:
        return _hex_color(value).CGColor()


def _business_font(size: float = 13.0) -> Any:
    appkit, _foundation = _load_appkit()
    return appkit.NSFont.systemFontOfSize_(size)


def _symbol_image(name: str, label: str) -> Any:
    appkit, _foundation = _load_appkit()
    image = appkit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(name, label)
    if image is None:
        image = appkit.NSImage.imageNamed_(name)
    return image


def _style_button(button: Any, title: str) -> None:
    appkit, _foundation = _load_appkit()
    button.setTitle_(title)
    button.setBordered_(False)
    button.setFont_(_business_font())
    button.setWantsLayer_(True)
    layer = button.layer()
    if layer is not None:
        layer.setCornerRadius_(CORNER_RADIUS)
        layer.setBackgroundColor_(_cg_color("#1f2937"))
    button.setContentTintColor_(appkit.NSColor.whiteColor())


def _make_panel(x: float, y: float, width: float, height: float) -> Any:
    appkit, foundation = _load_appkit()
    style = appkit.NSWindowStyleMaskBorderless | appkit.NSWindowStyleMaskNonactivatingPanel
    panel = appkit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
        foundation.NSMakeRect(x, y, width, height),
        style,
        appkit.NSBackingStoreBuffered,
        False,
    )
    panel.setLevel_(appkit.NSFloatingWindowLevel)
    panel.setOpaque_(False)
    panel.setBackgroundColor_(appkit.NSColor.clearColor())
    panel.setHasShadow_(True)
    panel.setHidesOnDeactivate_(False)
    panel.setMovableByWindowBackground_(True)
    panel.setCollectionBehavior_(
        appkit.NSWindowCollectionBehaviorCanJoinAllSpaces
        | appkit.NSWindowCollectionBehaviorFullScreenAuxiliary
    )
    effect = appkit.NSVisualEffectView.alloc().initWithFrame_(
        foundation.NSMakeRect(0, 0, width, height)
    )
    effect.setMaterial_(appkit.NSVisualEffectMaterialHUDWindow)
    effect.setBlendingMode_(appkit.NSVisualEffectBlendingModeBehindWindow)
    effect.setState_(appkit.NSVisualEffectStateActive)
    effect.setWantsLayer_(True)
    layer = effect.layer()
    if layer is not None:
        layer.setCornerRadius_(CORNER_RADIUS)
        layer.setMasksToBounds_(True)
    panel.setContentView_(effect)
    return track_window(panel)


def _ensure_classes() -> dict[str, Any]:
    if _CLASSES:
        return _CLASSES
    appkit, foundation = _load_appkit()
    ns_view: type[Any] = appkit.NSView
    ns_object: type[Any] = foundation.NSObject

    class DotView(ns_view):
        def initWithOwner_(self, owner):
            self = self.initWithFrame_(foundation.NSMakeRect(8, 10, 80, 72))
            if self is None:
                return None
            self.owner = owner
            self.setWantsLayer_(True)
            return self

        def isFlipped(self):
            return True

        def drawRect_(self, _rect):
            owner = getattr(self, "owner", None)
            if owner is None:
                return
            owner.draw_dots()

        def mouseDown_(self, event):
            owner = getattr(self, "owner", None)
            if owner is not None:
                owner.begin_drag(event)

        def mouseDragged_(self, event):
            owner = getattr(self, "owner", None)
            if owner is not None:
                owner.continue_drag(event)

        def mouseUp_(self, event):
            owner = getattr(self, "owner", None)
            if owner is not None:
                owner.end_drag(event)

    class ActionTarget(ns_object):
        def initWithCallback_(self, callback):
            self = self.init()
            if self is None:
                return None
            self.callback = callback
            return self

        def invoke_(self, _sender):
            callback = getattr(self, "callback", None)
            if callback is not None:
                callback()

        def tick_(self, _timer):
            callback = getattr(self, "callback", None)
            if callback is not None:
                callback()

        def halt_(self, _sender):
            halt_appkit_loop()

        def wake_(self, _timer):
            return

    _CLASSES["DotView"] = DotView
    _CLASSES["ActionTarget"] = ActionTarget
    return _CLASSES


def loop_is_running() -> bool:
    return _LOOP_RUNNING


def track_timer(timer: Any) -> Any:
    if timer is not None:
        _TIMERS.append(timer)
    return timer


def track_window(window: Any) -> Any:
    if window is not None:
        _WINDOWS.append(window)
    return window


def _native_array_items(items: Any) -> list[Any]:
    if items is None:
        return []
    count = getattr(items, "count", None)
    item_at = getattr(items, "objectAtIndex_", None)
    if callable(count) and callable(item_at):
        return [item_at(index) for index in range(int(count()))]
    return list(items)


def shutdown_appkit() -> None:
    global _SHUTTING_DOWN, _LOOP_RUNNING
    if _SHUTTING_DOWN or not appkit_available():
        return
    _appkit, foundation = _load_appkit()
    if not foundation.NSThread.isMainThread():
        request_appkit_halt()
        return
    _SHUTTING_DOWN = True
    for timer in list(_TIMERS):
        try:
            timer.invalidate()
        except Exception:
            continue
    _TIMERS.clear()
    appkit, _foundation = _load_appkit()
    app = appkit.NSApplication.sharedApplication()
    for window in _native_array_items(app.windows()):
        try:
            window.orderOut_(None)
        except Exception:
            continue
    status_bar = appkit.NSStatusBar.systemStatusBar()
    for item in list(_STATUS_ITEMS):
        try:
            status_bar.removeStatusItem_(item)
        except Exception:
            continue
    _STATUS_ITEMS.clear()
    _SHUTTING_DOWN = False


def finalize_appkit() -> None:
    if not appkit_available():
        return
    _appkit, foundation = _load_appkit()
    if not foundation.NSThread.isMainThread():
        return
    app = _appkit.NSApplication.sharedApplication()
    for window in _native_array_items(app.windows()):
        try:
            content = window.contentView()
            if content is None:
                continue
            for view in _native_array_items(content.subviews()):
                if hasattr(view, "setTarget_"):
                    view.setTarget_(None)
        except Exception:
            continue
    _TIMERS.clear()
    _WINDOWS.clear()
    _STATUS_ITEMS.clear()


def halt_appkit_loop() -> None:
    global _LOOP_RUNNING, _HALT_TARGET
    appkit, foundation = _load_appkit()
    app = appkit.NSApplication.sharedApplication()
    _LOOP_RUNNING = False
    app.stop_(None)
    event = appkit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(  # noqa: E501
        appkit.NSEventTypeApplicationDefined,
        (0.0, 0.0),
        0,
        0.0,
        0,
        None,
        0,
        0,
        0,
    )
    if event is not None:
        app.postEvent_atStart_(event, True)


def request_appkit_halt() -> None:
    global _HALT_TARGET
    if not appkit_available():
        return
    _appkit, foundation = _load_appkit()
    if foundation.NSThread.isMainThread() and _LOOP_RUNNING:
        halt_appkit_loop()
        return
    classes = _ensure_classes()
    if _HALT_TARGET is None:
        _HALT_TARGET = _retain(classes["ActionTarget"].alloc().init())
    _HALT_TARGET.performSelectorOnMainThread_withObject_waitUntilDone_("halt:", None, False)


def ensure_application() -> Any:
    appkit, _foundation = _load_appkit()
    app = appkit.NSApplication.sharedApplication()
    app.setActivationPolicy_(appkit.NSApplicationActivationPolicyAccessory)
    return app


def call_on_main(callback: Callable[[], None]) -> None:
    _appkit, foundation = _load_appkit()
    if foundation.NSThread.isMainThread():
        callback()
        return
    foundation.NSOperationQueue.mainQueue().addOperationWithBlock_(callback)


class MacOSAvatar:
    def __init__(
        self,
        on_toggle: Callable[[], None],
        on_settings: Callable[[], None],
        on_language: Callable[[str], None] | None = None,
        on_quit: Callable[[], None] | None = None,
        favorites: list[str] | None = None,
        x: int | None = None,
        y: int | None = None,
        on_move: Callable[[int, int], None] | None = None,
    ) -> None:
        self.on_toggle = on_toggle
        self.on_settings = on_settings
        self.on_language = on_language
        self.on_quit = on_quit
        self.favorites = list(favorites or ["en", "hi"])
        self._x = 48 if x is None else x
        self._y = 48 if y is None else y
        self.on_move = on_move
        self._state = AvatarState.OFF
        self._partial = ""
        self._tick = 0
        self._enabled = False
        self._panel: Any = None
        self._menu: Any = None
        self._dot_view: Any = None
        self._partial_field: Any = None
        self._timer: Any = None
        self._targets: list[Any] = []
        self._should_stop: Callable[[], bool] | None = None
        self._drag = {
            "mx": 0.0,
            "my": 0.0,
            "ox": 0.0,
            "oy": 0.0,
            "moved": False,
        }
        self._queue: list[Callable[[], None]] = []
        self._queue_lock = threading.Lock()
        self._status_item: Any = None
        self._status_toggle_item: Any = None
        self._status_targets: list[Any] = []

    def build(self) -> Any:
        ensure_application()
        classes = _ensure_classes()
        appkit, foundation = _load_appkit()
        panel = _make_panel(float(self._x), float(self._y), AVATAR_WIDTH, AVATAR_HEIGHT)
        content = panel.contentView()
        dot_view = classes["DotView"].alloc().initWithOwner_(self)
        content.addSubview_(dot_view)
        field = appkit.NSTextField.alloc().initWithFrame_(foundation.NSMakeRect(88, 16, 72, 60))
        field.setBezeled_(False)
        field.setDrawsBackground_(False)
        field.setEditable_(False)
        field.setSelectable_(False)
        field.setFont_(_business_font(11.0))
        field.setTextColor_(appkit.NSColor.whiteColor())
        field.setStringValue_("")
        content.addSubview_(field)
        panel.orderFrontRegardless()
        self._panel = panel
        self._dot_view = dot_view
        self._partial_field = field
        self._install_status_item()
        return panel

    def build_menu(self) -> Any:
        self._open_menu()
        return self._menu

    def run_forever(self, should_stop: Callable[[], bool] | None = None) -> None:
        from voicebridge.ui.dispatch import set_ui_loop_active

        appkit, foundation = _load_appkit()
        self._should_stop = should_stop
        if self._panel is None:
            self.build()
        if _SETTINGS_UI.get("window") is None:
            _retain(build_settings_window())
        app = ensure_application()
        classes = _ensure_classes()
        target = classes["ActionTarget"].alloc().initWithCallback_(self._on_tick)
        self._targets.append(target)
        timer = foundation.NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            0.05,
            target,
            "tick:",
            None,
            True,
        )
        self._timer = track_timer(timer)
        set_ui_loop_active(True)
        global _LOOP_RUNNING
        _LOOP_RUNNING = True
        try:
            app.run()
        finally:
            _LOOP_RUNNING = False
            set_ui_loop_active(False)
            if timer is not None:
                timer.invalidate()
            self._timer = None
            shutdown_appkit()
            finalize_appkit()

    def stop(self) -> None:
        def _cleanup() -> None:
            timer = self._timer
            if timer is not None:
                timer.invalidate()
                self._timer = None
            self._close_menu()
            panel = self._panel
            if panel is not None:
                panel.orderOut_(None)
            self._remove_status_item()

        if not appkit_available():
            return
        _appkit, foundation = _load_appkit()
        if foundation.NSThread.isMainThread():
            running = _LOOP_RUNNING
            _cleanup()
            if running:
                halt_appkit_loop()
            return
        call_on_main(_cleanup)
        request_appkit_halt()

    def set_state(self, state: AvatarState) -> None:
        self._state = state
        self._enabled = state is not AvatarState.OFF
        self._sync_status_item()
        self._refresh_view()

    def set_partial(self, text: str) -> None:
        self._partial = text
        self._refresh_view()

    def set_favorites(self, favorites: list[str]) -> None:
        self.favorites = list(favorites)

    def request_menu(self) -> None:
        self.schedule(self._open_menu)

    def schedule(self, callback: Callable[[], None]) -> None:
        with self._queue_lock:
            self._queue.append(callback)
        if appkit_available() and _LOOP_RUNNING:
            call_on_main(self._drain_queue)

    def draw_dots(self) -> None:
        appkit, foundation = _load_appkit()
        for index, (cx, cy) in enumerate(DOT_POSITIONS):
            radius, color = dot_style(self._state, index, self._tick)
            rect = foundation.NSMakeRect(cx - radius, cy - radius, radius * 2, radius * 2)
            path = appkit.NSBezierPath.bezierPathWithOvalInRect_(rect)
            _hex_color(color).setFill()
            path.fill()

    def _screen_mouse(self) -> tuple[float, float]:
        appkit, _foundation = _load_appkit()
        location = appkit.NSEvent.mouseLocation()
        return float(location.x), float(location.y)

    def begin_drag(self, event: Any) -> None:
        panel = self._panel
        origin_x = float(self._x)
        origin_y = float(self._y)
        if panel is not None:
            frame = panel.frame()
            origin_x = float(frame.origin.x)
            origin_y = float(frame.origin.y)
        mouse_x, mouse_y = self._screen_mouse()
        self._drag = {
            "mx": mouse_x,
            "my": mouse_y,
            "ox": origin_x,
            "oy": origin_y,
            "moved": False,
        }

    def continue_drag(self, event: Any) -> None:
        panel = self._panel
        if panel is None:
            return
        mouse_x, mouse_y = self._screen_mouse()
        dx = mouse_x - float(self._drag["mx"])
        dy = mouse_y - float(self._drag["my"])
        if abs(dx) > 2 or abs(dy) > 2:
            self._drag["moved"] = True
        origin_x = float(self._drag["ox"]) + dx
        origin_y = float(self._drag["oy"]) + dy
        panel.setFrameOrigin_((origin_x, origin_y))
        self._x = int(origin_x)
        self._y = int(origin_y)

    def end_drag(self, _event: Any) -> None:
        if self._drag.get("moved"):
            if self.on_move is not None:
                self.on_move(self._x, self._y)
            return
        self._toggle_menu()

    def _refresh_view(self) -> None:
        def _apply() -> None:
            view = self._dot_view
            if view is not None:
                view.setNeedsDisplay_(True)
            field = self._partial_field
            if field is not None:
                field.setStringValue_(self._partial)

        if self._dot_view is not None and appkit_available():
            call_on_main(_apply)

    def _drain_queue(self) -> None:
        while True:
            with self._queue_lock:
                if not self._queue:
                    return
                callback = self._queue.pop(0)
            try:
                callback()
            except Exception as exc:
                log.warning("macos_ui_callback_failed", error=str(exc))

    def _on_tick(self) -> None:
        stop_cb = self._should_stop
        if stop_cb is not None and stop_cb():
            self.stop()
            return
        self._drain_queue()
        self._tick += 1
        self._refresh_view()

    def _toggle_menu(self) -> None:
        if self._menu is not None:
            self._close_menu()
            return
        self._open_menu()

    def _open_menu(self) -> None:
        appkit, foundation = _load_appkit()
        classes = _ensure_classes()
        panel = self._panel
        origin_x = float(self._x)
        origin_y = float(self._y) + AVATAR_HEIGHT + 8
        if panel is not None:
            frame = panel.frame()
            origin_x = float(frame.origin.x)
            origin_y = float(frame.origin.y) + AVATAR_HEIGHT + 8
        menu = _make_panel(origin_x, origin_y, MENU_WIDTH, MENU_HEIGHT)
        content = menu.contentView()
        toggle_title = "Turn Off" if self._enabled else "Turn On"
        self._add_menu_button(content, classes, toggle_title, 12, 148, 224, 36, self._handle_toggle)
        gear = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(12, 100, 44, 36))
        _style_button(gear, "")
        gear.setImage_(_symbol_image("gearshape", "Settings"))
        gear_target = classes["ActionTarget"].alloc().initWithCallback_(self._handle_settings)
        self._targets.append(gear_target)
        gear.setTarget_(gear_target)
        gear.setAction_("invoke:")
        content.addSubview_(gear)
        power = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(64, 100, 44, 36))
        _style_button(power, "")
        power.setImage_(_symbol_image("power", "Quit"))
        power_target = classes["ActionTarget"].alloc().initWithCallback_(self._handle_quit)
        self._targets.append(power_target)
        power.setTarget_(power_target)
        power.setAction_("invoke:")
        content.addSubview_(power)
        settings_label = appkit.NSTextField.alloc().initWithFrame_(
            foundation.NSMakeRect(116, 106, 116, 24)
        )
        settings_label.setBezeled_(False)
        settings_label.setDrawsBackground_(False)
        settings_label.setEditable_(False)
        settings_label.setFont_(_business_font())
        settings_label.setTextColor_(appkit.NSColor.whiteColor())
        settings_label.setStringValue_("Settings")
        content.addSubview_(settings_label)
        x = 12.0
        for code in self.favorites[:5]:
            self._add_menu_button(
                content,
                classes,
                code.upper(),
                x,
                52,
                40,
                32,
                self._language_command(code),
            )
            x += 44
        self._add_menu_button(content, classes, "Quit", 12, 12, 224, 32, self._handle_quit)
        menu.orderFrontRegardless()
        self._menu = menu

    def _add_menu_button(
        self,
        content: Any,
        classes: dict[str, Any],
        title: str,
        x: float,
        y: float,
        width: float,
        height: float,
        callback: Callable[[], None],
    ) -> None:
        appkit, foundation = _load_appkit()
        button = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(x, y, width, height))
        _style_button(button, title)
        target = classes["ActionTarget"].alloc().initWithCallback_(callback)
        self._targets.append(target)
        button.setTarget_(target)
        button.setAction_("invoke:")
        content.addSubview_(button)

    def _close_menu(self) -> None:
        menu = self._menu
        self._menu = None
        if menu is not None:
            menu.orderOut_(None)

    def _handle_toggle(self) -> None:
        self._close_menu()
        self.on_toggle()

    def _handle_settings(self) -> None:
        self._close_menu()
        self.on_settings()

    def _language_command(self, code: str) -> Callable[[], None]:
        def _choose() -> None:
            self._handle_language(code)

        return _choose

    def _handle_language(self, code: str) -> None:
        self._close_menu()
        if self.on_language is not None:
            self.on_language(code)

    def _handle_quit(self) -> None:
        self._close_menu()
        if self.on_quit is not None:
            self.on_quit()

    def _install_status_item(self) -> None:
        if self._status_item is not None:
            return
        appkit, _foundation = _load_appkit()
        classes = _ensure_classes()
        item = appkit.NSStatusBar.systemStatusBar().statusItemWithLength_(
            appkit.NSVariableStatusItemLength
        )
        button = item.button()
        if button is not None:
            button.setTitle_("VB")
            button.setFont_(_business_font(12.0))
        menu = appkit.NSMenu.alloc().init()
        toggle = appkit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Turn On",
            "invoke:",
            "",
        )
        settings = appkit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Settings",
            "invoke:",
            "",
        )
        quit_item = appkit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Quit",
            "invoke:",
            "",
        )
        toggle_target = classes["ActionTarget"].alloc().initWithCallback_(self.on_toggle)
        settings_target = classes["ActionTarget"].alloc().initWithCallback_(self.on_settings)
        quit_target = classes["ActionTarget"].alloc().initWithCallback_(self._handle_quit)
        self._status_targets.extend([toggle_target, settings_target, quit_target])
        toggle.setTarget_(toggle_target)
        settings.setTarget_(settings_target)
        quit_item.setTarget_(quit_target)
        menu.addItem_(toggle)
        menu.addItem_(settings)
        menu.addItem_(appkit.NSMenuItem.separatorItem())
        menu.addItem_(quit_item)
        item.setMenu_(menu)
        self._status_item = _retain(item)
        _STATUS_ITEMS.append(item)
        self._status_toggle_item = toggle

    def _remove_status_item(self) -> None:
        item = self._status_item
        self._status_item = None
        if item is None:
            return
        appkit, _foundation = _load_appkit()
        appkit.NSStatusBar.systemStatusBar().removeStatusItem_(item)
        if item in _STATUS_ITEMS:
            _STATUS_ITEMS.remove(item)

    def _sync_status_item(self) -> None:
        toggle = getattr(self, "_status_toggle_item", None)
        if toggle is not None:
            toggle.setTitle_("Turn Off" if self._enabled else "Turn On")


def _popup(items: list[str], selected: str, frame: Any) -> Any:
    appkit, _foundation = _load_appkit()
    popup = appkit.NSPopUpButton.alloc().initWithFrame_pullsDown_(frame, False)
    popup.setFont_(_business_font())
    popup.removeAllItems()
    for item in items:
        popup.addItemWithTitle_(item)
    if selected in items:
        popup.selectItemWithTitle_(selected)
    return popup


def _glass_window(x: float, y: float, width: float, height: float, title: str) -> tuple[Any, Any]:
    appkit, foundation = _load_appkit()
    window = appkit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        foundation.NSMakeRect(x, y, width, height),
        appkit.NSWindowStyleMaskTitled
        | appkit.NSWindowStyleMaskClosable
        | appkit.NSWindowStyleMaskFullSizeContentView,
        appkit.NSBackingStoreBuffered,
        False,
    )
    window.setTitle_(title)
    window.setTitlebarAppearsTransparent_(True)
    window.setLevel_(appkit.NSFloatingWindowLevel)
    window.setOpaque_(False)
    window.setBackgroundColor_(appkit.NSColor.clearColor())
    window.setMovableByWindowBackground_(True)
    effect = appkit.NSVisualEffectView.alloc().initWithFrame_(
        foundation.NSMakeRect(0, 0, width, height)
    )
    effect.setMaterial_(appkit.NSVisualEffectMaterialHUDWindow)
    effect.setBlendingMode_(appkit.NSVisualEffectBlendingModeBehindWindow)
    effect.setState_(appkit.NSVisualEffectStateActive)
    effect.setWantsLayer_(True)
    layer = effect.layer()
    if layer is not None:
        layer.setCornerRadius_(CORNER_RADIUS)
        layer.setMasksToBounds_(True)
    window.setContentView_(effect)
    return track_window(window), effect


def build_settings_window() -> Any:
    appkit, foundation = _load_appkit()
    ensure_application()
    settings = load_settings()
    window, content = _glass_window(120, 120, 520, 640, "VoiceBridge Settings")

    def add_label(text: str, y: float) -> None:
        label = appkit.NSTextField.alloc().initWithFrame_(foundation.NSMakeRect(24, y, 472, 22))
        label.setBezeled_(False)
        label.setDrawsBackground_(False)
        label.setEditable_(False)
        label.setFont_(_business_font())
        label.setTextColor_(appkit.NSColor.whiteColor())
        label.setStringValue_(text)
        content.addSubview_(label)

    add_label("Target language", 592)
    target_items = [f"{item.code}  {language_label(item.code)}" for item in ARGOS_LANGUAGES]
    selected_target = f"{settings.target_language}  {language_label(settings.target_language)}"
    target_popup = _popup(
        target_items,
        selected_target,
        foundation.NSMakeRect(24, 560, 472, 28),
    )
    content.addSubview_(target_popup)

    add_label("Source languages", 524)
    source_view = appkit.NSScrollView.alloc().initWithFrame_(
        foundation.NSMakeRect(24, 300, 472, 216)
    )
    source_view.setHasVerticalScroller_(True)
    document = appkit.NSView.alloc().initWithFrame_(
        foundation.NSMakeRect(0, 0, 452, max(216, 28 * len(WHISPER_LANGUAGES)))
    )
    selected_sources = set(settings.source_languages)
    source_buttons: list[Any] = []
    y = float(max(216, 28 * len(WHISPER_LANGUAGES)) - 28)
    for item in WHISPER_LANGUAGES:
        button = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(8, y, 430, 24))
        button.setButtonType_(appkit.NSButtonTypeSwitch)
        button.setTitle_(f"{item.code}  {language_label(item.code)}")
        button.setFont_(_business_font(12.0))
        button.setBordered_(False)
        button.setState_(
            appkit.NSControlStateValueOn
            if item.code in selected_sources
            else appkit.NSControlStateValueOff
        )
        document.addSubview_(button)
        source_buttons.append(button)
        y -= 28
    source_view.setDocumentView_(document)
    content.addSubview_(source_view)

    auto = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(24, 264, 472, 24))
    auto.setButtonType_(appkit.NSButtonTypeSwitch)
    auto.setTitle_("Auto-detect source language")
    auto.setFont_(_business_font())
    auto.setState_(
        appkit.NSControlStateValueOn
        if settings.source_language_override is None
        else appkit.NSControlStateValueOff
    )
    content.addSubview_(auto)

    add_label("Speech model", 228)
    model_items = ["tinyasr  TinyASR", "whisper  Whisper"]
    selected_model = "whisper  Whisper" if settings.asr_backend == "whisper" else "tinyasr  TinyASR"
    model_popup = _popup(model_items, selected_model, foundation.NSMakeRect(24, 196, 472, 28))
    content.addSubview_(model_popup)

    login = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(24, 156, 472, 24))
    login.setButtonType_(appkit.NSButtonTypeSwitch)
    login.setTitle_("Launch at login")
    login.setFont_(_business_font())
    login.setState_(
        appkit.NSControlStateValueOn if settings.launch_at_login else appkit.NSControlStateValueOff
    )
    content.addSubview_(login)

    classes = _ensure_classes()

    def save() -> None:
        current = load_settings()
        target_title = str(target_popup.titleOfSelectedItem() or "en")
        current.target_language = target_title.split()[0]
        chosen: list[str] = []
        for button, item in zip(source_buttons, WHISPER_LANGUAGES, strict=True):
            if int(button.state()) == int(appkit.NSControlStateValueOn):
                chosen.append(item.code)
        current.source_languages = chosen
        if int(auto.state()) == int(appkit.NSControlStateValueOn):
            current.source_language_override = None
        elif chosen:
            current.source_language_override = chosen[0]
        else:
            current.source_language_override = None
        model_title = str(model_popup.titleOfSelectedItem() or "tinyasr")
        current.asr_backend = model_title.split()[0]
        current.launch_at_login = int(login.state()) == int(appkit.NSControlStateValueOn)
        save_settings(current)
        set_launch_at_login(current.launch_at_login)
        window.orderOut_(None)

    save_button = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(24, 24, 160, 40))
    _style_button(save_button, "Save")
    save_target = _retain(classes["ActionTarget"].alloc().initWithCallback_(save))
    save_button.setTarget_(save_target)
    save_button.setAction_("invoke:")
    content.addSubview_(save_button)
    _SETTINGS_UI["window"] = window
    _SETTINGS_UI["target_popup"] = target_popup
    _SETTINGS_UI["source_buttons"] = source_buttons
    _SETTINGS_UI["auto"] = auto
    _SETTINGS_UI["model_popup"] = model_popup
    _SETTINGS_UI["login"] = login
    return window


def sync_settings_window() -> None:
    window = _SETTINGS_UI.get("window")
    if window is None:
        return
    appkit, _foundation = _load_appkit()
    settings = load_settings()
    target_popup = _SETTINGS_UI["target_popup"]
    selected_target = f"{settings.target_language}  {language_label(settings.target_language)}"
    target_popup.selectItemWithTitle_(selected_target)
    selected_sources = set(settings.source_languages)
    for button, item in zip(_SETTINGS_UI["source_buttons"], WHISPER_LANGUAGES, strict=True):
        button.setState_(
            appkit.NSControlStateValueOn
            if item.code in selected_sources
            else appkit.NSControlStateValueOff
        )
    auto = _SETTINGS_UI["auto"]
    auto.setState_(
        appkit.NSControlStateValueOn
        if settings.source_language_override is None
        else appkit.NSControlStateValueOff
    )
    model_popup = _SETTINGS_UI["model_popup"]
    selected_model = "whisper  Whisper" if settings.asr_backend == "whisper" else "tinyasr  TinyASR"
    model_popup.selectItemWithTitle_(selected_model)
    login = _SETTINGS_UI["login"]
    login.setState_(
        appkit.NSControlStateValueOn if settings.launch_at_login else appkit.NSControlStateValueOff
    )


def show_macos_settings() -> None:
    window = _SETTINGS_UI.get("window")
    if window is None:
        window = _retain(build_settings_window())
    else:
        sync_settings_window()
    window.makeKeyAndOrderFront_(None)
    app = ensure_application()
    app.activateIgnoringOtherApps_(True)
    if not app.isRunning() and not _LOOP_RUNNING:
        app.run()


def build_permission_window() -> Any:
    appkit, foundation = _load_appkit()
    ensure_application()
    window = appkit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        foundation.NSMakeRect(160, 160, 520, 360),
        appkit.NSWindowStyleMaskTitled | appkit.NSWindowStyleMaskClosable,
        appkit.NSBackingStoreBuffered,
        False,
    )
    window.setTitle_("VoiceBridge Permissions")
    track_window(window)
    content = appkit.NSView.alloc().initWithFrame_(foundation.NSMakeRect(0, 0, 520, 360))
    window.setContentView_(content)
    intro = appkit.NSTextField.alloc().initWithFrame_(foundation.NSMakeRect(24, 308, 472, 36))
    intro.setBezeled_(False)
    intro.setDrawsBackground_(False)
    intro.setEditable_(False)
    intro.setFont_(_business_font())
    intro.setStringValue_("Grant these permissions so VoiceBridge can listen and type.")
    content.addSubview_(intro)
    classes = _ensure_classes()
    y = 248.0
    targets: list[Any] = []
    for status in macos_permission_report():
        label = appkit.NSTextField.alloc().initWithFrame_(foundation.NSMakeRect(24, y, 280, 24))
        label.setBezeled_(False)
        label.setDrawsBackground_(False)
        label.setEditable_(False)
        label.setFont_(_business_font())
        if status.state == "unknown":
            state = "Unknown"
        elif status.granted:
            state = "Granted"
        else:
            state = "Needed"
        label.setStringValue_(f"{status.name}: {state}")
        content.addSubview_(label)
        button = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(320, y - 6, 176, 36))
        _style_button(button, "Open Settings")
        target = _retain(
            classes["ActionTarget"]
            .alloc()
            .initWithCallback_(lambda name=status.name: open_permission_pane(name))
        )
        targets.append(target)
        button.setTarget_(target)
        button.setAction_("invoke:")
        content.addSubview_(button)
        y -= 56
    return window


def show_permission_onboarding() -> None:
    window = _retain(build_permission_window())
    window.makeKeyAndOrderFront_(None)
    app = ensure_application()
    app.activateIgnoringOtherApps_(True)


class LivePartialPanel:
    def __init__(self, language: str = "en") -> None:
        self.language = language
        self._panel: Any = None
        self._field: Any = None

    def show(self, text: str) -> None:
        appkit, foundation = _load_appkit()
        ensure_application()
        if self._panel is None:
            panel = _make_panel(240, 160, 320, 88)
            field = appkit.NSTextField.alloc().initWithFrame_(
                foundation.NSMakeRect(16, 16, 288, 56)
            )
            field.setBezeled_(False)
            field.setDrawsBackground_(False)
            field.setEditable_(False)
            field.setSelectable_(False)
            field.setFont_(_business_font(13.0))
            field.setTextColor_(appkit.NSColor.whiteColor())
            panel.contentView().addSubview_(field)
            panel.orderFrontRegardless()
            self._panel = panel
            self._field = field
        if self._field is not None:
            self._field.setStringValue_(text or "Listening...")
        if self._panel is not None:
            self._panel.orderFrontRegardless()

    def close(self) -> None:
        panel = self._panel
        self._panel = None
        self._field = None
        if panel is not None:
            panel.orderOut_(None)


def confirm_macos_preview(result: Any) -> str | None:
    appkit, foundation = _load_appkit()
    ensure_application()
    classes = _ensure_classes()
    window, content = _glass_window(180, 180, 520, 360, "VoiceBridge Preview")
    source = appkit.NSTextField.alloc().initWithFrame_(foundation.NSMakeRect(24, 250, 472, 72))
    source.setBezeled_(False)
    source.setDrawsBackground_(False)
    source.setEditable_(False)
    source.setFont_(_business_font())
    source.setTextColor_(appkit.NSColor.whiteColor())
    source.setStringValue_(str(getattr(result, "source_text", "") or ""))
    content.addSubview_(source)
    target = appkit.NSTextField.alloc().initWithFrame_(foundation.NSMakeRect(24, 120, 472, 112))
    target.setBezeled_(False)
    target.setDrawsBackground_(False)
    target.setEditable_(True)
    target.setFont_(_business_font())
    target.setTextColor_(appkit.NSColor.whiteColor())
    target.setStringValue_(str(getattr(result, "translated_text", "") or ""))
    content.addSubview_(target)
    outcome: dict[str, str | None] = {"value": None}
    finished = {"value": False}

    def accept() -> None:
        outcome["value"] = str(target.stringValue() or "").strip()
        finished["value"] = True
        window.orderOut_(None)

    def cancel() -> None:
        outcome["value"] = None
        finished["value"] = True
        window.orderOut_(None)

    insert = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(336, 24, 160, 40))
    _style_button(insert, "Insert")
    insert_target = _retain(classes["ActionTarget"].alloc().initWithCallback_(accept))
    insert.setTarget_(insert_target)
    insert.setAction_("invoke:")
    content.addSubview_(insert)
    cancel_button = appkit.NSButton.alloc().initWithFrame_(foundation.NSMakeRect(160, 24, 160, 40))
    _style_button(cancel_button, "Cancel")
    cancel_target = _retain(classes["ActionTarget"].alloc().initWithCallback_(cancel))
    cancel_button.setTarget_(cancel_target)
    cancel_button.setAction_("invoke:")
    content.addSubview_(cancel_button)
    window.makeKeyAndOrderFront_(None)
    app = ensure_application()
    app.activateIgnoringOtherApps_(True)

    def pump() -> None:
        event = app.nextEventMatchingMask_untilDate_inMode_dequeue_(
            appkit.NSEventMaskAny,
            foundation.NSDate.dateWithTimeIntervalSinceNow_(0.05),
            appkit.NSDefaultRunLoopMode,
            True,
        )
        if event is not None:
            app.sendEvent_(event)
        app.updateWindows()
        if not bool(window.isVisible()):
            finished["value"] = True

    while not finished["value"]:
        pump()
    return outcome["value"]


def construct_ui() -> dict[str, Any]:
    avatar = MacOSAvatar(
        on_toggle=lambda: None,
        on_settings=lambda: None,
        on_language=lambda _code: None,
        on_quit=lambda: None,
        favorites=["en", "hi", "es"],
        x=40,
        y=40,
    )
    panel = avatar.build()
    menu = avatar.build_menu()
    settings = build_settings_window()
    permissions = build_permission_window()
    return {
        "application": ensure_application(),
        "avatar": avatar,
        "panel": panel,
        "menu": menu,
        "settings": settings,
        "permissions": permissions,
    }
