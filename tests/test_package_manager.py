"""Tests for APT, DPKG, and PolicyKit privilege validation (mocked)."""

import subprocess
import unittest
from unittest.mock import MagicMock, patch

from core.apt_manager import AptManager
from core.dpkg_manager import DpkgManager
from core.privilege_manager import PrivilegeManager, interpret_pkexec_exit_code, is_valid_package_name


class TestPackageManager(unittest.TestCase):
    def test_package_name_validation(self) -> None:
        self.assertTrue(is_valid_package_name("vlc"))
        self.assertTrue(is_valid_package_name("python3-pyqt6"))
        self.assertTrue(is_valid_package_name("g++"))
        self.assertFalse(is_valid_package_name(""))
        self.assertFalse(is_valid_package_name("vlc; rm -rf /"))
        self.assertFalse(is_valid_package_name("../evil"))
        self.assertFalse(is_valid_package_name("-flag-injection"))

    @patch("core.privilege_manager.shutil.which")
    def test_privilege_command_builder_rejects_bad_input(self, mock_which) -> None:
        mock_which.side_effect = lambda cmd: f"/usr/bin/{cmd}"
        pm = PrivilegeManager()
        cmd = pm.build_apt_command("install", ["htop"])
        self.assertEqual(cmd[0], "/usr/bin/pkexec")
        self.assertIn("htop", cmd)

        with self.assertRaises(ValueError):
            pm.build_apt_command("install", ["htop && id"])
        with self.assertRaises(ValueError):
            pm.build_apt_command("arbitrary_action", ["htop"])

    @patch("core.privilege_manager.shutil.which", return_value="/usr/bin/pkexec")
    def test_relaunch_as_root_command_includes_allow_root(self, _mock_which) -> None:
        cmd = PrivilegeManager().build_relaunch_as_root_command("/usr/lib/apphub/main.py")
        self.assertEqual(cmd[0], "/usr/bin/pkexec")
        self.assertIn("/usr/lib/apphub/main.py", cmd)
        self.assertEqual(cmd[-1], "--allow-root")

    @patch("core.privilege_manager.is_running_as_root", return_value=True)
    @patch("core.privilege_manager.shutil.which", return_value="/usr/sbin/runuser")
    def test_relaunch_from_root_to_user_uses_runuser(self, _mock_which, _mock_root) -> None:
        import getpass
        current = getpass.getuser()
        if current != "root":
            cmd = PrivilegeManager().build_relaunch_as_user_command(current, "/usr/lib/apphub/main.py")
            self.assertEqual(cmd[0], "/usr/sbin/runuser")
            self.assertIn(current, cmd)
            self.assertNotIn("--allow-root", cmd)

    def test_pkexec_exit_code_messages(self) -> None:
        self.assertIn("cancelled", interpret_pkexec_exit_code(126).lower())
        self.assertIn("failed", interpret_pkexec_exit_code(127).lower())
        self.assertIsNone(interpret_pkexec_exit_code(0))

    @patch("core.apt_manager.shutil.which", return_value="/usr/bin/apt-cache")
    @patch("core.apt_manager.subprocess.run")
    def test_apt_search_parses_results(self, mock_run, _mock_which) -> None:
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="htop - interactive processes viewer\nvlc - multimedia player and streamer\n",
            stderr="",
        )
        results = AptManager().search("htop")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].name, "htop")

    @patch("core.dpkg_manager.shutil.which", return_value="/usr/bin/dpkg-query")
    @patch("core.dpkg_manager.subprocess.run")
    def test_dpkg_error_handled_gracefully(self, mock_run, _mock_which) -> None:
        mock_run.side_effect = subprocess.TimeoutExpired(cmd="dpkg-query", timeout=5)
        self.assertFalse(DpkgManager().is_package_installed("htop"))
