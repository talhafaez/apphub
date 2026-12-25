"""Tests for safe application launching."""

import unittest
from unittest.mock import MagicMock, patch

from core.app_launcher import AppLauncher, build_exec_argv
from core.desktop_entry import DesktopApp


class TestAppLauncher(unittest.TestCase):
    def test_build_exec_argv_strips_field_codes(self) -> None:
        self.assertEqual(build_exec_argv("firefox %u"), ["firefox"])
        self.assertEqual(build_exec_argv('"/usr/bin/my app" --flag %F'), ["/usr/bin/my app", "--flag"])
        self.assertEqual(build_exec_argv("echo 100%%"), ["echo", "100%"])

    def test_launch_missing_executable_fails_gracefully(self) -> None:
        app = DesktopApp(
            desktop_id="missing.desktop",
            name="Missing App",
            generic_name="",
            comment="",
            exec_cmd="/nonexistent/binary/apphub_test_xyz",
            icon="",
            categories=[],
            primary_category="Other",
            desktop_file="/tmp/missing.desktop",
        )
        res = AppLauncher().launch(app, prefer_gio=False)
        self.assertFalse(res.success)
        self.assertIn("not found", res.error_message.lower())

    def test_launch_malformed_exec_fails_gracefully(self) -> None:
        app = DesktopApp(
            desktop_id="bad.desktop",
            name="Bad App",
            generic_name="",
            comment="",
            exec_cmd='"unclosed quote',
            icon="",
            categories=[],
            primary_category="Other",
            desktop_file="/tmp/bad.desktop",
        )
        res = AppLauncher().launch(app, prefer_gio=False)
        self.assertFalse(res.success)

    @patch("core.app_launcher.subprocess.Popen")
    @patch("core.app_launcher._executable_exists", return_value=True)
    def test_launch_valid_app_uses_popen_without_shell(self, _mock_exists, mock_popen) -> None:
        mock_proc = MagicMock()
        mock_proc.pid = 12345
        mock_popen.return_value = mock_proc

        app = DesktopApp(
            desktop_id="valid.desktop",
            name="Valid App",
            generic_name="",
            comment="",
            exec_cmd="gedit %F",
            icon="gedit",
            categories=["Utility"],
            primary_category="Accessories",
            desktop_file="/tmp/valid.desktop",
        )
        res = AppLauncher().launch(app, prefer_gio=False)
        self.assertTrue(res.success)
        self.assertEqual(res.pid, 12345)
        mock_popen.assert_called_once()
        _, kwargs = mock_popen.call_args
        self.assertFalse(kwargs.get("shell"))
        self.assertTrue(kwargs.get("start_new_session"))
