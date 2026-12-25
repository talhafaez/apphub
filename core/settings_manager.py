"""Persistent settings, favorites, and recent usage management."""

from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from core.logger import get_logger

logger = get_logger("settings")

DEFAULT_SETTINGS: dict[str, Any] = {
    "appearance": {
        "icon_size": 48,
        "default_view": "grid",
        "show_category_badge": True,
    },
    "launcher": {
        "start_on_dashboard": True,
        "show_descriptions": True,
        "show_hidden": False,
        "enable_recent": True,
        "enable_favorites": True,
    },
    "system": {
        "auto_refresh": False,
        "refresh_interval_minutes": 15,
    },
}


class SettingsManager:
    """Manages user preferences, favorites, and recent launch history in JSON."""

    def __init__(self, config_dir: Path | None = None, data_dir: Path | None = None) -> None:
        self.config_dir = config_dir or (Path.home() / ".config" / "apphub")
        self.data_dir = data_dir or (Path.home() / ".local" / "share" / "apphub")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.settings_file = self.config_dir / "settings.json"
        self.state_file = self.data_dir / "usage_state.json"

        self.settings: dict[str, Any] = self._load_settings()
        self.state: dict[str, Any] = self._load_state()

    def _load_json_safe(self, path: Path, fallback: dict[str, Any]) -> dict[str, Any]:
        if not path.exists():
            return deepcopy(fallback)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return raw
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Corrupted or unreadable JSON at %s (%s); using defaults.", path, exc)
        return deepcopy(fallback)

    def _save_json_safe(self, path: Path, payload: dict[str, Any]) -> bool:
        try:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            tmp.replace(path)
            return True
        except OSError as exc:
            logger.error("Failed to save %s: %s", path, exc)
            return False

    def _merge_defaults(self, base: dict[str, Any], loaded: dict[str, Any]) -> dict[str, Any]:
        merged = deepcopy(base)
        for key, val in loaded.items():
            if key in merged and isinstance(merged[key], dict) and isinstance(val, dict):
                merged[key] = self._merge_defaults(merged[key], val)
            else:
                merged[key] = val
        return merged

    def _load_settings(self) -> dict[str, Any]:
        loaded = self._load_json_safe(self.settings_file, DEFAULT_SETTINGS)
        return self._merge_defaults(DEFAULT_SETTINGS, loaded)

    def _load_state(self) -> dict[str, Any]:
        default_state = {"favorites": [], "usage": {}}
        loaded = self._load_json_safe(self.state_file, default_state)
        if not isinstance(loaded.get("favorites"), list):
            loaded["favorites"] = []
        if not isinstance(loaded.get("usage"), dict):
            loaded["usage"] = {}
        return loaded

    def save_settings(self) -> bool:
        return self._save_json_safe(self.settings_file, self.settings)

    def save_state(self) -> bool:
        return self._save_json_safe(self.state_file, self.state)

    def get(self, section: str, key: str, default: Any = None) -> Any:
        return self.settings.get(section, {}).get(key, default)

    def set(self, section: str, key: str, value: Any) -> None:
        if section not in self.settings or not isinstance(self.settings[section], dict):
            self.settings[section] = {}
        self.settings[section][key] = value
        self.save_settings()

    def reset_preferences(self) -> None:
        self.settings = deepcopy(DEFAULT_SETTINGS)
        self.save_settings()

    # Favorites API
    def get_favorites(self) -> list[str]:
        return list(self.state.get("favorites", []))

    def is_favorite(self, desktop_id: str) -> bool:
        return desktop_id in self.state.get("favorites", [])

    def add_favorite(self, desktop_id: str) -> None:
        favs: list[str] = self.state.setdefault("favorites", [])
        if desktop_id not in favs:
            favs.append(desktop_id)
            self.save_state()

    def remove_favorite(self, desktop_id: str) -> None:
        favs: list[str] = self.state.setdefault("favorites", [])
        if desktop_id in favs:
            favs.remove(desktop_id)
            self.save_state()

    def set_favorites_order(self, ordered_ids: list[str]) -> None:
        seen: set[str] = set()
        deduped: list[str] = []
        for item in ordered_ids:
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        self.state["favorites"] = deduped
        self.save_state()

    # Recent / usage API
    def record_launch(self, desktop_id: str) -> None:
        if not self.get("launcher", "enable_recent", True):
            return
        usage: dict[str, Any] = self.state.setdefault("usage", {})
        entry = usage.get(desktop_id, {"launch_count": 0, "last_launched": ""})
        entry["launch_count"] = int(entry.get("launch_count", 0)) + 1
        entry["last_launched"] = datetime.now(timezone.utc).isoformat()
        usage[desktop_id] = entry
        self.save_state()

    def get_usage(self, desktop_id: str) -> dict[str, Any]:
        entry = self.state.get("usage", {}).get(desktop_id, {})
        return {
            "launch_count": int(entry.get("launch_count", 0)),
            "last_launched": str(entry.get("last_launched", "")),
        }

    def get_recent_ids(self, limit: int = 8) -> list[str]:
        usage: dict[str, Any] = self.state.get("usage", {})
        items = [
            (app_id, data.get("last_launched", ""))
            for app_id, data in usage.items()
            if data.get("last_launched")
        ]
        items.sort(key=lambda pair: pair[1], reverse=True)
        return [app_id for app_id, _ in items[:limit]]

    def clear_recent_history(self) -> None:
        self.state["usage"] = {}
        self.save_state()

    def export_favorites(self, destination: Path) -> bool:
        return self._save_json_safe(destination, {"favorites": self.get_favorites()})

    def import_favorites(self, source: Path) -> bool:
        data = self._load_json_safe(source, {})
        favs = data.get("favorites")
        if not isinstance(favs, list):
            return False
        cleaned = [str(item) for item in favs if isinstance(item, str) and item.strip()]
        self.set_favorites_order(cleaned)
        return True
