from voicebridge.focus.base import FocusTarget


def app_is_allowlisted(app_name: str, allowlist: list[str] | tuple[str, ...]) -> bool:
    needle = str(app_name or "").strip().lower()
    if not needle:
        return False
    for item in allowlist:
        candidate = str(item).strip().lower()
        if not candidate:
            continue
        if candidate == needle or candidate in needle or needle in candidate:
            return True
    return False


def classify_editable(
    role: str,
    *,
    editable_flag: bool = False,
    value_settable: bool = False,
    has_insertion_point: bool = False,
    has_selected_range: bool = False,
    allowlisted: bool = False,
    focused_element_present: bool = False,
) -> bool:
    normalized = (role or "").strip()
    editable_roles = {
        "AXTextField",
        "AXTextArea",
        "AXComboBox",
        "AXSearchField",
        "Edit",
        "EditControl",
        "Document",
        "DocumentControl",
        "Text",
        "TextControl",
    }
    if normalized in editable_roles:
        return True
    if editable_flag or value_settable:
        return True
    if has_insertion_point or has_selected_range:
        return True
    if allowlisted and focused_element_present:
        return True
    return bool(allowlisted)


def should_listen(enabled: bool, target: FocusTarget) -> bool:
    if not enabled:
        return False
    if target.secure:
        return False
    if target.editable:
        return True
    if target.allowlisted and (target.has_insertion_point or target.editable):
        return True
    return bool(target.allowlisted and target.app_name)


def should_inject(target: FocusTarget, original: FocusTarget | None = None) -> bool:
    if target.secure:
        return False
    if original is not None and not original.same_target(target):
        return False
    if target.editable or target.allowlisted:
        return True
    return original is None
