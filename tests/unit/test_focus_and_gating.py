from types import SimpleNamespace

from voicebridge.focus.base import FocusTarget
from voicebridge.focus.gating import classify_editable, should_inject, should_listen
from voicebridge.focus.macos import inspect_ax_element
from voicebridge.focus.static import StaticFocusDetector
from voicebridge.focus.windows import inspect_uia_element


def _ax_copy_factory(values: dict):
    def copy_attr(element, attribute, _unused):
        if attribute not in values:
            return (1, None)
        return (0, values[attribute])

    return copy_attr


def test_macos_text_area_is_editable() -> None:
    target = inspect_ax_element(
        object(),
        _ax_copy_factory(
            {
                "AXRole": "AXTextArea",
                "AXSubrole": "",
                "AXIdentifier": "chat-input",
                "AXEditable": True,
                "AXSelectedTextRange": (0, 0),
            }
        ),
        ax_settable=lambda *_: (0, True),
        app_name="Notes",
        allowlist=[],
    )
    assert target.editable is True
    assert target.secure is False
    assert target.has_insertion_point is True
    assert should_listen(True, target) is True


def test_macos_secure_field_is_blocked() -> None:
    target = inspect_ax_element(
        object(),
        _ax_copy_factory(
            {
                "AXRole": "AXTextField",
                "AXSubrole": "AXSecureTextField",
                "AXIdentifier": "password",
            }
        ),
        app_name="Safari",
    )
    assert target.secure is True
    assert target.editable is False
    assert should_listen(True, target) is False
    assert should_inject(target) is False


def test_macos_telegram_allowlist_heuristic() -> None:
    target = inspect_ax_element(
        object(),
        _ax_copy_factory(
            {
                "AXRole": "AXGroup",
                "AXSelectedTextRange": (1, 0),
            }
        ),
        app_name="Telegram",
        allowlist=["Telegram"],
    )
    assert target.allowlisted is True
    assert target.editable is True
    assert should_listen(True, target) is True


def test_windows_edit_control_is_editable() -> None:
    element = SimpleNamespace(
        ControlTypeName="EditControl",
        Name="Message",
        AutomationId="chat",
        IsPassword=False,
        GetValuePattern=lambda: SimpleNamespace(IsReadOnly=False),
    )
    target = inspect_uia_element(element, app_name="Telegram", allowlist=["Telegram"])
    assert target.editable is True
    assert should_listen(True, target) is True


def test_windows_password_is_blocked() -> None:
    element = SimpleNamespace(
        ControlTypeName="EditControl",
        Name="Password",
        AutomationId="pwd",
        IsPassword=True,
        GetValuePattern=lambda: SimpleNamespace(IsReadOnly=False),
    )
    target = inspect_uia_element(element, app_name="Login")
    assert target.secure is True
    assert should_listen(True, target) is False


def test_gating_matrix() -> None:
    editable = FocusTarget(editable=True, app_name="Notes", element_id="box")
    unfocused = FocusTarget(editable=False, app_name="Notes")
    secure = FocusTarget(editable=False, secure=True, app_name="Notes")
    assert should_listen(False, editable) is False
    assert should_listen(True, editable) is True
    assert should_listen(True, unfocused) is False
    assert should_listen(True, secure) is False
    assert should_listen(False, secure) is False


def test_classify_editable_roles() -> None:
    assert classify_editable("AXSearchField") is True
    assert classify_editable("AXComboBox") is True
    assert classify_editable("DocumentControl") is True
    assert classify_editable("AXButton") is False
    assert classify_editable("AXGroup", allowlisted=True, focused_element_present=True) is True


def test_static_detector_roundtrip() -> None:
    detector = StaticFocusDetector(FocusTarget(editable=True, app_name="Telegram"))
    assert detector.snapshot().app_name == "Telegram"
    detector.set_target(FocusTarget(editable=False))
    assert detector.snapshot().editable is False
