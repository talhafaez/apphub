"""Tests for persistent SettingsManager and corrupted file recovery."""

from pathlib import Path
import tempfile
import unittest

from core.settings_manager import SettingsManager


class TestSettingsManager(unittest.TestCase):
    def test_save_and_load_preferences(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            data = Path(tmp) / "data"
            sm = SettingsManager(config_dir=cfg, data_dir=data)
            sm.set("appearance", "icon_size", 64)
            sm.add_favorite("firefox.desktop")
            sm.record_launch("firefox.desktop")

            sm2 = SettingsManager(config_dir=cfg, data_dir=data)
            self.assertEqual(sm2.get("appearance", "icon_size"), 64)
            self.assertEqual(sm2.get_favorites(), ["firefox.desktop"])
            self.assertEqual(sm2.get_usage("firefox.desktop")["launch_count"], 1)

    def test_recovers_from_corrupted_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            data = Path(tmp) / "data"
            cfg.mkdir()
            data.mkdir()
            (cfg / "settings.json").write_text("{corrupted json!!!", encoding="utf-8")
            (data / "usage_state.json").write_text("not json", encoding="utf-8")

            sm = SettingsManager(config_dir=cfg, data_dir=data)
            self.assertEqual(sm.get("appearance", "icon_size"), 48)
            self.assertEqual(sm.get_favorites(), [])
