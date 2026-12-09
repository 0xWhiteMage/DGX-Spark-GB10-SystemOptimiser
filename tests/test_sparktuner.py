import contextlib
import importlib.machinery
import importlib.util
import io
import types
import unittest
from pathlib import Path
from unittest import mock

MODULE_PATH = Path(__file__).resolve().parents[1] / "sparktuner"
loader = importlib.machinery.SourceFileLoader("sparktuner", str(MODULE_PATH))
spec = importlib.util.spec_from_loader("sparktuner", loader)
mod = importlib.util.module_from_spec(spec)
loader.exec_module(mod)


class UtilityTests(unittest.TestCase):
    def test_default_is_one_shot_setup(self):
        self.assertEqual(
            mod.expand_targets([]),
            ["time", "cpu", "gpu", "memory", "oom", "storage", "display", "headless", "services"],
        )

    def test_legacy_names_map_to_simple_names(self):
        self.assertEqual(mod.expand_targets(["time-sync", "gpu-clock-cap", "readahead", "earlyoom"]), ["time", "gpu", "storage", "oom"])

    def test_setup_never_includes_firmware(self):
        self.assertNotIn("firmware", mod.expand_targets(["setup"]))
        self.assertNotIn("firmware", mod.expand_targets(["all"]))

    def test_skip_and_keep_desktop(self):
        targets = mod.apply_skips(mod.SETUP, ["services,display"], keep_desktop=True)
        self.assertNotIn("services", targets)
        self.assertNotIn("display", targets)
        self.assertNotIn("headless", targets)
        self.assertIn("gpu", targets)

    def test_gpu_unit_contains_clock_ceiling(self):
        text = mod.gpu_unit_text(2200)
        self.assertIn("-lgc 0,2200", text)
        self.assertIn("WantedBy=multi-user.target", text)

    def test_cpu_validation_protects_e_core_boundary(self):
        mod.validate_cpu_mhz(3000, force=False)
        with self.assertRaises(SystemExit):
            mod.validate_cpu_mhz(2600, force=False)
        mod.validate_cpu_mhz(2600, force=True)

    def test_cpu_helper_discovers_policies_at_runtime(self):
        text = mod.cpu_helper_text()
        self.assertIn('/sys/devices/system/cpu/cpufreq', text)
        self.assertIn('"$hwmax" -gt 3000000', text)

    def test_memory_sysctl_values(self):
        text = mod.memory_sysctl_text(512, 100)
        self.assertIn("vm.min_free_kbytes=524288", text)
        self.assertIn("vm.watermark_scale_factor=100", text)

    def test_display_codes(self):
        self.assertEqual(mod.DISPLAY_CODES["auto"], 0)
        self.assertEqual(mod.DISPLAY_CODES["2"], 3)
        self.assertEqual(mod.DISPLAY_NAMES[1], "0.5 GB")

    def test_service_modes(self):
        standard = mod.selected_services("standard", keep_dashboard=False)
        basic = mod.selected_services("basic", keep_dashboard=False)
        extended = mod.selected_services("extended", keep_dashboard=False)
        self.assertIn("dgx-dashboard.service", standard)
        self.assertNotIn("dgx-dashboard.service", basic)
        self.assertIn("avahi-daemon.service", extended)
        self.assertNotIn("dgx-dashboard.service", mod.selected_services("standard", keep_dashboard=True))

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

    def wizard_args(self, **overrides):
        args = types.SimpleNamespace(
            skip=None,
            keep_desktop=False,
            keep_dashboard=False,
            cpu=3000,
            gpu=2200,
            governor="schedutil",
            min_free_mb=512,
            watermark=100,
            display="auto",
            services="standard",
        )
        for key, value in overrides.items():
            setattr(args, key, value)
        return args

    def test_interactive_defaults_select_full_setup(self):
        args = self.wizard_args()
        output = io.StringIO()
        with mock.patch("builtins.input", return_value=""), contextlib.redirect_stdout(output):
            targets = mod.interactive_setup(args)
        self.assertEqual(targets, mod.SETUP)
        self.assertIn("Low-impact baseline", output.getvalue())
        self.assertIn("Trade-off:", output.getvalue())
        self.assertIn("Selected setup", output.getvalue())

    def test_interactive_skip_leaves_low_impact_baseline(self):
        args = self.wizard_args(skip=["cpu,gpu,memory,oom,display,headless,services"])
        with mock.patch("builtins.input", return_value=""), contextlib.redirect_stdout(io.StringIO()):
            targets = mod.interactive_setup(args)
        self.assertEqual(targets, ["time", "storage"])

    def test_interactive_explicit_skip_can_remove_baseline(self):
        args = self.wizard_args(skip=["time,storage,cpu,gpu,memory,oom,display,headless,services"])
        with mock.patch("builtins.input", return_value=""), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            mod.interactive_setup(args)

    def test_empty_noninteractive_plan_is_an_error(self):
        args = self.wizard_args()
        with self.assertRaises(SystemExit):
            mod.confirm_plan([], args)

    def test_interactive_dashboard_no_sets_keep_flag(self):
        args = self.wizard_args()
        answers = iter(["", "", "", "", "", "", "", "n", ""])
        with mock.patch("builtins.input", side_effect=lambda _prompt: next(answers)), contextlib.redirect_stdout(io.StringIO()):
            mod.interactive_setup(args)
        self.assertTrue(args.keep_dashboard)

    def test_tui_specs_include_tradeoffs_and_respect_skips(self):
        args = self.wizard_args(skip=["gpu"])
        specs = mod.tui_choice_specs(args, {"gpu"})
        by_key = {spec["key"]: spec for spec in specs}
        self.assertTrue(by_key["gpu"]["disabled"])
        self.assertTrue(by_key["cpu"]["enabled"])
        self.assertTrue(by_key["cpu"]["tradeoff"])
        self.assertIn("dashboard", by_key)

    def test_branding_links_are_present(self):
        self.assertEqual(mod.BRAND_NAME, "DGX Spark / GB10 System Tuner")
        self.assertEqual(mod.X_URL, "https://x.com/0xWhiteMage")
        self.assertEqual(mod.COMPANY_URL, "https://kearugalabs.com")
        self.assertEqual(mod.CONTACT_EMAIL, "mage@kearugalabs.com")
        for art in (mod.WHITEMAGE_ART_MINI, mod.WHITEMAGE_ART_MEDIUM, mod.WHITEMAGE_ART_COMPACT):
            self.assertGreaterEqual(len(art), 10)
            self.assertTrue(any(color is not None for row in art for _, color in row))
            self.assertTrue(any(char in "█▆▅▄▃▂▁" for row in art for char, _ in row))


if __name__ == "__main__":
    unittest.main()
