"""Desktop application discovery and ranked search engine."""

import os
from pathlib import Path
from typing import Iterable

from core.desktop_entry import DesktopApp, parse_desktop_file
from core.logger import get_logger

logger = get_logger("app_discovery")


def get_application_directories() -> list[Path]:
    """Return XDG application directories ordered from highest to lowest priority."""
    dirs: list[Path] = []
    seen: set[Path] = set()

    def add_dir(p: Path) -> None:
        resolved = p.expanduser()
        if resolved not in seen:
            seen.add(resolved)
            dirs.append(resolved)

    xdg_data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    add_dir(xdg_data_home / "applications")
    add_dir(Path("/usr/local/share/applications"))
    add_dir(Path("/usr/share/applications"))

    # When running as root, also include per-user desktop entries across /home
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        home_root = Path("/home")
        if home_root.is_dir():
            try:
                for user_home in sorted(home_root.iterdir()):
                    user_apps = user_home / ".local" / "share" / "applications"
                    if user_apps.is_dir():
                        add_dir(user_apps)
            except OSError:
                pass

    xdg_data_dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    for raw_dir in xdg_data_dirs.split(":"):
        raw_dir = raw_dir.strip()
        if raw_dir:
            add_dir(Path(raw_dir) / "applications")

    return dirs


class AppDiscovery:
    """Discovers and caches installed .desktop applications."""

    def __init__(self, search_dirs: list[Path] | None = None) -> None:
        self.search_dirs = search_dirs
        self._cache: list[DesktopApp] = []

    def discover(self, include_hidden: bool = False, force_refresh: bool = True) -> list[DesktopApp]:
        """Scan XDG directories and return discovered DesktopApp entries."""
        if self._cache and not force_refresh:
            apps = self._cache
        else:
            dirs = self.search_dirs if self.search_dirs is not None else get_application_directories()
            by_desktop_id: dict[str, DesktopApp | None] = {}

            for app_dir in dirs:
                if not app_dir.is_dir():
                    continue
                try:
                    for desktop_path in sorted(app_dir.rglob("*.desktop")):
                        if not desktop_path.is_file():
                            continue
                        try:
                            rel = desktop_path.relative_to(app_dir)
                            desktop_id = "-".join(rel.parts)
                        except ValueError:
                            desktop_id = desktop_path.name

                        # Higher priority directory already defined this desktop_id
                        if desktop_id in by_desktop_id:
                            continue

                        parsed = parse_desktop_file(desktop_path, desktop_id=desktop_id)
                        by_desktop_id[desktop_id] = parsed
                except OSError as exc:
                    logger.warning("Error scanning %s: %s", app_dir, exc)

            apps = [app for app in by_desktop_id.values() if app is not None]
            apps.sort(key=lambda a: a.name.lower())
            self._cache = apps

        if include_hidden:
            return list(apps)
        return [app for app in apps if app.is_visible]

    @staticmethod
    def rank_search(apps: Iterable[DesktopApp], query: str) -> list[DesktopApp]:
        """Filter and rank applications by relevance to query."""
        q = query.strip().lower()
        if not q:
            return list(apps)

        scored: list[tuple[int, str, DesktopApp]] = []
        for app in apps:
            name_l = app.name.lower()
            generic_l = app.generic_name.lower()
            comment_l = app.comment.lower()
            cats_l = " ".join(app.categories).lower() + " " + app.primary_category.lower()
            exec_l = app.executable_name.lower()

            score: int | None = None
            if name_l == q:
                score = 1
            elif name_l.startswith(q):
                score = 2
            elif q in name_l:
                score = 3
            elif q in generic_l:
                score = 4
            elif q in comment_l or q in cats_l or q in exec_l:
                score = 5

            if score is not None:
                scored.append((score, name_l, app))

        scored.sort(key=lambda item: (item[0], item[1]))
        return [item[2] for item in scored]
