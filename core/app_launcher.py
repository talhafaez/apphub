"""Safe Linux application launcher using Gio.DesktopAppInfo or subprocess."""

from dataclasses import dataclass
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
from typing import Optional

from core.desktop_entry import DesktopApp
from core.logger import get_logger

logger = get_logger("app_launcher")

_FIELD_CODE_RE = re.compile(r"%[fFuUdDnNickvm]")


@dataclass
class LaunchResult:
    """Result of an application launch attempt."""

    success: bool
    pid: Optional[int] = None
    error_message: str = ""
    command: list[str] | None = None


def build_exec_argv(exec_cmd: str) -> list[str]:
    """Parse a .desktop Exec string into a safe argv list without field codes."""
    if not exec_cmd or not exec_cmd.strip():
        return []

    try:
        tokens = shlex.split(exec_cmd)
    except ValueError as exc:
        logger.warning("Malformed Exec string '%s': %s", exec_cmd, exc)
        return []

    cleaned: list[str] = []
    for token in tokens:
        if token == "%%":
            cleaned.append("%")
            continue
        if re.fullmatch(r"%[fFuUdDnNickvm]", token):
            continue
        stripped = _FIELD_CODE_RE.sub("", token).replace("%%", "%")
        if stripped:
            cleaned.append(stripped)
    return cleaned


def _find_terminal_emulator() -> list[str] | None:
    candidates = [
        ("x-terminal-emulator", "-e"),
        ("gnome-terminal", "--"),
        ("konsole", "-e"),
        ("xfce4-terminal", "-x"),
        ("mate-terminal", "-e"),
        ("xterm", "-e"),
    ]
    for binary, flag in candidates:
        path = shutil.which(binary)
        if path:
            return [path, flag]
    return None


def _executable_exists(executable: str) -> bool:
    if not executable:
        return False
    if os.path.isabs(executable):
        return os.path.isfile(executable) and os.access(executable, os.X_OK)
    return shutil.which(executable) is not None


class AppLauncher:
    """Launches DesktopApp instances safely without shell=True."""

    def launch(self, app: DesktopApp, prefer_gio: bool = True) -> LaunchResult:
        """Launch the given DesktopApp and return a LaunchResult."""
        if app.try_exec and not _executable_exists(app.try_exec):
            msg = f"Required executable '{app.try_exec}' for {app.name} was not found."
            logger.error(msg)
            return LaunchResult(success=False, error_message=msg)

        argv = build_exec_argv(app.exec_cmd)
        if not argv:
            msg = f"Invalid or empty Exec command in {app.desktop_file}."
            logger.error(msg)
            return LaunchResult(success=False, error_message=msg)

        # Handle env prefix in Exec like `env VAR=val binary`
        exec_target = argv[0]
        if os.path.basename(exec_target) == "env":
            for tok in argv[1:]:
                if "=" not in tok:
                    exec_target = tok
                    break

        if not _executable_exists(exec_target):
            msg = f"Executable '{exec_target}' not found or not executable."
            logger.error(msg)
            return LaunchResult(success=False, error_message=msg)

        # Try Gio.DesktopAppInfo when available and not terminal-based
        if prefer_gio and not app.terminal and app.desktop_file and Path(app.desktop_file).is_file():
            try:
                from gi.repository import Gio  # type: ignore

                app_info = Gio.DesktopAppInfo.new_from_filename(app.desktop_file)
                if app_info is not None:
                    launched = app_info.launch([], None)
                    if launched:
                        logger.info("Launched %s via Gio.DesktopAppInfo", app.name)
                        return LaunchResult(success=True, command=argv)
            except Exception as exc:
                logger.debug("Gio launch fallback to Popen for %s: %s", app.name, exc)

        final_argv = list(argv)
        if app.terminal:
            term = _find_terminal_emulator()
            if not term:
                msg = f"{app.name} requires a terminal emulator, but none was found."
                logger.error(msg)
                return LaunchResult(success=False, error_message=msg)
            final_argv = term + final_argv

        cwd = app.working_dir if app.working_dir and os.path.isdir(app.working_dir) else None

        try:
            proc = subprocess.Popen(
                final_argv,
                cwd=cwd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                shell=False,
            )
            logger.info("Launched %s (PID %d): %s", app.name, proc.pid, final_argv)
            return LaunchResult(success=True, pid=proc.pid, command=final_argv)
        except OSError as exc:
            msg = f"Failed to launch {app.name}: {exc}"
            logger.error(msg)
            return LaunchResult(success=False, error_message=msg, command=final_argv)
