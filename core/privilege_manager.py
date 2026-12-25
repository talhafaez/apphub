"""PolicyKit privilege management and strict command argument validation."""

import os
import pwd
import re
import shutil
import sys

from core.logger import get_logger

logger = get_logger("privilege_manager")

PACKAGE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]{0,127}(?::[a-z0-9\-]+)?$")

ALLOWED_APT_ACTIONS = {"install", "remove", "purge", "update", "upgrade"}


def is_valid_package_name(name: str) -> bool:
    """Validate a Debian package name against strict policy rules."""
    if not name or not isinstance(name, str):
        return False
    return bool(PACKAGE_NAME_RE.fullmatch(name.strip()))


def interpret_pkexec_exit_code(exit_code: int) -> str | None:
    """Return a user-friendly error message for pkexec-specific exit codes."""
    if exit_code == 126:
        return "Administrator authorization was dismissed or cancelled by the user."
    if exit_code == 127:
        return "Authorization failed or PolicyKit (pkexec) is not available."
    return None


def is_running_as_root() -> bool:
    """Return True if the current process is running with EUID 0."""
    return hasattr(os, "geteuid") and os.geteuid() == 0


def get_current_username() -> str:
    """Return the effective username of the current process."""
    try:
        return pwd.getpwuid(os.geteuid()).pw_name
    except (KeyError, AttributeError):
        return os.environ.get("USER", "unknown")


def list_system_users() -> list[str]:
    """Return 'root' plus interactive local user accounts (UID >= 1000)."""
    users: list[str] = ["root"]
    ignored_shells = {"/usr/sbin/nologin", "/sbin/nologin", "/bin/false", "/usr/bin/false"}
    try:
        for entry in pwd.getpwall():
            if entry.pw_uid >= 1000 and entry.pw_name != "nobody":
                if entry.pw_shell not in ignored_shells:
                    users.append(entry.pw_name)
    except OSError:
        pass
    # Keep root first, sort regular users alphabetically
    return ["root"] + sorted(set(u for u in users if u != "root"))


class PrivilegeManager:
    """Constructs validated PolicyKit (pkexec) commands for privileged APT actions."""

    def is_available(self) -> bool:
        return shutil.which("pkexec") is not None

    def build_relaunch_as_root_command(self, main_script: str) -> list[str]:
        """Build a pkexec command to relaunch AppHub with root privileges and display env."""
        return self.build_relaunch_as_user_command("root", main_script)

    def build_relaunch_as_user_command(
        self,
        target_user: str,
        main_script: str,
        ready_file: str | None = None,
    ) -> list[str]:
        """Build a safe command to relaunch AppHub as root or a specific local user."""
        try:
            pw_entry = pwd.getpwnam(target_user)
        except KeyError as exc:
            raise ValueError(f"User '{target_user}' does not exist on this system.") from exc

        env_vars: list[str] = [
            f"HOME={pw_entry.pw_dir}",
            f"USER={pw_entry.pw_name}",
            f"LOGNAME={pw_entry.pw_name}",
        ]
        # Prefer X11/XWayland when DISPLAY is available so root/other users can connect to the display
        if os.environ.get("DISPLAY"):
            env_vars.append(f"DISPLAY={os.environ['DISPLAY']}")
            env_vars.append("QT_QPA_PLATFORM=xcb")
            if os.environ.get("XAUTHORITY"):
                env_vars.append(f"XAUTHORITY={os.environ['XAUTHORITY']}")
        elif os.environ.get("WAYLAND_DISPLAY"):
            env_vars.append(f"WAYLAND_DISPLAY={os.environ['WAYLAND_DISPLAY']}")
            if os.environ.get("XDG_RUNTIME_DIR"):
                env_vars.append(f"XDG_RUNTIME_DIR={os.environ['XDG_RUNTIME_DIR']}")

        extra_args: list[str] = []
        if pw_entry.pw_uid == 0:
            extra_args.append("--allow-root")
        if ready_file:
            extra_args.extend(["--ready-file", ready_file])

        if is_running_as_root():
            if pw_entry.pw_uid == 0:
                return ["/usr/bin/env", *env_vars, sys.executable, main_script, *extra_args]
            runuser_path = shutil.which("runuser")
            if runuser_path:
                return [
                    runuser_path,
                    "-u",
                    pw_entry.pw_name,
                    "--",
                    "/usr/bin/env",
                    *env_vars,
                    sys.executable,
                    main_script,
                    *extra_args,
                ]

        pkexec_path = shutil.which("pkexec")
        if not pkexec_path:
            raise RuntimeError("PolicyKit (pkexec) is not installed on this system.")

        if pw_entry.pw_uid == 0:
            return [pkexec_path, "/usr/bin/env", *env_vars, sys.executable, main_script, *extra_args]

        return [
            pkexec_path,
            "--user",
            pw_entry.pw_name,
            "/usr/bin/env",
            *env_vars,
            sys.executable,
            main_script,
            *extra_args,
        ]

    def build_apt_command(self, action: str, packages: list[str] | None = None) -> list[str]:
        """Build a safe pkexec + apt-get argument list without shell=True."""
        if action not in ALLOWED_APT_ACTIONS:
            raise ValueError(f"Unsupported privileged APT action: {action}")

        already_root = is_running_as_root()
        pkexec_path = shutil.which("pkexec")
        apt_get_path = shutil.which("apt-get")
        if not already_root and not pkexec_path:
            raise RuntimeError("PolicyKit (pkexec) is not installed on this system.")
        if not apt_get_path:
            raise RuntimeError("apt-get is not available on this system.")

        validated_pkgs: list[str] = []
        if packages:
            for pkg in packages:
                clean = pkg.strip()
                if not is_valid_package_name(clean):
                    raise ValueError(f"Invalid Debian package name: {pkg!r}")
                validated_pkgs.append(clean)

        if action in {"install", "remove", "purge"} and not validated_pkgs:
            raise ValueError(f"Action '{action}' requires at least one valid package name.")

        # Use env DEBIAN_FRONTEND=noninteractive via /usr/bin/env so apt-get never hangs on prompts
        prefix = [] if already_root else [pkexec_path]
        cmd = [*prefix, "/usr/bin/env", "DEBIAN_FRONTEND=noninteractive", apt_get_path, "-y"]

        if action == "update":
            cmd.append("update")
        elif action == "upgrade":
            if validated_pkgs:
                cmd.extend(["install", "--only-upgrade", *validated_pkgs])
            else:
                cmd.append("upgrade")
        elif action == "install":
            cmd.extend(["install", *validated_pkgs])
        elif action == "remove":
            cmd.extend(["remove", *validated_pkgs])
        elif action == "purge":
            cmd.extend(["purge", *validated_pkgs])

        logger.info("Prepared privileged command: %s", cmd)
        return cmd
