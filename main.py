"""AppHub — Linux Application Launcher & Application Manager entry point."""

import os
import sys
from pathlib import Path

# Ensure workspace root is on sys.path when invoked from desktop entry or other cwd
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.logger import setup_logging


def main() -> int:
    setup_logging()

    allow_root = "--allow-root" in sys.argv
    if hasattr(os, "geteuid") and os.geteuid() == 0 and not allow_root:
        sys.stderr.write(
            "Security Error: AppHub must NOT be run directly as root.\n"
            "Run AppHub as your regular user, or use Settings -> Run as Root (PolicyKit).\n"
        )
        return 1

    try:
        from PyQt6.QtWidgets import QApplication
    except ImportError as exc:
        sys.stderr.write(
            f"PyQt6 is required to run AppHub ({exc}).\n"
            "Install it on Debian/Ubuntu/Kali with: sudo apt install python3-pyqt6\n"
        )
        return 1

    from ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("AppHub")
    app.setOrganizationName("AppHub")

    window = MainWindow()
    window.show()

    if "--ready-file" in sys.argv:
        try:
            idx = sys.argv.index("--ready-file")
            if idx + 1 < len(sys.argv):
                Path(sys.argv[idx + 1]).write_text("ready", encoding="utf-8")
        except OSError:
            pass

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
