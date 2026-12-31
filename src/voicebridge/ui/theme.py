DARK = {
    "bg": "#1f2430",
    "fg": "#e8e8e8",
    "accent": "#4c8bf5",
    "muted": "#6f7794",
}
LIGHT = {
    "bg": "#f6f8fb",
    "fg": "#1a1d24",
    "accent": "#3b6fd4",
    "muted": "#6b7280",
}


def palette(theme: str) -> dict[str, str]:
    return DARK if theme == "dark" else LIGHT
