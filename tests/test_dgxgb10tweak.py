import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "dgxgb10tweak"
loader = importlib.machinery.SourceFileLoader("dgxgb10tweak", str(MODULE_PATH))
spec = importlib.util.spec_from_loader("dgxgb10tweak", loader)
mod = importlib.util.module_from_spec(spec)
loader.exec_module(mod)


class UtilityTests(unittest.TestCase):
    def test_expand_default_profile(self):
        self.assertEqual(mod.expand_targets([]), ["time-sync", "gpu-clock-cap", "readahead", "earlyoom"])

    def test_expand_profile_and_dedupe(self):
        self.assertEqual(
            mod.expand_targets(["recommended", "time-sync"]),
            ["time-sync", "gpu-clock-cap", "readahead", "earlyoom"],
        )

    def test_headless_profile_excludes_firmware(self):
        self.assertNotIn("firmware-update", mod.expand_targets(["headless"]))
        self.assertNotIn("firmware-update", mod.expand_targets(["all"]))

    def test_gpu_unit_contains_clock_ceiling(self):
        text = mod.gpu_unit_text(2200)
        self.assertIn("-lgc 0,2200", text)
        self.assertIn("WantedBy=multi-user.target", text)

    def test_block_name_validation(self):
        self.assertTrue(mod.valid_block_name("nvme0n1"))
        self.assertFalse(mod.valid_block_name("nvme0n1;rm"))
        self.assertFalse(mod.valid_block_name(""))

    def test_disable_rtcsync_is_idempotent(self):
        original = "pool ntp.ubuntu.com iburst\nrtcsync\n"
        once = mod.disable_rtcsync_text(original)
        self.assertIn("# rtcsync  # dgxgb10tweak", once)
        self.assertEqual(mod.disable_rtcsync_text(once), once)

    def test_earlyoom_config_preserves_unrelated_lines(self):
        text = mod.earlyoom_config_text("# local note\nOTHER=1\nEARLYOOM_ARGS=\"old\"\n")
        self.assertIn("# local note", text)
        self.assertIn("OTHER=1", text)
        self.assertIn('EARLYOOM_ARGS="-m 5,3 -s 100,100"', text)
        self.assertNotIn('EARLYOOM_ARGS="old"', text)


if __name__ == "__main__":
    unittest.main()
