"""Linux process monitoring and safe signal-based termination."""

from dataclasses import dataclass
import os
import signal

import psutil

from core.desktop_entry import DesktopApp
from core.logger import get_logger

logger = get_logger("process_manager")

PROTECTED_PROCESS_NAMES = {
    "systemd",
    "init",
    "kthreadd",
    "dbus-daemon",
    "dbus-broker",
    "gnome-shell",
    "kwin_wayland",
    "kwin_x11",
    "xorg",
    "xwayland",
    "wayland",
    "pulseaudio",
    "pipewire",
    "wireplumber",
    "networkmanager",
    "polkitd",
    "login",
    "sshd",
}


@dataclass
class RunningAppProcess:
    """Represents a running Linux process."""

    pid: int
    name: str
    cmdline: str
    cpu_percent: float
    memory_mb: float
    status: str
    username: str
    matched_app_name: str = ""
    launched_by_apphub: bool = False


class ProcessManager:
    """Inspects running Linux processes and terminates non-critical ones safely."""

    def __init__(self) -> None:
        self._launched_pids: set[int] = set()
        self._own_pid = os.getpid()

    def register_launched_pid(self, pid: int | None) -> None:
        if pid and pid > 1:
            self._launched_pids.add(pid)

    def list_running_processes(
        self,
        known_apps: list[DesktopApp] | None = None,
        user_only: bool = True,
    ) -> list[RunningAppProcess]:
        """List running processes, optionally matching against discovered DesktopApps."""
        current_user = os.environ.get("USER", "")
        exec_to_app: dict[str, str] = {}
        if known_apps:
            for app in known_apps:
                exe = app.executable_name.lower()
                if exe:
                    exec_to_app.setdefault(exe, app.name)

        processes: list[RunningAppProcess] = []
        attrs = ["pid", "name", "cmdline", "cpu_percent", "memory_info", "status", "username"]
        for proc in psutil.process_iter(attrs=attrs):
            try:
                info = proc.info
                pid = int(info["pid"])
                if pid <= 1:
                    continue
                username = info.get("username") or ""
                if user_only and current_user and username != current_user:
                    continue

                name = info.get("name") or ""
                cmdline_list = info.get("cmdline") or []
                cmdline = " ".join(cmdline_list) if cmdline_list else name
                mem_info = info.get("memory_info")
                mem_mb = (mem_info.rss / (1024 * 1024)) if mem_info else 0.0
                cpu = float(info.get("cpu_percent") or 0.0)
                status = str(info.get("status") or "running")

                matched = exec_to_app.get(name.lower(), "")
                if not matched and cmdline_list:
                    base = os.path.basename(cmdline_list[0]).lower()
                    matched = exec_to_app.get(base, "")

                processes.append(
                    RunningAppProcess(
                        pid=pid,
                        name=name,
                        cmdline=cmdline[:200],
                        cpu_percent=round(cpu, 1),
                        memory_mb=round(mem_mb, 1),
                        status=status,
                        username=username,
                        matched_app_name=matched,
                        launched_by_apphub=(pid in self._launched_pids),
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        processes.sort(key=lambda p: (not p.launched_by_apphub, not bool(p.matched_app_name), -p.memory_mb))
        return processes

    def is_protected_process(self, pid: int, name: str = "") -> bool:
        if pid <= 1 or pid == self._own_pid:
            return True
        if name.lower() in PROTECTED_PROCESS_NAMES:
            return True
        return False

    def terminate_process(self, pid: int, force: bool = False) -> tuple[bool, str]:
        """Send SIGTERM or SIGKILL to a non-critical process."""
        try:
            proc = psutil.Process(pid)
            proc_name = proc.name()
        except psutil.NoSuchProcess:
            return False, f"Process {pid} no longer exists."
        except psutil.AccessDenied:
            return False, f"Permission denied to inspect process {pid}."

        if self.is_protected_process(pid, proc_name):
            return False, f"Refusing to terminate protected system or launcher process '{proc_name}' (PID {pid})."

        sig = signal.SIGKILL if force else signal.SIGTERM
        sig_label = "SIGKILL" if force else "SIGTERM"
        try:
            os.kill(pid, sig)
            logger.info("Sent %s to process %s (PID %d)", sig_label, proc_name, pid)
            return True, f"Sent {sig_label} to {proc_name} (PID {pid})."
        except ProcessLookupError:
            return False, f"Process {pid} already exited."
        except PermissionError:
            return False, f"Permission denied sending {sig_label} to PID {pid}."
        except OSError as exc:
            return False, f"Failed to signal PID {pid}: {exc}"
