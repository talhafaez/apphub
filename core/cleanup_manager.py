"""Safe leftover file scanner and confirmed deletion manager."""

from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil

from core.logger import get_logger

logger = get_logger("cleanup_manager")

_SAFE_TOKEN_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._+\-]{1,63}$")


@dataclass
class LeftoverCandidate:
    """Represents a candidate leftover file or directory for user review."""

    path: str
    item_type: str  # "file" or "directory"
    size_bytes: int
    scope: str  # "user" or "system"
    review_required: bool
    reason: str


def _calc_size(path: Path) -> int:
    try:
        if path.is_symlink():
            return 0
        if path.is_file():
            return path.stat().st_size
        if path.is_dir():
            total = 0
            for root, _, files in os.walk(path, followlinks=False):
                for fname in files:
                    fpath = Path(root) / fname
                    try:
                        if not fpath.is_symlink():
                            total += fpath.stat().st_size
                    except OSError:
                        pass
            return total
    except OSError:
        return 0
    return 0


def format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


class CleanupManager:
    """Scans for and safely removes verified application-specific leftover files."""

    def __init__(self, home_dir: Path | None = None) -> None:
        self.home_dir = (home_dir or Path.home()).resolve()
        self.forbidden_roots = {
            Path("/"),
            Path("/bin"),
            Path("/boot"),
            Path("/dev"),
            Path("/etc"),
            Path("/home"),
            Path("/lib"),
            Path("/lib64"),
            Path("/opt"),
            Path("/proc"),
            Path("/root"),
            Path("/run"),
            Path("/sbin"),
            Path("/sys"),
            Path("/tmp"),
            Path("/usr"),
            Path("/usr/bin"),
            Path("/usr/lib"),
            Path("/usr/local"),
            Path("/usr/share"),
            Path("/var"),
            self.home_dir,
            self.home_dir / ".config",
            self.home_dir / ".cache",
            self.home_dir / ".local",
            self.home_dir / ".local" / "share",
            self.home_dir / ".local" / "share" / "applications",
        }

    def _build_identifiers(
        self,
        app_name: str = "",
        package_name: str = "",
        executable_name: str = "",
    ) -> list[str]:
        candidates: list[str] = []
        for raw in (package_name, executable_name, app_name):
            if not raw:
                continue
            cleaned = raw.strip().lower().replace(" ", "-")
            if len(cleaned) >= 3 and _SAFE_TOKEN_RE.fullmatch(cleaned):
                if cleaned not in candidates:
                    candidates.append(cleaned)
            # Also try without common suffixes like -bin or .desktop
            base = cleaned.removesuffix(".desktop").removesuffix("-bin")
            if len(base) >= 3 and _SAFE_TOKEN_RE.fullmatch(base) and base not in candidates:
                candidates.append(base)
        return candidates

    def is_safe_target(self, target: Path) -> tuple[bool, str]:
        """Verify that a path is safe to consider for deletion."""
        try:
            resolved = target.resolve(strict=False)
        except OSError:
            return False, "Unable to resolve path safely."

        if ".." in target.parts:
            return False, "Path traversal segments are forbidden."

        if resolved in self.forbidden_roots:
            return False, "Protected system or user base directory."

        if target.is_symlink():
            return False, "Symbolic links are excluded for safety."

        path_str = str(resolved)
        if path_str.endswith(".so") or ".so." in resolved.name:
            return False, "Shared library files are never deleted."

        allowed_user_parents = (
            self.home_dir / ".config",
            self.home_dir / ".cache",
            self.home_dir / ".local" / "share",
        )
        allowed_system_parents = (
            Path("/etc"),
            Path("/usr/local/share"),
            Path("/usr/local/etc"),
        )

        is_in_user = any(parent in resolved.parents for parent in allowed_user_parents)
        is_in_sys = any(parent in resolved.parents for parent in allowed_system_parents)
        if not (is_in_user or is_in_sys):
            return False, "Path is outside allowed application configuration/cache/data locations."

        return True, "OK"

    def scan_leftovers(
        self,
        app_name: str = "",
        package_name: str = "",
        executable_name: str = "",
        desktop_file: str = "",
    ) -> list[LeftoverCandidate]:
        """Scan for application-specific leftover files without deleting anything."""
        identifiers = self._build_identifiers(app_name, package_name, executable_name)
        found: dict[str, LeftoverCandidate] = {}

        user_roots = [
            (self.home_dir / ".config", "User configuration directory"),
            (self.home_dir / ".cache", "User cache directory"),
            (self.home_dir / ".local" / "share", "User application data"),
        ]
        system_roots = [
            (Path("/etc"), "System configuration directory (requires review)"),
            (Path("/usr/local/share"), "Local system shared data (requires review)"),
        ]

        for ident in identifiers:
            for base_dir, reason in user_roots:
                candidate = base_dir / ident
                if candidate.exists():
                    safe, _ = self.is_safe_target(candidate)
                    if safe:
                        key = str(candidate.resolve())
                        found[key] = LeftoverCandidate(
                            path=key,
                            item_type="directory" if candidate.is_dir() else "file",
                            size_bytes=_calc_size(candidate),
                            scope="user",
                            review_required=False,
                            reason=reason,
                        )

            for base_dir, reason in system_roots:
                candidate = base_dir / ident
                if candidate.exists():
                    safe, _ = self.is_safe_target(candidate)
                    if safe:
                        key = str(candidate.resolve())
                        found[key] = LeftoverCandidate(
                            path=key,
                            item_type="directory" if candidate.is_dir() else "file",
                            size_bytes=_calc_size(candidate),
                            scope="system",
                            review_required=True,
                            reason=reason,
                        )

        # User-local .desktop file
        if desktop_file:
            df_path = Path(desktop_file)
            user_apps_dir = (self.home_dir / ".local" / "share" / "applications").resolve()
            if df_path.exists() and user_apps_dir in df_path.resolve().parents:
                safe, _ = self.is_safe_target(df_path)
                if safe:
                    key = str(df_path.resolve())
                    found[key] = LeftoverCandidate(
                        path=key,
                        item_type="file",
                        size_bytes=_calc_size(df_path),
                        scope="user",
                        review_required=False,
                        reason="User-local .desktop entry",
                    )

        return sorted(found.values(), key=lambda c: (c.scope, c.path))

    def delete_confirmed_paths(self, paths: list[str]) -> tuple[list[str], list[tuple[str, str]]]:
        """Delete only explicitly confirmed, validated user-accessible paths.

        Returns (deleted_paths, failed_items[(path, error_reason)]).
        """
        deleted: list[str] = []
        failed: list[tuple[str, str]] = []

        for raw_path in paths:
            target = Path(raw_path)
            safe, reason = self.is_safe_target(target)
            if not safe:
                failed.append((raw_path, f"Blocked by safety policy: {reason}"))
                continue
            if not target.exists():
                failed.append((raw_path, "Path no longer exists."))
                continue
            try:
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink()
                deleted.append(raw_path)
                logger.info("Deleted confirmed leftover path: %s", raw_path)
            except PermissionError:
                failed.append((raw_path, "Permission denied (system-level files require root privileges)."))
            except OSError as exc:
                failed.append((raw_path, str(exc)))

        return deleted, failed
