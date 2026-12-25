"""FreeDesktop .desktop entry parser and category mapper."""

from dataclasses import dataclass, field
import locale
import os
from pathlib import Path
from typing import Optional

from core.logger import get_logger

logger = get_logger("desktop_entry")

CATEGORY_MAP: dict[str, str] = {
    "Network": "Internet",
    "WebBrowser": "Internet",
    "Email": "Internet",
    "Chat": "Internet",
    "Development": "Development",
    "IDE": "Development",
    "TextEditor": "Development",
    "AudioVideo": "Multimedia",
    "Audio": "Multimedia",
    "Video": "Multimedia",
    "Music": "Multimedia",
    "Graphics": "Graphics",
    "2DGraphics": "Graphics",
    "3DGraphics": "Graphics",
    "Photography": "Graphics",
    "Office": "Office",
    "WordProcessor": "Office",
    "Spreadsheet": "Office",
    "Presentation": "Office",
    "Education": "Education",
    "Science": "Education",
    "System": "System Utilities",
    "Settings": "System Utilities",
    "Monitor": "System Utilities",
    "TerminalEmulator": "System Utilities",
    "Game": "Games",
    "Utility": "Accessories",
    "Accessories": "Accessories",
}

STANDARD_CATEGORIES = [
    "Internet",
    "Development",
    "Multimedia",
    "Graphics",
    "Office",
    "Education",
    "System Utilities",
    "Games",
    "Accessories",
    "Other",
]


@dataclass
class DesktopApp:
    """Represents a parsed Linux .desktop application entry."""

    desktop_id: str
    name: str
    generic_name: str
    comment: str
    exec_cmd: str
    icon: str
    categories: list[str]
    primary_category: str
    desktop_file: str
    terminal: bool = False
    no_display: bool = False
    hidden: bool = False
    try_exec: str = ""
    working_dir: str = ""
    startup_wm_class: str = ""
    only_show_in: list[str] = field(default_factory=list)
    not_show_in: list[str] = field(default_factory=list)
    package_name: str = ""
    version: str = ""
    install_source: str = ""

    @property
    def is_visible(self) -> bool:
        return not self.no_display and not self.hidden

    @property
    def executable_name(self) -> str:
        parts = self.exec_cmd.strip().split()
        if not parts:
            return ""
        return os.path.basename(parts[0])


def _get_locale_candidates() -> list[str]:
    lang = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    if not lang:
        try:
            loc, _ = locale.getlocale()
            lang = loc or ""
        except ValueError:
            lang = ""
    lang = lang.split(".")[0].split("@")[0]
    candidates: list[str] = []
    if lang:
        candidates.append(lang)
        if "_" in lang:
            candidates.append(lang.split("_")[0])
    return candidates


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"true", "1", "yes"}


def _parse_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(";") if item.strip()]


def _map_primary_category(raw_categories: list[str]) -> str:
    for cat in raw_categories:
        if cat in CATEGORY_MAP:
            return CATEGORY_MAP[cat]
    return "Other"


def _unescape_desktop_string(val: str) -> str:
    return (
        val.replace("\\s", " ")
        .replace("\\n", "\n")
        .replace("\\t", "\t")
        .replace("\\r", "\r")
        .replace("\\\\", "\\")
    )


def parse_desktop_file(
    path: Path,
    desktop_id: str | None = None,
    current_desktop: str | None = None,
) -> Optional[DesktopApp]:
    """Parse a FreeDesktop .desktop file into a DesktopApp object.

    Returns None if the file is unreadable, invalid, or not Type=Application.
    """
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        logger.debug("Cannot read desktop file %s: %s", path, exc)
        return None

    in_main_section = False
    entries: dict[str, str] = {}

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if section == "Desktop Entry":
                in_main_section = True
            else:
                if in_main_section:
                    break
                in_main_section = False
            continue
        if not in_main_section or "=" not in line:
            continue
        key, val = line.split("=", 1)
        entries[key.strip()] = val.strip()

    if not entries or entries.get("Type") != "Application":
        return None

    locale_candidates = _get_locale_candidates()

    def get_localized(base_key: str) -> str:
        for loc in locale_candidates:
            localized_val = entries.get(f"{base_key}[{loc}]")
            if localized_val:
                return _unescape_desktop_string(localized_val)
        return _unescape_desktop_string(entries.get(base_key, ""))

    name = get_localized("Name")
    exec_cmd = entries.get("Exec", "").strip()
    if not name or not exec_cmd:
        return None

    generic_name = get_localized("GenericName")
    comment = get_localized("Comment")
    icon = entries.get("Icon", "").strip()
    categories = _parse_list(entries.get("Categories", ""))
    primary_category = _map_primary_category(categories)

    no_display = _parse_bool(entries.get("NoDisplay", "false"))
    hidden = _parse_bool(entries.get("Hidden", "false"))
    terminal = _parse_bool(entries.get("Terminal", "false"))

    only_show_in = _parse_list(entries.get("OnlyShowIn", ""))
    not_show_in = _parse_list(entries.get("NotShowIn", ""))

    if current_desktop is None:
        current_desktop = os.environ.get("XDG_CURRENT_DESKTOP", "")
    desktop_tokens = {tok.strip() for tok in current_desktop.split(":") if tok.strip()}

    if only_show_in and desktop_tokens and not (set(only_show_in) & desktop_tokens):
        no_display = True
    if not_show_in and desktop_tokens and (set(not_show_in) & desktop_tokens):
        no_display = True

    resolved_id = desktop_id or path.name

    return DesktopApp(
        desktop_id=resolved_id,
        name=name,
        generic_name=generic_name,
        comment=comment,
        exec_cmd=exec_cmd,
        icon=icon,
        categories=categories,
        primary_category=primary_category,
        desktop_file=str(path),
        terminal=terminal,
        no_display=no_display,
        hidden=hidden,
        try_exec=entries.get("TryExec", "").strip(),
        working_dir=entries.get("Path", "").strip(),
        startup_wm_class=entries.get("StartupWMClass", "").strip(),
        only_show_in=only_show_in,
        not_show_in=not_show_in,
    )
