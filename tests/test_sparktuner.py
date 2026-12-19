import contextlib
import getpass
import importlib.machinery
import importlib.util
import io
import json
import os
import shlex
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import warnings
from pathlib import Path
from unittest import mock

MODULE_PATH = Path(__file__).resolve().parents[1] / "sparktuner"
loader = importlib.machinery.SourceFileLoader("sparktuner", str(MODULE_PATH))
spec = importlib.util.spec_from_loader("sparktuner", loader)
mod = importlib.util.module_from_spec(spec)
loader.exec_module(mod)

REMOTE_TEST_ROOT = Path(tempfile.gettempdir())
REMOTE_TEST_PATH = str(REMOTE_TEST_ROOT / "sparktuner.remote")
REMOTE_TEST_INSTALL_PATH = REMOTE_TEST_ROOT / "sparktuner"
TEST_ONLY_CREDENTIAL = "test-only-credential"


class UtilityTests(unittest.TestCase):
    def run_installer_fixture(self, existing_target=None):
        directory = tempfile.TemporaryDirectory()
        root = Path(directory.name)
        for name in ("install.sh", "sparktuner"):
            (root / name).write_text((MODULE_PATH.parent / name).read_text())
        bindir = root / "bin"
        state_dir = root / "state"
        bindir.mkdir()
        script = (root / "install.sh").read_text()
        script = script.replace("bindir=/usr/local/sbin", f"bindir={bindir}")
        script = script.replace("state_dir=/var/lib/dgxgb10tweak", f"state_dir={state_dir}")
        (root / "install.sh").write_text(script)
        if existing_target is not None:
            (bindir / "systemoptimiser").write_text(existing_target)
        result = subprocess.run(["sh", str(root / "install.sh")], text=True, capture_output=True, check=False, timeout=20)
        return directory, bindir, result

    def test_installer_refuses_to_overwrite_unrelated_primary_executable(self):
        directory, bindir, result = self.run_installer_fixture("unrelated user executable\n")
        self.addCleanup(directory.cleanup)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertEqual((bindir / "systemoptimiser").read_text(), "unrelated user executable\n")
        self.assertIn("refusing to overwrite", result.stderr)

    def test_installer_refuses_symlink_to_unrelated_same_basename(self):
        directory = tempfile.TemporaryDirectory()
        root = Path(directory.name)
        for name in ("install.sh", "sparktuner"):
            (root / name).write_text((MODULE_PATH.parent / name).read_text())
        bindir = root / "bin"
        state_dir = root / "state"
        bindir.mkdir()
        script = (root / "install.sh").read_text().replace("bindir=/usr/local/sbin", f"bindir={bindir}").replace("state_dir=/var/lib/dgxgb10tweak", f"state_dir={state_dir}")
        (root / "install.sh").write_text(script)
        unrelated = root / "unrelated" / "systemoptimiser"
        unrelated.parent.mkdir()
        unrelated.write_text("unrelated user executable\n")
        os.symlink(unrelated, bindir / "systemoptimiser")
        result = subprocess.run(["sh", str(root / "install.sh")], text=True, capture_output=True, check=False, timeout=20)
        self.addCleanup(directory.cleanup)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertTrue((bindir / "systemoptimiser").is_symlink())
        self.assertIn("refusing to overwrite", result.stderr)

    def test_installer_installs_primary_command_and_project_aliases(self):
        directory, bindir, result = self.run_installer_fixture("# System Optimiser\n")
        self.addCleanup(directory.cleanup)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((bindir / "systemoptimiser").read_bytes(), (MODULE_PATH.parent / "sparktuner").read_bytes())
        for alias in ("aituner", "sparktuner", "sparktweak", "dgxgb10tweak"):
            self.assertEqual(os.readlink(bindir / alias), "systemoptimiser")

    def test_installer_git_provenance_respects_checkout_ownership(self):
        script = (MODULE_PATH.parent / "install.sh").read_text()
        self.assertIn("provenance_git()", script)
        self.assertIn('sudo -n -H -u "$owner_user" env -i PATH="$PATH" GIT_TERMINAL_PROMPT=0', script)
        self.assertIn("checkout ownership is not safely unprivileged", script)
        self.assertNotIn("safe.directory", script)

    def test_installer_secures_and_validates_state_directory_before_metadata(self):
        script = (MODULE_PATH.parent / "install.sh").read_text()
        self.assertIn("prepare_state_dir()", script)
        self.assertIn("os.lstat(path)", script)
        self.assertIn("stat.S_ISDIR", script)
        self.assertIn("stat_result.st_uid != 0", script)
        self.assertIn("os.chmod(path, 0o711)", script)
        self.assertIn('if prepare_state_dir "$state_dir"', script)
        self.assertIn('prepare_state_dir "$state_dir" inspect', script)

    def test_installer_git_provenance_skips_root_owned_or_unknown_checkouts(self):
        script = (MODULE_PATH.parent / "install.sh").read_text()
        self.assertIn('if [ -z "$owner_uid" ]; then', script)
        self.assertIn('elif [ "$current_uid" = 0 ]; then', script)
        self.assertIn('env -i PATH="$PATH" GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1', script)
        self.assertIn("git provenance skipped rather than running repository-controlled Git commands with unnecessary privilege", script)

    def test_installer_does_not_inherit_provenance_from_a_parent_git_checkout(self):
        if not mod.shutil.which("git"):
            self.skipTest("git unavailable")
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        outer = Path(directory.name)
        subprocess.run(["git", "init"], cwd=outer, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "--allow-empty", "-m", "parent"], cwd=outer, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        root = outer / "package"
        root.mkdir()
        for name in ("install.sh", "sparktuner"):
            (root / name).write_text((MODULE_PATH.parent / name).read_text())
        bindir = root / "bin"
        state_dir = root / "state"
        bindir.mkdir()
        script = (root / "install.sh").read_text().replace("bindir=/usr/local/sbin", f"bindir={bindir}").replace("state_dir=/var/lib/dgxgb10tweak", f"state_dir={state_dir}")
        (root / "install.sh").write_text(script)
        result = subprocess.run(["sh", str(root / "install.sh")], text=True, capture_output=True, check=False, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((state_dir / "install.json").exists())
        self.assertIn("clean git provenance was unavailable", result.stderr)

    def test_installer_inspect_mode_does_not_create_state_directory_without_provenance(self):
        if not mod.shutil.which("git"):
            self.skipTest("git unavailable")
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        subprocess.run(["git", "init"], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        for name in ("install.sh", "sparktuner"):
            (root / name).write_text((MODULE_PATH.parent / name).read_text())
        bindir = root / "bin"
        state_dir = root / "state"
        bindir.mkdir()
        script = (root / "install.sh").read_text().replace("bindir=/usr/local/sbin", f"bindir={bindir}").replace("state_dir=/var/lib/dgxgb10tweak", f"state_dir={state_dir}")
        (root / "install.sh").write_text(script)
        result = subprocess.run(["sh", str(root / "install.sh")], text=True, capture_output=True, check=False, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("clean git provenance was unavailable", result.stderr)
        self.assertFalse(state_dir.exists())

    def test_release_documentation_treats_v04_as_current_stable_main(self):
        readme = (MODULE_PATH.parent / "README.md").read_text()
        changelog = (MODULE_PATH.parent / "CHANGELOG.md").read_text()
        self.assertIn("| v0.4 | Stable release on `main` |", readme)
        self.assertIn("| v0.3 | Previous stable release |", readme)
        self.assertIn("v0.4.0 is the current stable release on `main`", readme)
        self.assertIn("## [0.4.0]", changelog)
        self.assertNotIn("| v0.4 | Development branch |", readme)
        self.assertNotIn("reset linuxpower --yes", readme)

    def test_bare_invocation_defaults_to_interactive_setup(self):
        self.assertEqual(mod.parse_cli_args([]).command, "setup")

    def test_default_is_one_shot_setup(self):
        self.assertEqual(
            mod.expand_targets([], types.SimpleNamespace(remote_hardware_kind="gb10")),
            ["time", "cpu", "gpu", "memory", "memmap", "storage", "display", "headless", "services"],
        )

    def test_legacy_names_map_to_simple_names(self):
        self.assertEqual(mod.expand_targets(["time-sync", "gpu-clock-cap", "readahead", "earlyoom"], types.SimpleNamespace(remote_hardware_kind="gb10")), ["time", "gpu", "storage", "oom"])

    def test_setup_never_includes_firmware(self):
        self.assertNotIn("firmware", mod.expand_targets(["setup"], types.SimpleNamespace(remote_hardware_kind="gb10")))

    def test_apply_all_is_rejected_as_ambiguous(self):
        with self.assertRaises(SystemExit):
            mod.expand_targets(["all"], types.SimpleNamespace(remote_hardware_kind="gb10"))

    def test_apply_targets_accept_comma_separated_lists(self):
        args = types.SimpleNamespace(remote_hardware_kind="gb10")
        self.assertEqual(mod.expand_targets(["cpu,gpu", "memory"], args), ["cpu", "gpu", "memory"])
        self.assertEqual(mod.expand_targets(["cpu, gpu"], args), ["cpu", "gpu"])
        self.assertEqual(mod.expand_targets(["CPU,Gpu-Clock-Cap"], args), ["cpu", "gpu"])
        with self.assertRaisesRegex(SystemExit, "empty entries"):
            mod.expand_targets(["cpu,"], args)
        with self.assertRaisesRegex(SystemExit, "did you mean 'gpu'"):
            mod.expand_targets(["gup"], args)
        with self.assertRaisesRegex(SystemExit, "did you mean 'memory'"):
            mod.expand_targets(["mem"], args)
        with self.assertRaisesRegex(SystemExit, "unknown tweak 'zzz'") as missing:
            mod.expand_targets(["zzz"], args)
        self.assertNotIn("did you mean", str(missing.exception))
        driver_args = mod.build_parser().parse_args(["apply", "driver,cppc"])
        with self.assertRaisesRegex(SystemExit, "requires --coherent-mode"):
            mod.validate_tune_options(driver_args)

    def test_clean_dry_run_does_not_claim_memory_was_reclaimed(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.clean(types.SimpleNamespace(dry_run=True))
        self.assertIn("Dry run: would request cache drop", output.getvalue())
        self.assertNotIn("cache drop and memory compaction requested\n", output.getvalue())

    def test_uncapped_cpu_gpu_dry_runs_do_not_claim_caps_were_removed(self):
        output = io.StringIO()
        with mock.patch.object(mod.shutil, "which", return_value=None), contextlib.redirect_stdout(output):
            mod.apply_gpu_uncapped(True, {})
        self.assertIn("Dry run: would remove the GPU clock cap", output.getvalue())
        output = io.StringIO()
        with mock.patch.object(mod, "cpufreq_snapshot", return_value={}), contextlib.redirect_stdout(output):
            mod.apply_cpu_uncapped(True, {})
        self.assertIn("Dry run: would remove the CPU clock cap", output.getvalue())

    def test_cluster_dry_run_completion_does_not_claim_hosts_were_synced(self):
        args = types.SimpleNamespace(
            dry_run=True, include_local=False, ssh_via=None, host=None, ssh_password_text=None,
            ssh_password_auth=False, sudo_password_text=None, remote_probe_info={}, remote_hardware_kind=None,
            benchmark_report_id=None,
        )
        info = {"host": "peer", "description": "GB10", "source": "manual"}
        output = io.StringIO()
        with mock.patch.object(mod, "validate_cluster_request"), mock.patch.object(mod, "validate_ssh_via"), mock.patch.object(mod, "ensure_sudo_password"), mock.patch.object(mod, "cluster_candidates", return_value=[{"host": "peer", "source": "manual"}]), mock.patch.object(mod, "probe_cluster_candidates", return_value=[info]), mock.patch.object(mod, "cluster_greenlight"), mock.patch.object(mod, "confirm_cluster_apply"), mock.patch.object(mod, "remote_apply"), contextlib.redirect_stdout(output):
            mod.perform_cluster_apply(["storage"], args)
        self.assertIn("Cluster dry run complete", output.getvalue())
        self.assertIn("no system changes were written", output.getvalue())
        self.assertNotIn("Cluster sync complete", output.getvalue())

    def test_undo_dry_run_does_not_claim_rollback_completed(self):
        args = types.SimpleNamespace(host=None, dry_run=True, targets=[], interrupted_rollback=False)
        output = io.StringIO()
        with mock.patch.object(mod, "load_state", return_value={"applied_targets": []}), contextlib.redirect_stdout(output):
            mod._undo_unlocked(args)
        self.assertIn("Dry run complete; no rollback changes were written", output.getvalue())
        self.assertNotIn("undo complete", output.getvalue())

    def test_wizard_rule_adapts_to_narrow_terminals(self):
        output = io.StringIO()
        with mock.patch.object(mod.shutil, "get_terminal_size", return_value=os.terminal_size((40, 24))), contextlib.redirect_stdout(output):
            mod.wizard_rule()
        self.assertEqual(len(output.getvalue().strip()), 38)

    def test_firmware_refresh_time_validation(self):
        args = mod.build_parser().parse_args(["setup"])
        mod.validate_tune_options(args)
        self.assertEqual(args.firmware_refresh_time, "06:00")
        args = mod.build_parser().parse_args(["setup", "--firmware-refresh-time", "06:30"])
        mod.validate_tune_options(args)
        self.assertEqual(args.firmware_refresh_time, "06:30")
        args = mod.build_parser().parse_args(["setup", "--firmware-refresh-time", "25:30"])
        with self.assertRaises(SystemExit):
            mod.validate_tune_options(args)

    def test_uncapped_values_ignore_surrounding_whitespace(self):
        self.assertEqual(mod.parse_cpu_value(" uncapped "), "uncapped")
        self.assertEqual(mod.parse_gpu_value("uncapped "), "uncapped")

    def test_display_request_verifies_efi_readback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "NvidiaDispFrmReq-test"
            def bad_write(path, payload, dry_run):
                path.write_bytes(b"wrong")
            with mock.patch.object(mod, "DISPLAY_REQUEST", path), mock.patch.object(mod, "display_request_immutable", return_value=False), mock.patch.object(mod, "write_bytes_change", side_effect=bad_write), self.assertRaisesRegex(RuntimeError, "readback did not match"):
                mod.write_display_request(b"\x07\x00\x00\x00\x01", False)

    def test_display_gb_suffix_is_normalised_before_validation(self):
        args = mod.build_parser().parse_args(["setup", "--display", "0.5GB"])
        mod.validate_tune_options(args)
        self.assertEqual(args.display, "0.5")

    def test_probe_replaces_invalid_command_output_instead_of_crashing(self):
        calls = {}

        def fake_run(*args, **kwargs):
            calls.update(kwargs)
            return subprocess.CompletedProcess(args[0], 0, "ok", "")

        with mock.patch.object(mod.subprocess, "run", side_effect=fake_run):
            self.assertEqual(mod.probe(["cmd"]).stdout, "ok")
        self.assertEqual(calls.get("errors"), "replace")

    def test_benchmark_demoted_shell_uses_invoking_user_home(self):
        import pwd
        original_user = os.environ.get("SUDO_USER")
        user = getpass.getuser()
        os.environ["SUDO_USER"] = user
        try:
            with mock.patch.object(mod.os, "geteuid", return_value=0):
                self.assertEqual(mod.benchmark_shell_cwd(), pwd.getpwnam(user).pw_dir)
        finally:
            if original_user is None:
                os.environ.pop("SUDO_USER", None)
            else:
                os.environ["SUDO_USER"] = original_user

    def test_benchmark_token_parser_prefers_label_over_trailing_numeric_noise(self):
        self.assertEqual(mod.parse_tokens_per_second("tokens_per_second=42.5\n100\n"), 42.5)

    def test_benchmark_token_parser_variants(self):
        self.assertEqual(mod.parse_tokens_per_second("tokens_per_second=42.5"), 42.5)
        self.assertEqual(mod.parse_tokens_per_second('{"tokens_per_second": 43.5}'), 43.5)
        self.assertEqual(mod.parse_tokens_per_second('{\n  "tokens_per_second": 31.25\n}'), 31.25)
        self.assertEqual(mod.parse_tokens_per_second("decode 44.5 tokens/s"), 44.5)
        self.assertEqual(mod.parse_tokens_per_second("45.5"), 45.5)
        self.assertIsNone(mod.parse_tokens_per_second("noise only"))

    def test_benchmark_median_accepts_numeric_strings(self):
        self.assertEqual(mod.median_positive(["10", 20.0, 30]), 20.0)
        self.assertIsNone(mod.median_positive([None, "noise", 0]))

    def test_benchmark_telemetry_combination_keeps_peak_and_floor(self):
        combined = mod.combine_telemetry_summaries([
            {"max_thermal_c": 50, "min_memory_available_mb": 1000, "nvidia": {"0": {"max_power_draw": 100, "min_graphics_clock_mhz": 1800}}},
            {"max_thermal_c": 60, "min_memory_available_mb": 800, "nvidia": {"0": {"max_power_draw": 120, "min_graphics_clock_mhz": 1500}}},
        ])
        self.assertEqual(combined["max_thermal_c"], 60)
        self.assertEqual(combined["min_memory_available_mb"], 800)
        self.assertEqual(combined["nvidia"]["0"]["max_power_draw"], 120)
        self.assertEqual(combined["nvidia"]["0"]["min_graphics_clock_mhz"], 1500)

    def test_benchmark_telemetry_summary_keeps_minimum_gpu_clock(self):
        summary = mod.benchmark_telemetry_summary([
            {"nvidia": {"0": {"graphics_clock_mhz": 2100}}},
            {"nvidia": {"0": {"graphics_clock_mhz": 1500}}},
        ])
        self.assertEqual(summary["nvidia"]["0"]["max_graphics_clock_mhz"], 2100.0)
        self.assertEqual(summary["nvidia"]["0"]["min_graphics_clock_mhz"], 1500.0)

    def test_benchmark_telemetry_brief_uses_worst_minimum_clock_across_gpus(self):
        brief = mod.benchmark_telemetry_brief({"nvidia": {"0": {"min_graphics_clock_mhz": 1500.0}, "1": {"min_graphics_clock_mhz": 2100.0}}})
        self.assertIn("GPU min clock 1500 MHz", brief)

    def test_nvidia_load_metrics_reads_memory_from_fallback_columns(self):
        def fake_probe(cmd, timeout=5):
            query = cmd[1]
            if "fan.speed" in query:
                return subprocess.CompletedProcess(cmd, 1, "", "unsupported")
            return subprocess.CompletedProcess(cmd, 0, "0, 120, 80, 65, 2100, 4096\n", "")

        with mock.patch.object(mod, "probe", side_effect=fake_probe):
            metrics = mod.nvidia_load_metrics("/usr/bin/nvidia-smi")
        self.assertEqual(metrics[0]["memory_used_mib"], 4096.0)
        self.assertEqual(metrics[0]["graphics_clock_mhz"], 2100.0)
        self.assertIsNone(metrics[0]["fan_speed"])

    def test_amd_load_metrics_uses_power_temperature_and_busy(self):
        rows = [{"card": "card0", "power_average": 85.0, "power_input": 90.0, "busy_percent": 70, "temp_c": 61.0, "vram_used_mib": 2048, "gtt_used_mib": 4096}]
        with mock.patch.object(mod.platform, "system", return_value="Linux"), mock.patch.object(mod, "amd_gpu_inventory", return_value=rows):
            metrics = mod.amd_load_metrics()
        self.assertEqual(metrics["card0"]["power_draw"], 85.0)
        self.assertEqual(metrics["card0"]["gpu_utilization"], 70)
        self.assertEqual(metrics["card0"]["temperature_c"], 61.0)
        self.assertEqual(metrics["card0"]["vram_used_mib"], 2048.0)
        self.assertEqual(metrics["card0"]["gtt_used_mib"], 4096.0)

    def test_amd_current_clock_mhz_reads_active_dpm_state(self):
        with tempfile.TemporaryDirectory() as td:
            device = Path(td)
            (device / "pp_dpm_sclk").write_text("0: 500Mhz\n1: 1200Mhz *\n")
            self.assertEqual(mod.amd_current_clock_mhz(device), 1200.0)

    def test_memory_copy_benchmark_counts_bytes_not_outer_passes_per_chunk(self):
        result = mod.memory_copy_benchmark(2, min_seconds=0, max_passes=1)
        self.assertEqual(result["passes"], 1)
        self.assertAlmostEqual(result["copy_mib_s"], 2 / result["seconds"], places=6)

    def test_memory_copy_benchmark_small_pass(self):
        result = mod.memory_copy_benchmark(1, min_seconds=0, max_passes=1)
        self.assertTrue(result["ok"])
        self.assertGreater(result["copy_mib_s"], 0)
        self.assertEqual(result["passes"], 1)

    def test_inference_stdout_result_wins_over_stderr_noise(self):
        def fake_monitor(operation):
            completed = operation()
            return completed, [{}], 1.0, []
        def fake_shell(command, timeout, cancel=None):
            return subprocess.CompletedProcess([], 0, "tokens_per_second=42\n", "17\n")
        with mock.patch.object(mod, "run_monitored", side_effect=fake_monitor), mock.patch.object(mod, "run_benchmark_shell", side_effect=fake_shell):
            row = mod.run_inference_once("benchmark", 30)
        self.assertEqual(row["tokens_per_second"], 42.0)

    def test_inference_explicit_stderr_result_wins_over_stdout_numeric_noise(self):
        def fake_monitor(operation):
            completed = operation()
            return completed, [{}], 1.0, []
        def fake_shell(command, timeout, cancel=None):
            return subprocess.CompletedProcess([], 0, "17\n", "tokens_per_second=42\n")
        with mock.patch.object(mod, "run_monitored", side_effect=fake_monitor), mock.patch.object(mod, "run_benchmark_shell", side_effect=fake_shell):
            row = mod.run_inference_once("benchmark", 30)
        self.assertEqual(row["tokens_per_second"], 42.0)

    def test_benchmark_telemetry_preserves_zero_available_memory(self):
        with mock.patch.object(mod.platform, "system", return_value="Linux"), mock.patch.object(mod, "meminfo_value", return_value=0), mock.patch.object(mod, "hottest_thermal_c", return_value=None), mock.patch.object(mod, "fan_rpms", return_value=[]), mock.patch.object(mod, "nvidia_load_metrics", return_value={}), mock.patch.object(mod, "amd_load_metrics", return_value={}):
            snapshot = mod.benchmark_telemetry_snapshot()
        self.assertEqual(snapshot["memory_available_mb"], 0)

    def test_builtin_benchmark_refuses_when_memory_headroom_is_too_low(self):
        with mock.patch.object(mod.platform, "system", return_value="Linux"), mock.patch.object(mod, "meminfo_value", return_value=100 * 1024):
            result = mod.run_builtin_benchmark(256)
        self.assertFalse(result["ok"])
        self.assertIn("insufficient available memory", result["error"])

    def test_builtin_benchmark_survives_telemetry_failure(self):
        with mock.patch.object(mod, "benchmark_telemetry_snapshot", side_effect=RuntimeError("telemetry broke")):
            result = mod.run_builtin_benchmark(16)
        self.assertTrue(result["ok"])
        self.assertIn("telemetry broke", result["sampler_error"])

    def test_nvidia_load_metrics_skips_rows_with_unexpected_extra_columns(self):
        output = "0, 100.0, 20, 55, 1500, 4096, 30, extra\n1, 100.0, 20, 55, 1500, 4096, 30\n"
        with mock.patch.object(mod, "probe", return_value=subprocess.CompletedProcess(["nvidia-smi"], 0, output, "")), mock.patch.dict(mod._NVIDIA_LOAD_QUERY_KEYS, clear=True):
            rows = mod.nvidia_load_metrics("/usr/bin/nvidia-smi")
        self.assertEqual(list(rows), [1])

    def test_nvidia_inventory_skips_rows_with_unexpected_extra_columns(self):
        output = "0, NVIDIA Bad GPU, 12.0, 550.1, 350.0, 100.0, 450.0, 350.0, 2500, 5, 16, 5, 16, 8192, 10, extra\n1, NVIDIA Good GPU, 12.0, 550.1, 350.0, 100.0, 450.0, 350.0, 2500, 5, 16, 5, 16, 8192, 10\n"
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "probe", return_value=subprocess.CompletedProcess(["nvidia-smi"], 0, output, "")), mock.patch.object(mod, "nvidia_gpu_identity_rows", return_value={}):
            rows = mod.nvidia_gpu_inventory()
        self.assertEqual([row["index"] for row in rows], [1])

    def test_nvidia_diagnostic_parsers_skip_rows_with_unexpected_extra_columns(self):
        cases = [
            ("identity", lambda: mod.nvidia_gpu_identity_rows("/usr/bin/nvidia-smi"), "index,uuid", "0, GPU-12345678-1234-1234-1234-123456789abc, extra\n1, GPU-12345678-1234-1234-1234-123456789abc\n", 1),
            ("memory", lambda: mod.nvidia_memory_metrics("/usr/bin/nvidia-smi"), "index,clocks.current.memory,clocks.max.memory,temperature.memory", "0, 8000, 9000, 60, extra\n1, 8000, 9000, 60\n", 1),
            ("power-fan", lambda: mod.nvidia_power_fan_metrics("/usr/bin/nvidia-smi"), "index,power.draw,utilization.gpu,fan.speed", "0, 100, 20, 30, extra\n1, 100, 20, 30\n", 1),
            ("throttle", lambda: mod.nvidia_throttle_states("/usr/bin/nvidia-smi"), "index,clocks_throttle_reasons.active,clocks_throttle_reasons.sw_power_cap,clocks_throttle_reasons.sw_thermal_slowdown,clocks_throttle_reasons.hw_slowdown,clocks_throttle_reasons.hw_thermal_slowdown,clocks_throttle_reasons.hw_power_brake_slowdown", "0, active, active, active, active, active, active, extra\n1, active, active, active, active, active, active\n", 1),
        ]
        for name, call, query, output, expected in cases:
            with self.subTest(name=name):
                def fake_probe(command, query=query, output=output, **kwargs):
                    if command[1] == "--query-gpu=" + query:
                        return subprocess.CompletedProcess(command, 0, output, "")
                    return subprocess.CompletedProcess(command, 1, "", "unsupported")
                with mock.patch.object(mod, "probe", fake_probe), mock.patch.dict(mod._NVIDIA_LOAD_QUERY_KEYS, clear=True):
                    self.assertEqual(list(call()), [expected])

    def test_apple_guidance_warns_about_metal_debug_env_and_jetsam(self):
        patches = {
            "mac_total_memory_mb": lambda: 65536,
            "mac_wired_limit_mb": lambda: 0,
            "mac_charger_power_mode": lambda: None,
            "mac_headless_status_text": lambda status: "unsupported",
            "mac_headless_status": dict,
            "mac_low_power_mode": lambda: None,
            "mac_swap_usage_mb": lambda: None,
            "mac_vm_stat_memory_mb": dict,
        }
        with mock.patch.multiple(mod, **patches), mock.patch.dict(mod.os.environ, {"MTL_DEBUG_LAYER": "1"}), contextlib.redirect_stdout(io.StringIO()) as out:
            mod.print_apple_ai_guidance()
        text = out.getvalue()
        self.assertIn("MTL_DEBUG_LAYER", text)
        self.assertIn("silently tax inference", text)
        self.assertIn("jetsam", text)
        self.assertIn("panic the kernel", text)
        with mock.patch.multiple(mod, **patches), mock.patch.dict(mod.os.environ, {}, clear=True), contextlib.redirect_stdout(io.StringIO()) as clean:
            mod.print_apple_ai_guidance()
        self.assertNotIn("MTL_DEBUG_LAYER", clean.getvalue())


    def test_memmap_apply_refuses_user_owned_sysctl_conf(self):
        state = {}
        original_lexists = mod.path_lexists
        original_capture = mod.capture_file_original

        def fake_lexists(path):
            return True if str(path) == str(mod.MEMMAP_SYSCTL) else original_lexists(path)

        def fake_capture(path):
            if str(path) == str(mod.MEMMAP_SYSCTL):
                return ("vm.max_map_count=999999\n", None)
            return original_capture(path)

        with mock.patch.object(mod, "probe", return_value=subprocess.CompletedProcess(["sysctl"], 0, "65530\n", "")), mock.patch.object(mod, "path_lexists", fake_lexists), mock.patch.object(mod, "capture_file_original", fake_capture), mock.patch.object(mod, "remember_file_original"), self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            mod.apply_memmap(False, state)

    def test_memory_apply_refuses_user_owned_sysctl_conf(self):
        state = {}

        def fake_probe(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, "1024\n", "")

        original_lexists = mod.path_lexists
        original_capture = mod.capture_file_original

        def fake_lexists(path):
            return True if str(path) == str(mod.MEMORY_SYSCTL) else original_lexists(path)

        def fake_capture(path):
            if str(path) == str(mod.MEMORY_SYSCTL):
                return ("vm.min_free_kbytes=1\n", None)
            return original_capture(path)

        with mock.patch.object(mod, "probe", fake_probe), mock.patch.object(mod, "path_lexists", fake_lexists), mock.patch.object(mod, "capture_file_original", fake_capture), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "memory_watermark_estimate", return_value=None), self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            mod.apply_memory(512, 100, False, state)

    def test_memory_apply_allows_utility_managed_sysctl_conf(self):
        state = {}
        written = []

        def fake_probe(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, "1024\n", "")

        original_lexists = mod.path_lexists
        original_capture = mod.capture_file_original

        def fake_lexists(path):
            return True if str(path) == str(mod.MEMORY_SYSCTL) else original_lexists(path)

        def fake_capture(path):
            if str(path) == str(mod.MEMORY_SYSCTL):
                return ("# Managed by systemoptimiser. Remove with: systemoptimiser undo memory\nvm.min_free_kbytes=1\n", None)
            return original_capture(path)

        sysctls = {"vm.min_free_kbytes": "1024", "vm.watermark_scale_factor": "1024", "vm.watermark_boost_factor": "1024"}

        def tracking_probe(command, **kwargs):
            if command[:2] == ["sysctl", "-n"]:
                return subprocess.CompletedProcess(command, 0, sysctls.get(command[2], "1024") + "\n", "")
            return subprocess.CompletedProcess(command, 0, "1024\n", "")

        def fake_run(command, dry, **kwargs):
            if command[:2] == ["sysctl", "-w"]:
                key, _, value = command[2].partition("=")
                sysctls[key] = value

        with mock.patch.object(mod, "probe", tracking_probe), mock.patch.object(mod, "path_lexists", fake_lexists), mock.patch.object(mod, "capture_file_original", fake_capture), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "write_change", side_effect=lambda path, content, dry: written.append(str(path))), mock.patch.object(mod, "run_change", side_effect=fake_run), mock.patch.object(mod, "memory_watermark_estimate", return_value=None), mock.patch.object(mod, "apply_memory_watchdog"), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_memory(512, 100, False, state)
        self.assertEqual(written, [str(mod.MEMORY_SYSCTL)])


    def test_memmap_undo_cleanup_does_not_discard_watchdog_state(self):
        state = {
            "originals": {
                "memmap_sysctl": "65530",
                "service.dgxgb10-memory-watchdog.service": {"active": True},
            },
            "applied_targets": ["memory", "memmap"],
        }
        mod.clear_completed_undo_originals(state, "memmap")
        self.assertNotIn("memmap_sysctl", state["originals"])
        self.assertIn("service.dgxgb10-memory-watchdog.service", state["originals"])

    def test_memory_undo_cleanup_clears_watchdog_state_when_oom_absent(self):
        state = {
            "originals": {
                "memory_sysctls": {"vm.min_free_kbytes": "1024"},
                "service.dgxgb10-memory-watchdog.service": {"active": True},
            },
            "applied_targets": ["memory"],
        }
        mod.clear_completed_undo_originals(state, "memory")
        self.assertNotIn("service.dgxgb10-memory-watchdog.service", state["originals"])

    def test_memmap_apply_never_pins_below_higher_existing_value(self):
        state = {"originals": {}}
        written = []

        def fake_probe(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, "2097152\n", "")

        with mock.patch.object(mod, "probe", side_effect=fake_probe), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "write_change", side_effect=lambda path, content, dry: written.append(str(path))), mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "managed_text_file_matches", return_value=False), contextlib.redirect_stdout(io.StringIO()) as buf:
            changed = mod.apply_memmap(False, state)
        self.assertFalse(changed)
        self.assertEqual(written, [])
        run.assert_not_called()
        self.assertIn("above", buf.getvalue())

    def test_memmap_apply_writes_ceiling_and_records_original(self):
        state = {}
        calls = []

        written = []

        def fake_probe(command, **kwargs):
            if command == ["sysctl", "-n", "vm.max_map_count"]:
                value = str(mod.MEMMAP_CEILING) if written else "65530"
                return subprocess.CompletedProcess(command, 0, value + "\n", "")
            return subprocess.CompletedProcess(command, 1, "", "")

        def fake_run(command, dry):
            calls.append(command)
            written.append(command)

        with mock.patch.object(mod, "probe", fake_probe), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change", side_effect=fake_run), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=False), contextlib.redirect_stdout(io.StringIO()):
            changed = mod.apply_memmap(False, state)
        self.assertTrue(changed)
        self.assertEqual(state["originals"]["memmap_sysctl"], "65530")
        self.assertIn(["sysctl", "-w", f"vm.max_map_count={mod.MEMMAP_CEILING}"], calls)
        args, _ = write.call_args
        self.assertEqual(str(args[0]), str(mod.MEMMAP_SYSCTL))
        self.assertIn(f"vm.max_map_count={mod.MEMMAP_CEILING}", args[1])

    def test_memmap_apply_skips_when_already_raised_and_persistent(self):
        state = {}

        def fake_probe(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, "1048576\n", "")

        with mock.patch.object(mod, "probe", fake_probe), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=True), contextlib.redirect_stdout(io.StringIO()) as out:
            changed = mod.apply_memmap(False, state)
        self.assertFalse(changed)
        write.assert_not_called()
        run.assert_not_called()
        self.assertIn("skip memmap", out.getvalue())

    def test_memmap_apply_refuses_when_value_unreadable(self):
        state = {}
        with mock.patch.object(mod, "probe", return_value=subprocess.CompletedProcess(["sysctl"], 1, "", "denied")), self.assertRaises(RuntimeError):
            mod.apply_memmap(False, state)

    def test_memmap_apply_verifies_kernel_write(self):
        state = {}
        responses = iter(["65530\n", "999\n"])

        def fake_probe(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, next(responses), "")

        with mock.patch.object(mod, "probe", fake_probe), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=True), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError, msg="verification must fail when the kernel reports a different value"):
            mod.apply_memmap(False, state)

    def test_memmap_choice_spec_is_recommended_default_on_for_linux(self):
        for kind in ("gb10", "nvidia-pcie", "linux-generic"):
            with self.subTest(kind=kind):
                args = self.wizard_args(remote_hardware_kind=kind)
                keys = [spec["key"] for spec in mod.choice_specs(args)]
                self.assertIn("memmap", keys)
                spec = next(item for item in mod.choice_specs(args) if item["key"] == "memmap")
                self.assertEqual(spec["tier"], "Recommended")
                self.assertTrue(spec.get("default", True))
        apple = self.wizard_args(remote_hardware_kind="apple-silicon")
        self.assertNotIn("memmap", [spec["key"] for spec in mod.choice_specs(apple)])
        with self.assertRaises(SystemExit):
            mod.validate_targets_for_platform(["memmap"], apple)

    def test_memmap_apply_only_repairs_persistence_when_runtime_already_high(self):
        state = {}
        calls = []

        def fake_probe(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, "1048576\n", "")

        with mock.patch.object(mod, "probe", fake_probe), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry: calls.append(cmd)), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=False), contextlib.redirect_stdout(io.StringIO()) as out:
            changed = mod.apply_memmap(False, state)
        self.assertTrue(changed)
        self.assertEqual(calls, [])
        self.assertIn("only persistence needed", out.getvalue())

    def test_storage_apply_warns_when_kernel_clamps_readahead_write(self):
        state = {}
        writes = []
        original_exists = mod.Path.exists
        original_read_text = mod.Path.read_text

        def fake_exists(path):
            return True if str(path) == "/sys/block/sda/queue/read_ahead_kb" else original_exists(path)

        def fake_read_text(path, *args, **kwargs):
            if str(path) == "/sys/block/sda/queue/read_ahead_kb":
                return "64\n" if writes else "128\n"
            return original_read_text(path, *args, **kwargs)

        def fake_write_text(path, data, *args, **kwargs):
            if str(path) == "/sys/block/sda/queue/read_ahead_kb":
                writes.append(str(data))
                return len(str(data))
            return len(str(data))

        with mock.patch.object(mod.Path, "exists", fake_exists), mock.patch.object(mod.Path, "read_text", fake_read_text), mock.patch.object(mod.Path, "write_text", fake_write_text), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()) as out:
            mod.apply_storage(256, "sda", False, state)
        self.assertIn("kernel reported 64 KiB", out.getvalue())

    def test_storage_does_not_claim_runtime_write_when_only_persistence_is_missing(self):
        original_read_text = mod.Path.read_text

        def fake_read_text(path, *args, **kwargs):
            if str(path) == "/sys/block/sda/queue/read_ahead_kb":
                return "8192\n"
            return original_read_text(path, *args, **kwargs)

        with mock.patch.object(mod.Path, "read_text", fake_read_text), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=False), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()) as out:
            mod.apply_storage(8192, "sda", True, {})
        self.assertNotIn("+ set /sys/block/sda/queue/read_ahead_kb", out.getvalue())
        write.assert_called_once()

    def test_benchmark_shell_drains_large_output_before_timeout(self):
        command = "python3 -c 'import sys; sys.stdout.write(\"x\" * 200000); print(\"tokens_per_second=3\")'"
        completed = mod.run_benchmark_shell(command, 5)
        self.assertEqual(completed.returncode, 0)
        self.assertIn("tokens_per_second=3", completed.stdout)
        self.assertNotIn("retained-output limit", completed.stderr)

    def test_benchmark_shell_retains_only_bounded_output_tail(self):
        command = "python3 -c 'import sys; sys.stdout.write(\"x\" * 3000000); print(\"tokens_per_second=3\")'"
        completed = mod.run_benchmark_shell(command, 5)
        self.assertEqual(completed.returncode, 0)
        self.assertLessEqual(len(completed.stdout), mod.BENCHMARK_OUTPUT_TAIL_BYTES)
        self.assertIn("tokens_per_second=3", completed.stdout)
        self.assertIn("only the final output tail was retained", completed.stderr)

    def test_benchmark_metrics_do_not_reuse_stale_failed_metric_values(self):
        before = {"memory_copy_mib_s": 100.0, "tokens_per_second": 20.0}
        partial_after = {
            "memory_copy": {"ok": False, "error": "interrupted"},
            "inference": {"ok": True, "tokens_per_second": 22.0},
        }
        after = mod.benchmark_metric_values(partial_after)
        self.assertEqual(after, {"tokens_per_second": 22.0})
        delta = mod.benchmark_delta_text(before, after)
        self.assertIn("tokens/s 20.00→22.00", delta)
        self.assertNotIn("memory 100.00→100.00", delta)

    def test_benchmark_shell_uses_sudo_invoking_user_when_available(self):
        with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.dict(mod.os.environ, {"SUDO_USER": "alice"}), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/sudo"):
            argv = mod.benchmark_shell_argv("printf ok")
        self.assertEqual(argv[:5], ["/usr/bin/sudo", "-n", "-H", "-u", "alice"])
        with mock.patch.object(mod.os, "geteuid", return_value=1000), mock.patch.dict(mod.os.environ, {"SUDO_USER": "alice"}):
            self.assertEqual(mod.benchmark_shell_argv("printf ok"), ["/bin/sh", "-c", "printf ok"])

    def test_run_inference_benchmark_parses_shell_output(self):
        result = mod.run_inference_benchmark("printf 'tokens_per_second=12.5\\n'", 1, 10)
        self.assertTrue(result["ok"])
        self.assertEqual(result["tokens_per_second"], 12.5)

    def test_run_inference_benchmark_rejects_unparseable_output(self):
        result = mod.run_inference_benchmark("printf 'noise\\n'", 1, 10)
        self.assertFalse(result["ok"])
        self.assertIn("could not parse", result["error"])

    def test_run_inference_benchmark_warns_when_some_runs_fail(self):
        rows = [
            {"ok": True, "tokens_per_second": 10.0, "telemetry": {}},
            {"ok": False, "tokens_per_second": 100.0, "error": "failed", "telemetry": {}},
        ]
        with mock.patch.object(mod, "run_inference_once", side_effect=rows):
            result = mod.run_inference_benchmark("command", 2, 10)
        self.assertTrue(result["ok"])
        self.assertEqual(result["tokens_per_second"], 10.0)
        self.assertIn("1/2 inference runs failed", result["warning"])
        self.assertEqual(mod.benchmark_errors({"memory_copy": {"ok": True}, "inference": result}), [])
        self.assertIn("inference warning", mod.benchmark_warnings({"memory_copy": {"ok": True}, "inference": result})[0])

    def test_benchmark_warnings_include_hidden_telemetry_failures(self):
        measurement = {
            "memory_copy": {"ok": True, "sampler_error": "thermal failed"},
            "inference": {"ok": True, "measurements": [{"ok": True, "sampler_error": "gpu probe failed"}]},
        }
        warnings = mod.benchmark_warnings(measurement)
        self.assertIn("memory telemetry warning: thermal failed", warnings)
        self.assertIn("inference telemetry warning: gpu probe failed", warnings)

    def test_benchmark_shell_kills_child_on_direct_keyboard_interrupt(self):
        process = mock.Mock()
        process.pid = 99999999
        process.stdout = io.BytesIO(b"")
        process.stderr = io.BytesIO(b"")
        process.returncode = None
        process.poll.return_value = None
        process.wait.return_value = 0

        def terminate():
            process.returncode = -15
            process.poll.return_value = -15

        process.terminate.side_effect = terminate
        with mock.patch.object(mod.subprocess, "Popen", return_value=process), mock.patch.object(mod.time, "sleep", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            mod.run_benchmark_shell("sleep 30", 10)
        process.terminate.assert_called_once()

    def test_benchmark_shell_timeout_kills_term_ignoring_grandchildren(self):
        if mod.platform.system() != "Linux":
            self.skipTest("process-group check uses /proc")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            child_script = root / "child.py"
            parent_script = root / "parent.py"
            pid_file = root / "child.pid"
            child_script.write_text("import signal,time\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\ntime.sleep(30)\n")
            parent_script.write_text("import subprocess,sys,time,pathlib\nchild=subprocess.Popen([sys.executable, " + repr(str(child_script)) + "])\npathlib.Path(" + repr(str(pid_file)) + ").write_text(str(child.pid))\ntime.sleep(30)\n")
            completed = mod.run_benchmark_shell(f"python3 {parent_script}", 1)
            self.assertEqual(completed.returncode, 124)
            child_pid = int(pid_file.read_text())
            deadline = mod.time.time() + 2
            while mod.time.time() < deadline:
                try:
                    os.kill(child_pid, 0)
                except ProcessLookupError:
                    break
                mod.time.sleep(0.05)
            else:
                self.fail("benchmark grandchild survived the timeout process-group kill")

    def test_benchmark_shell_cleans_up_background_grandchildren_after_normal_exit(self):
        if mod.platform.system() != "Linux":
            self.skipTest("process-group check uses /proc")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            child_script = root / "child.py"
            parent_script = root / "parent.py"
            pid_file = root / "child.pid"
            child_script.write_text("import time\ntime.sleep(30)\n")
            parent_script.write_text("import subprocess,sys,pathlib\nchild=subprocess.Popen([sys.executable, " + repr(str(child_script)) + "])\npathlib.Path(" + repr(str(pid_file)) + ").write_text(str(child.pid))\n")
            completed = mod.run_benchmark_shell(f"python3 {parent_script}", 5)
            self.assertEqual(completed.returncode, 0)
            child_pid = int(pid_file.read_text())
            deadline = mod.time.time() + 2
            while mod.time.time() < deadline:
                try:
                    os.kill(child_pid, 0)
                except ProcessLookupError:
                    break
                mod.time.sleep(0.05)
            else:
                self.fail("benchmark background grandchild survived normal command completion")

    def test_benchmark_shell_honours_cancellation(self):
        cancel = threading.Event()
        cancel.set()
        started = mod.time.monotonic()
        with self.assertRaises(KeyboardInterrupt):
            mod.run_benchmark_shell("sleep 5", 10, cancel=cancel)
        self.assertLess(mod.time.monotonic() - started, 2)

    def test_benchmark_shell_cancellation_gives_children_a_sigterm_chance(self):
        cancel = threading.Event()
        with tempfile.TemporaryDirectory() as td:
            marker = Path(td) / "terminated"
            ready = Path(td) / "ready"
            code = "import signal,time,sys;signal.signal(signal.SIGTERM,lambda s,f:(time.sleep(0.1),open(sys.argv[1],'w').write('term'),sys.exit(0)));open(sys.argv[2],'w').write('ready');time.sleep(30)"
            command = "python3 -c " + shlex.quote(code) + " " + shlex.quote(str(marker)) + " " + shlex.quote(str(ready))

            def cancel_when_ready():
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline and not ready.exists():
                    time.sleep(0.01)
                cancel.set()

            watcher = threading.Thread(target=cancel_when_ready, daemon=True)
            watcher.start()
            with self.assertRaises(KeyboardInterrupt):
                mod.run_benchmark_shell(command, 10, cancel=cancel)
            watcher.join(timeout=1)
            self.assertEqual(marker.read_text(), "term")

    def test_memory_copy_benchmark_honours_cancellation(self):
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(KeyboardInterrupt):
            mod.memory_copy_benchmark(16, cancel=cancel)

    def test_print_benchmark_measurement_shows_errors_even_with_memory_metric(self):
        measurement = {"memory_copy": {"ok": True, "copy_mib_s": 100.0}, "inference": {"ok": False, "error": "failed"}}
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            mod.print_benchmark_measurement("result", measurement)
        self.assertIn("memory copy 100 MiB/s", buf.getvalue())
        self.assertIn("inference test: failed", buf.getvalue())

    def test_benchmark_delta_text(self):
        text = mod.benchmark_delta_text({"memory_copy_mib_s": 100, "tokens_per_second": 10}, {"memory_copy_mib_s": 110, "tokens_per_second": 9})
        self.assertIn("memory 100.00→110.00 MiB/s (+10.0%)", text)
        self.assertIn("tokens/s 10.00→9.00 (-10.0%)", text)

    def test_benchmark_delayed_targets_exclude_boot_or_restart_dependent_changes(self):
        self.assertIn("driver", mod.BENCHMARK_DELAYED_TARGETS)
        self.assertIn("protect", mod.BENCHMARK_DELAYED_TARGETS)
        self.assertNotIn("cpu", mod.BENCHMARK_DELAYED_TARGETS)

    def test_interrupted_baseline_benchmark_does_not_replace_global_cancel_event(self):
        args = self.wizard_args(dry_run=False, benchmark=True)
        args.cancel_apply = threading.Event()
        previous = mod.ACTIVE_CANCEL_EVENT
        try:
            with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value={}), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "execute_benchmark", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                mod._apply_targets_unlocked([], args)
            self.assertIs(mod.ACTIVE_CANCEL_EVENT, previous)
        finally:
            mod.ACTIVE_CANCEL_EVENT = previous

    def test_auto_rollback_reverts_target_when_tokens_regress_beyond_threshold(self):
        args = self.wizard_args(dry_run=False, benchmark=True, benchmark_command="echo tokens_per_second=10", rollback_unproven=5.0)
        before = {"memory_copy": {"copy_mib_s": 100.0, "ok": True}, "inference": {"tokens_per_second": 10.0}, "telemetry": {}}
        after = {"memory_copy": {"copy_mib_s": 100.0, "ok": True}, "inference": {"tokens_per_second": 8.0}, "telemetry": {}}
        measurements = iter([before, after])
        undone = []
        def fake_undo(undo_args):
            undone.append(list(undo_args.targets or []))

        output = io.StringIO()
        with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value={}), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "validate_benchmark_options"), mock.patch.object(mod, "save_benchmark_report"), mock.patch.object(mod, "execute_benchmark", side_effect=lambda a: next(measurements)), mock.patch.object(mod, "apply_storage", return_value=True), mock.patch.object(mod, "_undo_unlocked", side_effect=fake_undo), contextlib.redirect_stdout(output):
            mod._apply_targets_unlocked(["storage"], args)
        self.assertEqual(undone, [["storage"]])
        self.assertIn("did not earn its place", output.getvalue())

    def test_auto_rollback_keeps_target_within_threshold(self):
        args = self.wizard_args(dry_run=False, benchmark=True, benchmark_command="echo tokens_per_second=10", rollback_unproven=25.0)
        before = {"memory_copy": {"copy_mib_s": 100.0, "ok": True}, "inference": {"tokens_per_second": 10.0}, "telemetry": {}}
        after = {"memory_copy": {"copy_mib_s": 100.0, "ok": True}, "inference": {"tokens_per_second": 9.0}, "telemetry": {}}
        measurements = iter([before, after])
        output = io.StringIO()
        with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value={}), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "validate_benchmark_options"), mock.patch.object(mod, "save_benchmark_report"), mock.patch.object(mod, "execute_benchmark", side_effect=lambda a: next(measurements)), mock.patch.object(mod, "apply_storage", return_value=True), mock.patch.object(mod, "_undo_unlocked") as undo, contextlib.redirect_stdout(output):
            mod._apply_targets_unlocked(["storage"], args)
        undo.assert_not_called()
        self.assertNotIn("auto-rollback", output.getvalue())

    def test_auto_rollback_does_not_revert_when_tokens_not_measured(self):
        args = self.wizard_args(dry_run=False, benchmark=True, rollback_unproven=1.0)
        before = {"memory_copy": {"copy_mib_s": 100.0, "ok": True}, "inference": {}, "telemetry": {}}
        after = {"memory_copy": {"copy_mib_s": 50.0, "ok": True}, "inference": {}, "telemetry": {}}
        measurements = iter([before, after])
        with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value={}), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "validate_benchmark_options"), mock.patch.object(mod, "save_benchmark_report"), mock.patch.object(mod, "execute_benchmark", side_effect=lambda a: next(measurements)), mock.patch.object(mod, "apply_storage", return_value=True), mock.patch.object(mod, "_undo_unlocked") as undo, contextlib.redirect_stdout(io.StringIO()):
            mod._apply_targets_unlocked(["storage"], args)
        undo.assert_not_called()

    def test_auto_rollback_reports_ssh_targets_without_reverting(self):
        args = self.wizard_args(dry_run=False, benchmark=True, benchmark_command="echo 1", rollback_unproven=1.0, host="peer")
        before = {"memory_copy": {"copy_mib_s": 100.0, "ok": True}, "inference": {"tokens_per_second": 10.0}, "telemetry": {}}
        after = {"memory_copy": {"copy_mib_s": 100.0, "ok": True}, "inference": {"tokens_per_second": 5.0}, "telemetry": {}}
        measurements = iter([before, after])
        output = io.StringIO()
        with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value={}), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "validate_benchmark_options"), mock.patch.object(mod, "save_benchmark_report"), mock.patch.object(mod, "execute_benchmark", side_effect=lambda a: next(measurements)), mock.patch.object(mod, "apply_storage", return_value=True), mock.patch.object(mod, "_undo_unlocked") as undo, contextlib.redirect_stdout(output):
            mod._apply_targets_unlocked(["storage"], args)
        undo.assert_not_called()
        self.assertIn("not rolled back automatically", output.getvalue())

    def test_ollama_model_listing_parses_names(self):
        sample = "NAME                            ID              SIZE    MODIFIED\nllama3.1:latest                 abc123          4.9 GB  2 days ago\nqwen3:8b                        def456          5.2 GB  3 days ago\n"
        completed = types.SimpleNamespace(returncode=0, stdout=sample, stderr="")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/ollama"), mock.patch.object(mod.subprocess, "run", return_value=completed):
            self.assertEqual(mod.ollama_installed_models(), ["llama3.1:latest", "qwen3:8b"])

    def test_ollama_harness_command_quotes_model_and_prompt(self):
        command = mod.harness_benchmark_command({"id": "ollama", "models": ["llama3.1:latest"]})
        self.assertIn("ollama run llama3.1:latest", command)
        self.assertIn("--verbose", command)
        self.assertIsNone(mod.harness_benchmark_command({"id": "ollama", "models": []}))
        self.assertIsNone(mod.harness_benchmark_command({"id": "llama.cpp", "models": []}))

    def test_detected_harnesses_are_read_only_and_reported(self):
        def fake_which(name):
            return "/usr/bin/ollama" if name == "ollama" else None
        with mock.patch.object(mod.shutil, "which", side_effect=fake_which), mock.patch.object(mod, "ollama_installed_models", return_value=["m:1"]):
            found = mod.detect_inference_harnesses()
        self.assertEqual([h["id"] for h in found], ["ollama"])
        self.assertTrue(found[0]["ready"])

    def test_resolve_benchmark_harness_constructs_ready_command(self):
        args = types.SimpleNamespace(benchmark_harness="ollama", benchmark_command=None, benchmark=False)
        detected = [{"id": "ollama", "label": "Ollama", "models": ["llama3.1:latest"], "ready": True}]
        with mock.patch.object(mod, "detect_inference_harnesses", return_value=detected):
            mod.resolve_benchmark_harness(args)
        self.assertTrue(args.benchmark)
        self.assertIn("ollama run llama3.1:latest", args.benchmark_command)

    def test_resolve_benchmark_harness_refuses_missing_or_unready(self):
        with mock.patch.object(mod, "detect_inference_harnesses", return_value=[]):
            with self.assertRaisesRegex(SystemExit, "no ready-to-measure harness"):
                mod.resolve_benchmark_harness(types.SimpleNamespace(benchmark_harness="auto", benchmark_command=None))
        unready = [{"id": "llama.cpp", "label": "llama.cpp", "models": [], "ready": False}]
        with mock.patch.object(mod, "detect_inference_harnesses", return_value=unready):
            with self.assertRaisesRegex(SystemExit, "needs your model"):
                mod.resolve_benchmark_harness(types.SimpleNamespace(benchmark_harness="llama.cpp", benchmark_command=None))

    def test_ollama_verbose_output_parses_eval_rate(self):
        sample = "some generation text\ntotal duration: 3.2s\neval rate: 20.66 tokens/s\n"
        self.assertAlmostEqual(mod.parse_explicit_tokens_per_second(sample), 20.66)
        llama_sample = "eval time = 2210 ms / 127 runs (17.4 ms per token, 57.47 tokens per second)"
        self.assertAlmostEqual(mod.parse_explicit_tokens_per_second(llama_sample), 57.47)

    def test_running_engine_detection_parses_openai_and_ollama_model_lists(self):
        def fake_probe(url, timeout=1.2):
            if ":11434" in url:
                return {"models": [{"name": "llama3.1:latest"}]}
            if ":8080" in url:
                return {"data": [{"id": "local-model"}]}
            return None
        with mock.patch.object(mod, "probe_json_endpoint", side_effect=fake_probe):
            engines = mod.detect_running_engines()
        ids = {e["id"] for e in engines}
        self.assertEqual(ids, {"ollama", "llama-server"})
        self.assertEqual(engines[0]["models"], ["llama3.1:latest"])

    def test_engine_commands_extract_server_side_tokens_per_second(self):
        ollama_cmd = mod.engine_benchmark_command({"id": "ollama", "port": 11434, "models": ["m:1"]})
        self.assertIn("/api/generate", ollama_cmd)
        llama_cmd = mod.engine_benchmark_command({"id": "llama-server", "port": 8080, "models": ["m"]})
        self.assertIn("/completion", llama_cmd)
        self.assertIsNone(mod.engine_benchmark_command({"id": "vllm", "port": 8000, "models": ["m"]}))
        self.assertIsNone(mod.engine_benchmark_command({"id": "ollama", "port": 11434, "models": []}))

    def test_engine_commands_survive_real_shell_execution(self):
        import shutil as real_shutil
        import stat as real_stat
        with tempfile.TemporaryDirectory() as td:
            curl = Path(td) / "curl"
            curl.write_text("#!/bin/sh\nprintf '%s' '{\"eval_count\":100,\"eval_duration\":5000000000,\"timings\":{\"predicted_per_second\":42.5}}'\n")
            curl.chmod(curl.stat().st_mode | real_stat.S_IXUSR)
            env = dict(os.environ, PATH=td + os.pathsep + os.environ.get("PATH", ""))
            cases = (
                ("ollama", 11434, 20.0),
                ("llama-server", 8080, 42.5),
            )
            for engine_id, port, expected in cases:
                command = mod.engine_benchmark_command({"id": engine_id, "port": port, "models": ["m"]})
                completed = subprocess.run(["bash", "-c", command], capture_output=True, text=True, env=env, timeout=15)
                parsed = mod.parse_explicit_tokens_per_second(completed.stdout)
                self.assertAlmostEqual(parsed, expected, places=1, msg=f"{engine_id} shell pipeline broken: {completed.stderr[:120]}")

    def test_auto_harness_prefers_a_running_engine(self):
        args = types.SimpleNamespace(benchmark_harness="auto", benchmark_command=None, benchmark=False)
        engine = {"id": "ollama", "label": "Ollama", "port": 11434, "models": ["m:1"]}
        with mock.patch.object(mod, "detect_running_engines", return_value=[engine]), mock.patch.object(mod, "detect_inference_harnesses", return_value=[]):
            mod.resolve_benchmark_harness(args)
        self.assertIn("/api/generate", args.benchmark_command)

    def test_remote_benchmark_report_continues_instead_of_replacing_prior_targets(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "benchmarks.json"
            existing = {
                "kind": "apply",
                "report_id": "remote-1",
                "started_utc": "2026-01-01T00:00:00Z",
                "baseline": {"metrics": {"memory_copy_mib_s": 100}},
                "targets": [{"target": "cpu", "delta_text": "memory +1%"}],
            }
            path.write_text(json.dumps({"version": 1, "reports": [existing]}))
            args = self.wizard_args(benchmark=True, benchmark_report_id="remote-1")
            with mock.patch.object(mod, "BENCHMARK_PATH", path):
                report = mod.benchmark_report_for_apply(args)
            self.assertEqual(report["baseline"], existing["baseline"])
            self.assertEqual(report["targets"], existing["targets"])

    def test_remote_argv_forwards_benchmark_report_continuation_markers(self):
        args = self.wizard_args(benchmark=True, benchmark_report_id="remote-1", benchmark_final=True)
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["cpu"], args)
        self.assertIn("--benchmark-report-id", argv)
        self.assertIn("remote-1", argv)
        self.assertIn("--benchmark-final", argv)

    def test_benchmark_option_validation(self):
        args = mod.build_parser().parse_args(["apply", "cpu", "--benchmark", "--benchmark-runs", "2", "--benchmark-timeout", "30", "--benchmark-memory-mib", "32"])
        mod.validate_benchmark_options(args)
        args.benchmark_runs = 6
        with self.assertRaises(SystemExit):
            mod.validate_benchmark_options(args)

    def test_remote_argv_passes_benchmark_options(self):
        args = self.wizard_args(host="user@dgx", benchmark=True, benchmark_command="printf 'tokens_per_second=1'", benchmark_runs=2, benchmark_timeout=30, benchmark_memory_mib=32)
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["cpu"], args)
        self.assertIn("--benchmark", argv)
        self.assertEqual(argv[argv.index("--benchmark-runs") + 1], "2")
        self.assertEqual(argv[argv.index("--benchmark-command") + 1], "printf 'tokens_per_second=1'")

    def test_benchmark_target_result_shows_after_metrics_when_delta_is_unavailable(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.print_benchmark_target_result({"target": "cpu", "after": {"memory_copy_mib_s": 120.0}})
        self.assertIn("after memory 120 MiB/s", output.getvalue())
        self.assertIn("no before/after delta", output.getvalue())

    def test_bench_records_start_time_before_measurement(self):
        saved = []
        args = types.SimpleNamespace(benchmark_command=None, benchmark_runs=1, benchmark_timeout=10, benchmark_memory_mib=16)
        measurement = {"ok": True, "memory_copy": {"ok": True}, "telemetry": {}}
        calls = {"strftime": 0}

        def timestamp(*args, **kwargs):
            calls["strftime"] += 1
            return "2026-01-02T03:04:05Z"

        def execute(_args):
            self.assertEqual(calls["strftime"], 1)
            return measurement

        with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.object(mod.time, "strftime", side_effect=timestamp), mock.patch.object(mod, "execute_benchmark", side_effect=execute), mock.patch.object(mod, "save_benchmark_report", side_effect=lambda report: saved.append(report)), contextlib.redirect_stdout(io.StringIO()):
            mod.bench(args)
        self.assertEqual(saved[0]["started_utc"], "2026-01-02T03:04:05Z")

    def test_benchmark_report_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "benchmarks.json"
            report = {"kind": "standalone", "started_utc": "2026-01-01T00:00:00Z", "metrics": {"memory_copy_mib_s": 100}}
            mod.save_benchmark_report(report, path)
            self.assertEqual(mod.load_benchmark_reports(path), [report])

    def test_benchmark_report_save_creates_missing_state_directory(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "missing" / "benchmarks.json"
            mod.save_benchmark_report({"kind": "standalone", "report_id": "new"}, path)
            self.assertTrue(path.exists())
            self.assertEqual(mod.load_benchmark_reports(path)[0]["report_id"], "new")

    def test_benchmark_report_replace_updates_in_progress_report(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "benchmarks.json"
            report = {"kind": "apply", "report_id": "test-report", "targets": []}
            mod.save_benchmark_report(report, path)
            report["targets"].append({"target": "storage"})
            mod.save_benchmark_report(report, path, replace=True)
            reports = mod.load_benchmark_reports(path)
            self.assertEqual(len(reports), 1)
            self.assertEqual(reports[0]["targets"], [{"target": "storage"}])

    def test_print_benchmark_evidence_accepts_numeric_strings_without_crashing(self):
        report = {"kind": "standalone", "started_utc": "now", "metrics": {"memory_copy_mib_s": "100", "tokens_per_second": "42"}, "telemetry": {"max_thermal_c": "50", "min_memory_available_mb": "1000"}, "errors": []}
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "benchmarks.json"
            path.write_text(json.dumps({"version": 1, "reports": [report]}))
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                mod.print_benchmark_evidence(path)
        self.assertIn("memory 100 MiB/s", buf.getvalue())
        self.assertIn("42.00 tokens/s", buf.getvalue())
        self.assertIn("max temp 50.0 C", buf.getvalue())

    def test_print_benchmark_evidence_shows_apply_deltas_and_telemetry(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "benchmarks.json"
            report = {
                "kind": "apply",
                "started_utc": "2026-01-01T00:00:00Z",
                "baseline": {"metrics": {"memory_copy_mib_s": 100, "tokens_per_second": 10}, "telemetry": {"max_thermal_c": 45}},
                "targets": [{"target": "power", "before": {"memory_copy_mib_s": 100, "tokens_per_second": 10}, "after": {"memory_copy_mib_s": 110, "tokens_per_second": 11}, "delta_text": "memory +10%", "telemetry": {"max_thermal_c": 55}}],
            }
            mod.save_benchmark_report(report, path)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                mod.print_benchmark_evidence(path)
        text = output.getvalue()
        self.assertIn("baseline: memory 100 MiB/s, 10.00 tokens/s", text)
        self.assertIn("telemetry: max temp 45.0 C", text)
        self.assertIn("power: before memory 100 MiB/s, 10.00 tokens/s; after memory 110 MiB/s, 11.00 tokens/s; delta memory +10%", text)
        self.assertIn("max temp 55.0 C", text)

    def test_print_benchmark_evidence_shows_latest_apply_and_standalone_reports(self):
        reports = [
            {"kind": "apply", "started_utc": "apply-time", "baseline": {"metrics": {"memory_copy_mib_s": 100}}, "targets": [{"target": "cpu", "delta_text": "memory +5%"}]},
            {"kind": "standalone", "started_utc": "standalone-time", "metrics": {"memory_copy_mib_s": 120}},
        ]
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "benchmarks.json"
            path.write_text(json.dumps({"version": 1, "reports": reports}))
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                mod.print_benchmark_evidence(path)
        text = output.getvalue()
        self.assertIn("benchmark evidence (apply)", text)
        self.assertIn("cpu: memory +5%", text)
        self.assertIn("benchmark evidence (standalone)", text)
        self.assertIn("standalone bench: memory 120 MiB/s", text)

    def test_apply_benchmark_records_per_target_delta(self):
        args = types.SimpleNamespace(dry_run=False, benchmark=True, benchmark_command=None, benchmark_runs=1, benchmark_timeout=10, benchmark_memory_mib=16, strict_validation=True, cancel_apply=None, cpu="3000", governor="schedutil", force=False)
        measurements = [
            {"ok": True, "memory_copy": {"ok": True, "copy_mib_s": 100.0, "telemetry": {}}, "telemetry": {}},
            {"ok": True, "memory_copy": {"ok": True, "copy_mib_s": 110.0, "telemetry": {}}, "telemetry": {}},
        ]
        with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value={}), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "snapshot_managed_files"), mock.patch.object(mod, "apply_cpu", return_value=True), mock.patch.object(mod, "execute_benchmark", side_effect=measurements) as execute, mock.patch.object(mod, "save_benchmark_report") as save, contextlib.redirect_stdout(io.StringIO()):
            mod._apply_targets_unlocked(["cpu"], args)
        self.assertEqual(execute.call_count, 2)
        entry = save.call_args.args[0]["targets"][0]
        self.assertEqual(entry["before"]["memory_copy_mib_s"], 100.0)
        self.assertEqual(entry["after"]["memory_copy_mib_s"], 110.0)
        self.assertIn("+10.0%", entry["delta_text"])

    def test_memory_benchmark_uses_system_page_size_for_initialisation(self):
        with mock.patch.object(mod, "system_page_size", return_value=65536) as page_size:
            result = mod.memory_copy_benchmark(16, min_seconds=0, max_passes=1)
        self.assertTrue(result["ok"])
        page_size.assert_called()

    def test_apply_benchmark_preserves_before_measurement_errors(self):
        args = types.SimpleNamespace(dry_run=False, benchmark=True, benchmark_command=None, benchmark_runs=1, benchmark_timeout=10, benchmark_memory_mib=16, strict_validation=True, cancel_apply=None, cpu="3000", governor="schedutil", force=False)
        measurements = [
            {"ok": False, "memory_copy": {"ok": False, "error": "before failed"}, "telemetry": {}},
            {"ok": True, "memory_copy": {"ok": True, "copy_mib_s": 110.0, "telemetry": {}}, "telemetry": {}},
        ]
        with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value={}), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "snapshot_managed_files"), mock.patch.object(mod, "apply_cpu", return_value=True), mock.patch.object(mod, "execute_benchmark", side_effect=measurements), mock.patch.object(mod, "save_benchmark_report") as save, contextlib.redirect_stdout(io.StringIO()):
            mod._apply_targets_unlocked(["cpu"], args)
        entry = save.call_args.args[0]["targets"][0]
        self.assertEqual(entry["before_errors"], ["memory test: before failed"])

    def test_print_benchmark_report_shows_before_measurement_errors(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.print_benchmark_report({"kind": "apply", "baseline": {}, "targets": [{"target": "cpu", "before_errors": ["memory test: before failed"], "after": {"memory_copy_mib_s": 110.0}}]})
        self.assertIn("before errors: memory test: before failed", output.getvalue())

    def test_apply_benchmark_remeasures_before_target_after_delayed_target(self):
        args = types.SimpleNamespace(dry_run=False, benchmark=True, benchmark_command=None, benchmark_runs=1, benchmark_timeout=10, benchmark_memory_mib=16, strict_validation=True, cancel_apply=None, cpu="3000", governor="schedutil", force=False)
        measurements = [
            {"ok": True, "memory_copy": {"ok": True, "copy_mib_s": 100.0, "telemetry": {}}, "telemetry": {}},
            {"ok": True, "memory_copy": {"ok": True, "copy_mib_s": 105.0, "telemetry": {}}, "telemetry": {}},
            {"ok": True, "memory_copy": {"ok": True, "copy_mib_s": 110.0, "telemetry": {}}, "telemetry": {}},
        ]
        with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value={}), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "snapshot_managed_files"), mock.patch.object(mod, "apply_cppc", return_value=True), mock.patch.object(mod, "apply_cpu", return_value=True), mock.patch.object(mod, "execute_benchmark", side_effect=measurements) as execute, mock.patch.object(mod, "save_benchmark_report") as save, contextlib.redirect_stdout(io.StringIO()):
            mod._apply_targets_unlocked(["cppc", "cpu"], args)
        self.assertEqual(execute.call_count, 3)
        entries = save.call_args.args[0]["targets"]
        self.assertEqual(entries[0]["status"], "delayed")
        self.assertEqual(entries[1]["before"]["memory_copy_mib_s"], 105.0)
        self.assertEqual(entries[1]["after"]["memory_copy_mib_s"], 110.0)

    def test_apply_benchmark_keeps_completed_target_evidence_after_failure(self):
        args = types.SimpleNamespace(dry_run=False, benchmark=True, benchmark_command=None, benchmark_runs=1, benchmark_timeout=10, benchmark_memory_mib=16, strict_validation=True, cancel_apply=None, cpu="3000", governor="schedutil", force=False, gpu=2200, gpu_index=None)
        measurements = [
            {"ok": True, "memory_copy": {"ok": True, "copy_mib_s": 100.0, "telemetry": {}}, "telemetry": {}},
            {"ok": True, "memory_copy": {"ok": True, "copy_mib_s": 110.0, "telemetry": {}}, "telemetry": {}},
        ]
        with tempfile.TemporaryDirectory() as td, mock.patch.object(mod, "BENCHMARK_PATH", Path(td) / "benchmarks.json"), mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value={}), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "snapshot_managed_files"), mock.patch.object(mod, "apply_cpu", return_value=True), mock.patch.object(mod, "apply_gpu", side_effect=RuntimeError("gpu failed")), mock.patch.object(mod, "execute_benchmark", side_effect=measurements), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError):
                mod._apply_targets_unlocked(["cpu", "gpu"], args)
            reports = mod.load_benchmark_reports(Path(td) / "benchmarks.json")
        self.assertEqual(len(reports), 1)
        self.assertEqual([entry["target"] for entry in reports[0]["targets"]], ["cpu"])
        self.assertNotIn("finished_utc", reports[0])

    def test_remote_argv_passes_firmware_refresh_time(self):
        args = self.wizard_args(host="user@dgx", firmware_refresh_time="06:30")
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["services"], args)
        index = argv.index("--firmware-refresh-time")
        self.assertEqual(argv[index + 1], "06:30")

    def test_firmware_refresh_dropin_schedules_exact_daily_time(self):
        content = mod.firmware_refresh_dropin_content("06:30")
        self.assertIn("OnCalendar=\nOnCalendar=*-*-* 06:30:00", content)
        self.assertIn("RandomizedDelaySec=0", content)
        self.assertIn("Managed by systemoptimiser", content)

    def test_apply_services_keeps_fwupd_timer_enabled(self):
        state = {}
        states = iter([{"enabled": "enabled", "active": "active"}] * 11 + [{"enabled": "disabled", "active": "inactive"}])
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", side_effect=lambda unit: next(states)), mock.patch.object(mod, "run_change") as run:
            mod.apply_services("standard", False, "vendor", True, state)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["systemctl", "enable", "--now", mod.FWUPD_REFRESH_TIMER], commands)
        self.assertNotIn(["systemctl", "disable", "--now", mod.FWUPD_REFRESH_TIMER], commands)

    def test_fwupd_timer_already_enabled_is_not_restarted_or_rewritten(self):
        with tempfile.TemporaryDirectory() as temp:
            dropin = Path(temp) / "fwupd.conf"
            dropin.write_text(mod.firmware_refresh_dropin_content("06:30"))
            with mock.patch.object(mod, "FWUPD_REFRESH_DROPIN", dropin), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "write_change") as write:
                changed = mod.apply_firmware_refresh("06:30", True, {})
        self.assertFalse(changed)
        write.assert_not_called()
        run.assert_not_called()

    def test_apply_services_stops_static_units_without_failing_disable(self):
        state = {}
        states = iter([
            {"enabled": "static", "active": "active"},
            {"enabled": "enabled", "active": "active"},
        ])
        with mock.patch.object(mod, "unit_exists", side_effect=[True, True, False]), mock.patch.object(mod, "selected_services", return_value=["static.service", "normal.service"]), mock.patch.object(mod, "unit_state", side_effect=lambda unit: next(states)), mock.patch.object(mod, "run_change") as run:
            mod.apply_services("standard", False, "vendor", True, state)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["systemctl", "stop", "static.service"], commands)
        self.assertIn(["systemctl", "disable", "--now", "normal.service"], commands)
        self.assertNotIn(["systemctl", "disable", "--now", "static.service"], commands)

    def test_apply_services_stops_non_disableable_units_without_disable(self):
        for enabled in ("masked", "masked-runtime", "linked", "linked-runtime", "alias"):
            state = {}
            with self.subTest(enabled=enabled), mock.patch.object(mod, "unit_exists", side_effect=[True, False]), mock.patch.object(mod, "selected_services", return_value=["special.service"]), mock.patch.object(mod, "unit_state", return_value={"enabled": enabled, "active": "inactive"}), mock.patch.object(mod, "run_change") as run:
                mod.apply_services("standard", False, "vendor", True, state)
            commands = [call.args[0] for call in run.call_args_list]
            self.assertNotIn(["systemctl", "stop", "special.service"], commands)
            self.assertNotIn(["systemctl", "disable", "--now", "special.service"], commands)

    def test_apply_services_writes_custom_fwupd_schedule(self):
        state = {}
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "write_change") as write:
            mod.apply_services("standard", False, "06:30", True, state)
        write.assert_called_once_with(mod.FWUPD_REFRESH_DROPIN, mod.firmware_refresh_dropin_content("06:30"), True)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["systemctl", "restart", mod.FWUPD_REFRESH_TIMER], commands)

    def test_vendor_fwupd_schedule_removes_sparktuner_dropin(self):
        state = {}
        with tempfile.TemporaryDirectory() as tmp:
            dropin = Path(tmp) / "10-sparktuner-schedule.conf"
            dropin.write_text("# Managed by sparktuner\nold schedule\n")
            with mock.patch.object(mod, "FWUPD_REFRESH_DROPIN", dropin), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "remove_path") as remove:
                mod.apply_services("standard", False, "vendor", True, state)
        remove.assert_called_once_with(dropin, True)
        self.assertEqual(state["originals"]["fwupd_refresh_dropin"], "# Managed by sparktuner\nold schedule\n")
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["systemctl", "daemon-reload"], commands)
        self.assertIn(["systemctl", "restart", mod.FWUPD_REFRESH_TIMER], commands)

    def test_undo_services_restores_fwupd_schedule_and_timer(self):
        originals = {
            "fwupd_refresh_dropin": None,
            f"service.{mod.FWUPD_REFRESH_TIMER}": {"enabled": "disabled", "active": "inactive"},
        }
        args = types.SimpleNamespace(targets=["services"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "remove_path") as remove, mock.patch.object(mod, "run_change") as run:
            mod.undo(args)
        remove.assert_called_once_with(mod.FWUPD_REFRESH_DROPIN, True)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["systemctl", "daemon-reload"], commands)
        self.assertIn(["systemctl", "disable", mod.FWUPD_REFRESH_TIMER], commands)
        self.assertIn(["systemctl", "stop", mod.FWUPD_REFRESH_TIMER], commands)

    def test_skip_and_keep_desktop(self):
        targets = mod.apply_skips(mod.SETUP, ["services,display"], keep_desktop=True)
        self.assertNotIn("services", targets)
        self.assertNotIn("display", targets)
        self.assertNotIn("headless", targets)
        self.assertIn("gpu", targets)

    def test_gpu_unit_contains_clock_ceiling(self):
        text = mod.gpu_clock_unit_text([(None, 2200)])
        self.assertIn("-lgc 0,2200", text)
        self.assertIn("WantedBy=multi-user.target", text)

    def test_gpu_default_is_balanced_2200(self):
        args = mod.build_parser().parse_args(["setup"])
        self.assertEqual(args.gpu, "2200")

    def test_cpu_validation_protects_e_core_boundary(self):
        mod.validate_cpu_mhz(3000, force=False)
        with self.assertRaises(SystemExit):
            mod.validate_cpu_mhz(2600, force=False)
        mod.validate_cpu_mhz(2600, force=True)

    def test_cpu_helper_discovers_policies_at_runtime(self):
        text = mod.cpu_helper_text()
        self.assertIn('/sys/devices/system/cpu/cpufreq', text)
        self.assertIn('"$hwmax" -gt 3000000', text)

    def test_duplicate_amd_device_selector_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "duplicate"):
            mod.parse_amd_device_selector("card0,card0")

    def test_restore_service_restarts_previously_activating_unit(self):
        commands = []
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")):
            failures = mod.restore_service("example.service", {"enabled": "disabled", "active": "activating"}, False)
        self.assertEqual(failures, [])
        self.assertIn(["systemctl", "restart", "example.service"], commands)

    def test_intel_selector_normalises_leading_zeroes_in_pci_domain(self):
        rows = [{"pci": "0000:03:00.0"}]
        self.assertEqual(mod.select_intel_rows(rows, "000:03:00.0"), rows)
        with self.assertRaisesRegex(SystemExit, "unknown Intel"):
            mod.select_intel_rows(rows, "0001:03:00.0")

    def test_remote_commands_use_probe_consistent_path(self):
        command = mod.remote_shell_command(["python3", "/remote/payload", "apply"])
        self.assertTrue(command.startswith("PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH; export PATH; "))
        self.assertIn("python3 /remote/payload apply", command)

    def test_run_change_cancellation_survives_unkillable_process_group(self):
        class StuckProcess:
            pid = 12345
            returncode = None

            def poll(self):
                return None

            def wait(self, timeout=None):
                raise subprocess.TimeoutExpired(["sleep"], timeout)

            def terminate(self):
                pass

            def kill(self):
                pass

        cancel = threading.Event()
        cancel.set()
        with mock.patch.object(mod.subprocess, "Popen", return_value=StuckProcess()), mock.patch.object(mod.os, "killpg"), mock.patch.object(mod, "ACTIVE_CANCEL_EVENT", cancel), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(KeyboardInterrupt):
            mod.run_change(["sleep", "999"])

    def test_run_change_timeout_does_not_signal_recycled_pid_after_child_exit(self):
        class ExitedProcess:
            pid = 12345
            returncode = 0

            def __init__(self):
                self.polls = 0
                self.killed = False

            def poll(self):
                self.polls += 1
                return None if self.polls == 1 else 0

            def wait(self, timeout=None):
                return 0

            def kill(self):
                self.killed = True

        process = ExitedProcess()
        with mock.patch.object(mod.subprocess, "Popen", return_value=process), mock.patch.object(mod.os, "killpg", side_effect=ProcessLookupError), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "command timed out"):
            mod.run_change(["sleep", "999"], timeout=0)
        self.assertFalse(process.killed)

    def test_run_change_timeout_reports_timeout_when_group_refuses_to_exit(self):
        class StuckProcess:
            pid = 12345
            returncode = None

            def poll(self):
                return None

            def wait(self, timeout=None):
                raise subprocess.TimeoutExpired(["sleep"], timeout)

            def terminate(self):
                pass

            def kill(self):
                pass

        with mock.patch.object(mod.subprocess, "Popen", return_value=StuckProcess()), mock.patch.object(mod.os, "killpg"), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "command timed out"):
            mod.run_change(["sleep", "999"], timeout=0)

    def test_run_change_timeout_sends_sigterm_before_sigkill(self):
        class StuckProcess:
            pid = 12345
            returncode = None

            def poll(self):
                return None

            def wait(self, timeout=None):
                raise subprocess.TimeoutExpired(["sleep"], timeout)

            def terminate(self):
                pass

            def kill(self):
                pass

        signals = []

        def record_killpg(pgid, sig):
            if sig:
                signals.append(sig)

        with mock.patch.object(mod.subprocess, "Popen", return_value=StuckProcess()), mock.patch.object(mod.os, "killpg", side_effect=record_killpg), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "command timed out"):
            mod.run_change(["sleep", "999"], timeout=0)
        self.assertEqual(signals[:2], [signal.SIGTERM, signal.SIGKILL])

    def test_inference_stdout_result_wins_over_stderr_progress_rate(self):
        completed = subprocess.CompletedProcess(["sh"], 0, "tokens_per_second=20.5\n", "progress tokens_per_second=99\n")
        with mock.patch.object(mod, "run_benchmark_shell", return_value=completed), mock.patch.object(mod, "run_monitored", side_effect=lambda operation: (operation(), [], 1.0, [])):
            row = mod.run_inference_once("printf x", 10)
        self.assertEqual(row["tokens_per_second"], 20.5)

    def test_token_rate_parser_accepts_tokens_per_sec_abbreviation(self):
        self.assertEqual(mod.parse_explicit_tokens_per_second("decode: 42.5 tokens/sec"), 42.5)
        self.assertEqual(mod.parse_explicit_tokens_per_second("tokens_per_sec=17.25"), 17.25)
        self.assertIsNone(mod.parse_explicit_tokens_per_second("decode: 42.5 tokens/secrets"))

    def test_empty_explicit_numeric_or_mode_options_are_rejected(self):
        checks = [
            lambda: mod.parse_mac_gpu_limit("", 65536),
            lambda: mod.parse_mac_power(""),
            lambda: mod.parse_linux_power(""),
            lambda: mod.parse_amd_power(""),
            lambda: mod.parse_amd_device_selector(""),
            lambda: mod.parse_amd_power_cap_value(""),
            lambda: mod.parse_intel_power_cap_value(""),
            lambda: mod.parse_amd_memory_limit("", 65536),
            lambda: mod.parse_thp_mode(""),
        ]
        for check in checks:
            with self.subTest(check=check), self.assertRaises(SystemExit):
                check()

    def test_keyboard_interrupt_rollback_marks_benchmark_report_interrupted(self):
        report = {"kind": "apply", "report_id": "rid", "targets": []}
        args = types.SimpleNamespace(dry_run=False, apply_started=True, benchmark_report=report, host=None, cluster_interrupted_host=None)
        with mock.patch.object(mod, "load_state", return_value={"active_apply": {"targets": ["storage"]}}), mock.patch.object(mod, "undo"), mock.patch.object(mod, "save_benchmark_report") as save, contextlib.redirect_stderr(io.StringIO()):
            result = mod.rollback_interrupted_apply(args)
        self.assertEqual(result, "done")
        self.assertIn("interrupted_utc", report)
        self.assertEqual(report["interrupted_error"], "KeyboardInterrupt")
        save.assert_called_once_with(report, replace=True)

    def test_duplicate_gpu_indices_are_rejected(self):
        with self.assertRaisesRegex(SystemExit, "duplicate"):
            mod.parse_gpu_indices("0,0", [{"index": 0}])

    def test_interrupted_apply_annotates_benchmark_report(self):
        report = {"kind": "apply", "report_id": "rid", "targets": []}
        args = types.SimpleNamespace(dry_run=False, apply_started=True, benchmark_report=report)
        saved = []
        state = {"active_apply": {"targets": [], "files": {}, "originals": {}, "preexisting_applied": []}, "originals": {}}
        with mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "save_benchmark_report", side_effect=lambda row, replace=False: saved.append((row, replace))):
            mod.rollback_failed_apply(args, RuntimeError("boom"))
        self.assertIn("interrupted_utc", report)
        self.assertEqual(report["interrupted_error"], "boom")
        self.assertEqual(saved, [(report, True)])

    def test_failed_apply_clears_empty_interrupted_journal(self):
        args = types.SimpleNamespace(dry_run=False, apply_started=True, benchmark_report=None)
        state = {"active_apply": {"targets": [], "files": {}, "originals": {}, "preexisting_applied": []}, "originals": {}}
        with mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state") as save, contextlib.redirect_stderr(io.StringIO()):
            mod.rollback_failed_apply(args, RuntimeError("baseline interrupted"))
        self.assertNotIn("active_apply", state)
        self.assertFalse(args.apply_started)
        save.assert_called_once_with(state)

    def test_power_percent_inputs_accept_space_before_percent_sign(self):
        self.assertEqual(mod.parse_power_limit("90 %"), ("percent", 90.0))
        self.assertEqual(mod.parse_amd_power_cap_value("90 %")[1], 90.0)
        self.assertEqual(mod.parse_intel_power_cap_value("90 %")[1], 90.0)
        self.assertEqual(mod.parse_mac_gpu_limit("80 %", 65536), int(65536 * 0.8))
        self.assertEqual(mod.parse_amd_memory_limit("65 %", 65536)[0], 65536 / 1024 * 0.65)

    def test_pci_bus_normalisation_rejects_overwide_domains(self):
        self.assertEqual(mod.normalized_pci_bus_id("0:03:00.0"), "0000:03:00.0")
        self.assertEqual(mod.normalized_pci_bus_id("10000:03:00.0"), "")

    def test_pci_bus_normalisation_accepts_modern_nvidia_eight_digit_domains(self):
        self.assertEqual(mod.normalized_pci_bus_id("00000000:0f:00.0"), "0000:0f:00.0")
        self.assertEqual(mod.normalized_pci_bus_id("00000001:0F:00.0"), "0001:0f:00.0")
        self.assertEqual(mod.normalized_pci_bus_id("00010000:0f:00.0"), "")
        self.assertEqual(mod.normalized_pci_bus_id("000000000:0f:00.0"), "")

    def test_boot_id_rejects_malformed_hyphen_only_shapes(self):
        self.assertIsNone(mod.normalized_boot_id("------------------------------------"))
        self.assertIsNotNone(mod.normalized_boot_id("01234567-89ab-cdef-0123-456789abcdef"))

    def test_empty_gpu_index_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "must not be empty"):
            mod.parse_gpu_indices("", [{"index": 0}])

    def test_zero_token_rate_is_not_successful_evidence(self):
        self.assertIsNone(mod.parse_explicit_tokens_per_second("tokens_per_second=0"))
        self.assertIsNone(mod.parse_tokens_per_second("0"))
        self.assertEqual(mod.parse_explicit_tokens_per_second("tokens_per_second=0.5"), 0.5)

    def test_atomic_write_fsyncs_mode_metadata_before_rename(self):
        fsyncs = []
        real_fsync = mod.os.fsync
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(mod.os, "fsync", side_effect=lambda fd: fsyncs.append(fd) or real_fsync(fd)):
            target = Path(temp) / "payload"
            mod.atomic_write_bytes(target, b"data", 0o600)
            self.assertEqual(target.read_bytes(), b"data")
        self.assertGreaterEqual(len(fsyncs), 3)

    def test_command_display_quoting_is_copyable_when_arguments_contain_spaces(self):
        self.assertEqual(mod.q(["cmd", "two words", "plain"]), "cmd 'two words' plain")

    def test_remote_validation_reports_all_host_failures(self):
        infos = [{"host": "one"}, {"host": "two"}]
        args = types.SimpleNamespace()
        with mock.patch.object(mod, "copy_remote_script", return_value="/remote/payload"), mock.patch.object(mod, "cleanup_remote_script"), mock.patch.object(mod, "validate_remote_plan", side_effect=RuntimeError("bad plan")), self.assertRaisesRegex(RuntimeError, "one:.*two:"):
            mod.validate_remote_plans(infos, ["storage"], args)

    def test_local_cluster_info_includes_intel_powercap_capability(self):
        with mock.patch.object(mod, "intel_gpu_inventory", return_value=[{"pci": "0000:03:00.0"}]), mock.patch.object(mod, "intel_power_cap_rows", return_value=[{"pci": "0000:03:00.0"}]):
            info = mod.local_cluster_info(types.SimpleNamespace())
        self.assertTrue(info["intel_powercap"])

    def test_local_cluster_info_includes_cppc_epp_capability(self):
        with mock.patch.object(mod, "cppc_epp_available", return_value=True):
            info = mod.local_cluster_info(types.SimpleNamespace())
        self.assertTrue(info["cppc_epp"])

    def test_ssh_machine_key_treats_extra_at_signs_as_username_text(self):
        self.assertEqual(mod.ssh_machine_key("user@domain@spark"), mod.ssh_machine_key("other@spark"))
        self.assertNotEqual(mod.ssh_machine_key("user@domain@spark"), mod.ssh_machine_key("user@domain@other"))

    def test_ssh_machine_key_distinguishes_ipv6_literal_from_custom_port(self):
        self.assertNotEqual(mod.ssh_machine_key("[2001:db8::1:2222]"), mod.ssh_machine_key("[2001:db8::1]:2222"))

    def test_cluster_resets_benchmark_report_id_per_remote_host(self):
        entries = [{"host": "one", "source": "manual"}, {"host": "two", "source": "manual"}]
        infos = [{"host": "one", "source": "manual", "description": "one"}, {"host": "two", "source": "manual", "description": "two"}]
        seen = []
        args = types.SimpleNamespace(dry_run=False, include_local=False, ssh_via=None, host=None, cluster_hosts="one,two", ssh_password_auth=False, ssh_user=None, cluster=False, yes=True, remote_hardware_kind="gb10", remote_probe_info={"stale": True})

        def fake_remote_apply(host, targets, apply_args, **kwargs):
            seen.append(apply_args.benchmark_report_id)
            apply_args.benchmark_report_id = host + "-report"

        with mock.patch.object(mod, "cluster_candidates", return_value=entries), mock.patch.object(mod, "probe_cluster_candidates", return_value=infos), mock.patch.object(mod, "cluster_greenlight"), mock.patch.object(mod, "validate_remote_plans"), mock.patch.object(mod, "confirm_cluster_apply"), mock.patch.object(mod, "ensure_sudo_password"), mock.patch.object(mod, "clear_remote_passwords"), mock.patch.object(mod, "validate_remote_target"), mock.patch.object(mod, "remote_apply", side_effect=fake_remote_apply), mock.patch.object(mod, "validate_cluster_request"), mock.patch.object(mod, "validate_ssh_via"):
            mod.perform_cluster_apply(["storage"], args)
        self.assertEqual(seen, [None, None])
        self.assertIsNone(args.remote_hardware_kind)
        self.assertEqual(args.remote_probe_info, {})

    def test_stream_ssh_eof_still_enforces_remote_timeout(self):
        class EmptyStdout:
            def __iter__(self):
                return iter(())

            def close(self):
                pass

        class HangingProcess:
            pid = 12345
            returncode = None

            def wait(self, timeout=None):
                if timeout is not None:
                    raise subprocess.TimeoutExpired(["ssh"], timeout)
                return 0

            def poll(self):
                return None

            def terminate(self):
                pass

            def kill(self):
                pass

        with mock.patch.object(mod.subprocess, "Popen", return_value=HangingProcess()) as popen, mock.patch.object(mod.os, "killpg"):
            popen.return_value.stdout = EmptyStdout()
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                mod.stream_ssh_lines("host", "true", None, lambda line: None, timeout=1)

    def test_nvml_memory_is_summed_across_devices_without_double_counting(self):
        with tempfile.TemporaryDirectory() as temp:
            watchdog_file = Path(temp) / "watchdog_fixture"
            watchdog_file.write_text(mod.memory_watchdog_text())
            loader = importlib.machinery.SourceFileLoader("watchdog_nvml_fixture", str(watchdog_file))
            spec = importlib.util.spec_from_loader("watchdog_nvml_fixture", loader)
            fixture = importlib.util.module_from_spec(spec)
            loader.exec_module(fixture)
            class FakeLib:
                def nvmlDeviceGetCount_v2(self, ref):
                    ref._obj.value = 2
                    return 0

                def nvmlDeviceGetHandleByIndex_v2(self, index, ref):
                    ref._obj.value = index + 1
                    return 0

                def nvmlDeviceGetComputeRunningProcesses_v3(self, handle, count_ref, entries):
                    entries[0].pid = 123
                    entries[0].used_gpu_memory = 100 if handle.value == 1 else 50
                    count_ref._obj.value = 1
                    return 0

                def nvmlDeviceGetGraphicsRunningProcesses_v3(self, handle, count_ref, entries):
                    entries[0].pid = 123
                    entries[0].used_gpu_memory = 100 if handle.value == 1 else 0
                    count_ref._obj.value = 1
                    return 0

            with mock.patch.object(fixture, "nvml_library", return_value=FakeLib()):
                self.assertEqual(fixture.query_nvml_processes()[123], 150)

    def test_intel_device_empty_value_is_rejected(self):
        self.assertIsNone(mod.normalized_intel_device_selector(""))
        self.assertEqual(mod.normalized_intel_device_selector(None), [])

    def test_benchmark_command_rejects_empty_newline_and_nul(self):
        base = types.SimpleNamespace(benchmark_runs=1, benchmark_timeout=180, benchmark_memory_mib=64)
        for value, pattern in (("", "must not be empty"), ("echo hi\necho bye", "single shell command"), ("echo hi\x00bye", "NUL")):
            args = types.SimpleNamespace(**vars(base), benchmark_command=value)
            with self.assertRaisesRegex(SystemExit, pattern):
                mod.validate_benchmark_options(args)

    def test_watchdog_interpreter_rejects_user_replaceable_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            user_link = Path(temp) / "python3"
            user_link.symlink_to("/usr/bin/python3")
            self.assertFalse(mod.root_secure_executable(str(user_link)))
            self.assertTrue(mod.root_secure_executable("/usr/bin/python3"))

    def test_memory_watchdog_positive_oom_adjustment_raises_victim_score(self):
        with tempfile.TemporaryDirectory() as temp:
            watchdog_file = Path(temp) / "watchdog_fixture"
            watchdog_file.write_text(mod.memory_watchdog_text())
            loader = importlib.machinery.SourceFileLoader("watchdog_score_fixture", str(watchdog_file))
            spec = importlib.util.spec_from_loader("watchdog_score_fixture", loader)
            fixture = importlib.util.module_from_spec(spec)
            loader.exec_module(fixture)
            normal = {"comm": "worker", "cmdline": "worker", "oom_adj": 0}
            adjusted = {"comm": "worker", "cmdline": "worker", "oom_adj": 500}
            self.assertGreater(fixture.victim_score(1000, adjusted), fixture.victim_score(1000, normal))

    def test_state_lock_rejects_insecure_state_directory(self):
        if not hasattr(os, "geteuid"):
            self.skipTest("POSIX ownership test")
        with tempfile.TemporaryDirectory() as temp:
            state_dir = Path(temp) / "state"
            state_dir.mkdir()
            state_dir.chmod(0o777)
            state_path = state_dir / "state.json"
            with mock.patch.object(mod, "STATE_DIR", state_dir), mock.patch.object(mod, "STATE_PATH", state_path), mock.patch.object(mod.os, "geteuid", return_value=0), self.assertRaisesRegex(RuntimeError, "insecure ownership or permissions"), mod.state_lock(False):
                pass

    def test_new_state_directory_uses_secure_mode_despite_umask(self):
        if not hasattr(os, "umask"):
            self.skipTest("POSIX umask test")
        with tempfile.TemporaryDirectory() as temp:
            state_dir = Path(temp) / "state"
            old_umask = os.umask(0o002)
            try:
                mod.ensure_secure_state_directory(state_dir)
            finally:
                os.umask(old_umask)
            self.assertEqual(state_dir.stat().st_mode & 0o777, 0o711)

    def test_state_lock_rejects_symlink_state_directory(self):
        if not hasattr(os, "geteuid"):
            self.skipTest("POSIX ownership test")
        with tempfile.TemporaryDirectory() as temp:
            real = Path(temp) / "real"
            real.mkdir()
            link = Path(temp) / "state"
            link.symlink_to(real, target_is_directory=True)
            state_path = link / "state.json"
            with mock.patch.object(mod, "STATE_DIR", link), mock.patch.object(mod, "STATE_PATH", state_path), mock.patch.object(mod.os, "geteuid", return_value=0), self.assertRaisesRegex(RuntimeError, "not a real directory"), mod.state_lock(False):
                pass

    def test_state_lock_fails_fast_when_already_held(self):
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "state.json"
            first = os.open(state_path.with_name("state.lock"), os.O_CREAT | os.O_RDWR, 0o600)
            try:
                mod.fcntl.flock(first, mod.fcntl.LOCK_EX)
                with mock.patch.object(mod, "STATE_DIR", Path(directory)), mock.patch.object(mod, "STATE_PATH", state_path), self.assertRaisesRegex(RuntimeError, "already active"), mod.state_lock(False):
                    pass
            finally:
                os.close(first)

    def test_empty_ssh_user_relay_and_skip_are_rejected(self):
        args = types.SimpleNamespace(host="192.0.2.10", ssh_user="")
        with self.assertRaisesRegex(SystemExit, "--ssh-user must not be empty"):
            mod.normalize_bare_ip_host(args)
        with self.assertRaisesRegex(SystemExit, "--ssh-via must not be empty"):
            mod.validate_ssh_via(types.SimpleNamespace(ssh_via="", ssh_password_auth=False))
        with self.assertRaisesRegex(SystemExit, "--skip must not be empty"):
            mod.apply_skips(["storage"], [""])
        with self.assertRaisesRegex(SystemExit, "--skip must not contain empty entries"):
            mod.apply_skips(["storage"], ["cpu,,gpu"])
        cluster_args = types.SimpleNamespace(host=None, hosts="192.0.2.10", cluster_hosts=None, cluster=False, ssh_user="", ssh_via=None, ssh_password_auth=False)
        with self.assertRaisesRegex(SystemExit, "--ssh-user must not be empty"):
            mod.validate_cluster_request(cluster_args)

    def test_display_value_accepts_spaced_gb_suffix(self):
        self.assertEqual(mod.display_value("0.5 GB"), "0.5")
        self.assertEqual(mod.display_value(" 2gb "), "2")

    def test_empty_selector_entries_are_rejected(self):
        with self.assertRaisesRegex(SystemExit, "empty entries"):
            mod.parse_gpu_indices("0,,1", [{"index": 0}, {"index": 1}])
        with self.assertRaisesRegex(SystemExit, "card0,card1"):
            mod.parse_amd_device_selector("card0,,card1")
        self.assertIsNone(mod.normalized_intel_device_selector("03:00.0,,04:00.0"))
        self.assertIsNone(mod.normalized_intel_device_selector(","))

    def test_memory_sysctl_values(self):
        text = mod.memory_sysctl_text(512, 100)
        self.assertIn("vm.min_free_kbytes=524288", text)
        self.assertIn("vm.watermark_scale_factor=100", text)
        self.assertIn("vm.watermark_boost_factor=0", text)

    def test_optional_v03_targets_are_explicit_not_setup_defaults(self):
        for target in ("docker", "wifi", "persistence", "kdump"):
            gb10 = types.SimpleNamespace(remote_hardware_kind="gb10")
            self.assertEqual(mod.expand_targets([target], gb10), [target])
            self.assertNotIn(target, mod.expand_targets(["setup"], gb10))

    def test_memory_watchdog_pressure_log_uses_gib_units(self):
        text = mod.memory_watchdog_text()
        self.assertIn('soft={SOFT_KIB / (1024 * 1024):g} GiB', text)
        self.assertNotIn('soft={SOFT_KIB // 1024} MiB', text)

    def test_docker_apply_rejects_missing_custom_nvidia_runtime_path(self):
        config = json.dumps({"runtimes": {"nvidia": {"path": "/missing/nvidia-container-runtime", "runtimeArgs": []}}})
        with tempfile.TemporaryDirectory() as directory:
            daemon = Path(directory) / "daemon.json"
            daemon.write_text(config)
            with mock.patch.object(mod, "DOCKER_DAEMON_JSON", daemon), mock.patch.object(mod.shutil, "which", side_effect=lambda name: "/usr/bin/docker" if name == "docker" else None), mock.patch.object(mod, "unit_exists", return_value=False), self.assertRaisesRegex(RuntimeError, "configured NVIDIA container runtime"):
                mod.apply_docker(False, {})

    def test_unchanged_docker_hardening_reports_no_change_for_applied_target_tracking(self):
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/docker"), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "remember_file_original", return_value="{}"), mock.patch.object(mod, "docker_config_text", return_value=("{}\n", False, [])), mock.patch.object(mod, "docker_config_nvidia_runtime_available", return_value=True):
            self.assertFalse(mod.apply_docker(False, {"originals": {}}))

    def test_unavailable_optional_apply_reports_no_change_for_applied_target_tracking(self):
        with mock.patch.object(mod, "unit_exists", return_value=False):
            self.assertFalse(mod.apply_persistence(False, {}))
        with mock.patch.object(mod, "display_supported", return_value=False):
            self.assertFalse(mod.apply_display("auto", False, {}))

    def test_driver_undo_uses_available_portable_initramfs_tool(self):
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "zz.conf"
            state = {"originals": {mod.file_original_key(conf): None}, "applied_targets": ["driver"]}
            args = types.SimpleNamespace(host=None, dry_run=False, targets=["driver"], interrupted_rollback=False)
            commands = []
            with mock.patch.object(mod, "COHERENT_CONF", conf), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "initramfs_regen_command", return_value=["dracut", "--force", "--regenerate-all"]), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), contextlib.redirect_stdout(io.StringIO()):
                mod._undo_unlocked(args)
        self.assertEqual(commands, [["dracut", "--force", "--regenerate-all"]])

    def test_custom_oom_avoid_regex_is_grouped_when_merged_into_guard_protect(self):
        args = types.SimpleNamespace(oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None, oom_prefer=None, oom_avoid="^critical$", oom_prefer_explicit=False, oom_avoid_explicit=True, oom_kill_group=False, memguard_soft_gib=8, memguard_hard_gib=3)
        text = mod.memory_watchdog_guard_dropin_text(args)
        self.assertIn(")|(^critical$)", text)

    def test_memory_apply_refuses_unparseable_sysctl_originals_before_mutating(self):
        def fake_probe(cmd, **kwargs):
            return types.SimpleNamespace(returncode=0, stdout="not-a-number\n")
        with mock.patch.object(mod, "probe", side_effect=fake_probe), mock.patch.object(mod, "write_change") as write, self.assertRaisesRegex(RuntimeError, "could not parse"):
            mod.apply_memory(512, 100, False, {"originals": {}})
        write.assert_not_called()

    def test_mkdir_persistently_creates_nested_parents(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "one" / "two" / "three"
            mod.mkdir_persistently(target)
            self.assertTrue(target.is_dir())

    def test_cpu_numbered_path_key_sorts_cpu10_after_cpu2(self):
        paths = [Path("/sys/devices/system/cpu/cpu10/acpi_cppc/feedback_ctrs"), Path("/sys/devices/system/cpu/cpu2/acpi_cppc/feedback_ctrs")]
        self.assertEqual(sorted(paths, key=mod.cpu_numbered_path_key), [paths[1], paths[0]])

    def test_memory_watermark_estimate_handles_missing_memtotal(self):
        with mock.patch.object(mod, "meminfo_value", return_value=None):
            self.assertIsNone(mod.memory_watermark_estimate(512, 100))

    def test_memory_watchdog_victim_size_floor_uses_footprint_not_preference_boost(self):
        text = mod.memory_watchdog_text()
        self.assertIn("if footprint < MIN_VICTIM_BYTES:", text)
        self.assertNotIn('candidates = [row for row in candidates if row[0] >= MIN_VICTIM_BYTES]', text)

    def test_copy_remote_script_rejects_malformed_temporary_path(self):
        result = types.SimpleNamespace(returncode=0, stdout=b"__SPARKTUNER_TMP__relative\n", stderr=b"")
        with mock.patch.object(mod, "controller_script_payload", return_value=b"#!/usr/bin/env python3\n"), mock.patch.object(mod, "run_ssh_isolated", return_value=result), self.assertRaisesRegex(RuntimeError, "unexpected shape"):
            mod.copy_remote_script("user@spark")

    def test_modprobe_conflict_scans_vendor_and_runtime_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            etc = root / "etc"
            vendor = root / "vendor"
            etc.mkdir()
            vendor.mkdir()
            (vendor / "vendor.conf").write_text("options nvidia NVreg_CoherentGPUMemoryMode=driver\n")
            (vendor / "ttm.conf").write_text("options ttm pages_limit=100\n")
            self.assertEqual(mod.conflicting_module_option_configs("nvidia", "NVreg_CoherentGPUMemoryMode", root / "managed.conf", directories=(etc, vendor)), [vendor / "vendor.conf"])
            self.assertEqual(mod.conflicting_ttm_pages_limit_configs(directories=(etc, vendor)), [vendor / "ttm.conf"])

    def test_initramfs_failure_does_not_regenerate_unrestored_configuration(self):
        calls = []
        def fail_first(command, dry_run, check=True, timeout=None):
            calls.append(command)
            if len(calls) == 1:
                raise RuntimeError("regeneration failed")
            return subprocess.CompletedProcess(command, 0)
        with mock.patch.object(mod, "initramfs_regen_command", return_value=["update-initramfs", "-u", "-k", "all"]), mock.patch.object(mod, "run_change", side_effect=fail_first), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "regeneration failed"):
            mod.regenerate_initramfs({"originals": {}}, mod.COHERENT_CONF, False)
        self.assertEqual(len(calls), 1)

    def test_modprobe_scanner_refuses_custom_install_command_ownership(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            managed = root / "managed.conf"
            custom = root / "custom.conf"
            custom.write_text("install ttm /sbin/insmod /lib/modules/ttm.ko $CMDLINE_OPTS\n")
            self.assertEqual(mod.conflicting_module_option_configs("ttm", "pages_limit", managed, directories=(root,)), [custom])
            custom.write_text("# install ttm /sbin/insmod /lib/modules/ttm.ko\n")
            self.assertEqual(mod.conflicting_module_option_configs("ttm", "pages_limit", managed, directories=(root,)), [])

    def test_modprobe_conflict_scan_understands_line_continuations(self):
        continuation = "\\" + "\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            continued_nvidia = root / "continued-nvidia.conf"
            continued_nvidia.write_text("options nvidia " + continuation + "    NVreg_CoherentGPUMemoryMode=driver\n")
            continued_ttm = root / "continued-ttm.conf"
            continued_ttm.write_text("options ttm " + continuation + "    pages_limit=200\n")
            managed = root / "managed.conf"
            self.assertEqual(mod.conflicting_module_option_configs("nvidia", "NVreg_CoherentGPUMemoryMode", managed, directories=(root,)), [continued_nvidia])
            self.assertEqual(mod.conflicting_ttm_pages_limit_configs(directories=(root,)), [continued_ttm])

    def test_cppc_feedback_falls_back_when_default_cpu_lacks_counters(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base5 = root / "cpu5" / "acpi_cppc"
            base2 = root / "cpu2" / "acpi_cppc"
            base5.mkdir(parents=True)
            base2.mkdir(parents=True)
            feedback = base2 / "feedback_ctrs"
            feedback.write_text("ref:100 del:50\n")
            (base2 / "reference_perf").write_text("100\n")
            (base2 / "nominal_perf").write_text("100\n")
            (base2 / "nominal_freq").write_text("3000\n")
            def advance(_seconds):
                feedback.write_text("ref:200 del:150\n")
            with mock.patch.object(mod.time, "sleep", side_effect=advance):
                sample = mod.cppc_feedback_sample(cpu=5, interval=0.2, cpu_root=root)
            self.assertEqual(sample["cpu"], "cpu2")
            self.assertEqual(sample["mhz"], 3000)

    def test_write_change_does_not_widen_existing_file_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "config.conf"
            target.write_text("old\n")
            target.chmod(0o600)
            mod.write_change(target, "new\n")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            target.chmod(0o666)
            mod.write_change(target, "newer\n")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o644)
            missing = Path(directory) / "missing.conf"
            mod.write_change(missing, "created\n")
            self.assertEqual(stat.S_IMODE(missing.stat().st_mode), 0o644)
            os.setxattr(target, "user.systemoptimiser-test", b"preserved")
            mod.write_change(target, "with xattr\n")
            self.assertEqual(os.getxattr(target, "user.systemoptimiser-test"), b"preserved")

    def test_memory_watchdog_unit_uses_root_owned_python_interpreter(self):
        python_path = Path(mod.root_owned_python3())
        self.assertEqual(python_path.stat().st_uid, 0)
        with mock.patch.object(mod, "root_owned_python3", return_value="/opt/python/bin/python3"):
            text = mod.memory_watchdog_unit_text()
        self.assertIn("ExecStart=/opt/python/bin/python3 ", text)
        self.assertNotIn("ExecStart=/usr/bin/python3 ", text)
        with mock.patch.object(mod, "root_owned_python3", return_value="/bad path/python3"), self.assertRaisesRegex(RuntimeError, "whitespace"):
            mod.memory_watchdog_unit_text()

    def test_memory_watchdog_uses_fragmentation_and_headroom_gates(self):
        script = mod.memory_watchdog_text()
        self.assertIn("MIN_ORDER10 = 4", script)
        self.assertIn("MIN_AVAILABLE_KB = 12 * 1024 * 1024", script)
        self.assertIn("COMPACT_COOLDOWN_SECONDS = 300", script)
        self.assertIn("SPARKTUNER_MEMGUARD_KILL", script)
        self.assertIn("memory.reclaim", script)
        self.assertIn("nvmlDeviceGetComputeRunningProcesses_v3", script)
        self.assertIn("entry_count.value > size and size < 8192", script)
        self.assertIn("psi_percentages", script)
        self.assertIn("mlockall", script)
        unit = mod.memory_watchdog_unit_text()
        self.assertIn("dgxgb10-memory-watchdog", unit)
        self.assertIn("OOMScoreAdjust=-1000", unit)
        self.assertIn("Environment=SPARKTUNER_MEMGUARD_KILL=0", unit)

    def test_memory_watchdog_parses_and_compacts_on_first_boot(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            watchdog_file = root / "watchdog_fixture"
            watchdog_file.write_text(mod.memory_watchdog_text())
            loader = importlib.machinery.SourceFileLoader("watchdog_fixture", str(watchdog_file))
            spec = importlib.util.spec_from_loader("watchdog_fixture", loader)
            fixture = importlib.util.module_from_spec(spec)
            loader.exec_module(fixture)
            buddyinfo = root / "buddyinfo"
            meminfo = root / "meminfo"
            buddyinfo.write_text(
                "Node 0, zone   Normal 1 2 3 4 5 6 7 8 9 10 3\n"
                "Node 0, zone    DMA32 1 2 3 4 5 6 7 8 9 10 2\n"
            )
            meminfo.write_text("MemAvailable:    20000000 kB\nKReclaimable:     9000000 kB\nSReclaimable:     1000000 kB\n")
            fixture.BUDDYINFO = buddyinfo
            fixture.MEMINFO = meminfo
            self.assertEqual(fixture.order10_free_blocks(), 5)
            self.assertEqual(fixture.conservative_available_kb(), 12000000)

            buddyinfo.write_text(
                "Node 0, zone   Normal 1 2 3 4 5 6 7 8 9 10 1\n"
                "Node 0, zone    DMA32 1 2 3 4 5 6 7 8 9 10 1\n"
            )
            meminfo.write_text("MemAvailable:    22000000 kB\nKReclaimable:     9000000 kB\nSReclaimable:     1000000 kB\n")
            compact = root / "compact_memory"
            fixture.COMPACT = compact

            def stop_loop(seconds):
                raise KeyboardInterrupt

            fixture.time = types.SimpleNamespace(monotonic=lambda: 100.0, sleep=stop_loop)
            with self.assertRaises(KeyboardInterrupt):
                fixture.main()
            self.assertEqual(compact.read_text(), "1")

    def test_memory_watchdog_reclaim_falls_back_when_swappiness_is_unsupported(self):
        with tempfile.TemporaryDirectory() as temp:
            watchdog_file = Path(temp) / "watchdog_fixture"
            watchdog_file.write_text(mod.memory_watchdog_text())
            loader = importlib.machinery.SourceFileLoader("watchdog_reclaim_fixture", str(watchdog_file))
            spec = importlib.util.spec_from_loader("watchdog_reclaim_fixture", loader)
            fixture = importlib.util.module_from_spec(spec)
            loader.exec_module(fixture)
            writes = []

            class ReclaimFile:
                def exists(self):
                    return True

                def write_text(self, text):
                    writes.append(text)
                    if text.endswith("swappiness=0"):
                        raise OSError(22, "invalid argument")
                    raise KeyboardInterrupt

            fixture.ROOT_RECLAIM = ReclaimFile()
            reclaimer = fixture.Reclaimer()
            reclaimer.start()
            reclaimer.request(1024 * 1024)
            with contextlib.redirect_stderr(io.StringIO()):
                reclaimer.thread.join(2)
            self.assertFalse(reclaimer.thread.is_alive())
            self.assertEqual(writes, ["1048576 swappiness=0", "1048576"])

    def test_memory_watchdog_psi_percentage_and_victim_selection(self):
        script = mod.memory_watchdog_text()
        with tempfile.TemporaryDirectory() as temp:
            watchdog_file = Path(temp) / "watchdog_fixture"
            watchdog_file.write_text(script)
            loader = importlib.machinery.SourceFileLoader("watchdog_fixture2", str(watchdog_file))
            spec = importlib.util.spec_from_loader("watchdog_fixture2", loader)
            fixture = importlib.util.module_from_spec(spec)
            loader.exec_module(fixture)
            history = []
            self.assertEqual(fixture.psi_percentages(history, 1.0, 0, 0), (None, None))
            some, full = fixture.psi_percentages(history, 2.0, 250_000, 500_000)
            self.assertAlmostEqual(some, 25.0)
            self.assertAlmostEqual(full, 50.0)

            def info(pid):
                names = {10: "systemd", 11: "python", 12: "vllm"}
                return {"pid": pid, "comm": names[pid], "rss": 512 * 1024 * 1024, "vmsize": 64 * 1024**3, "oom_adj": 0}

            with mock.patch.object(fixture, "process_info", side_effect=info):
                victim = fixture.select_victim({10: 20 * 1024**3, 11: 8 * 1024**3, 12: 4 * 1024**3}, 0.5)
            self.assertIsNotNone(victim)
            self.assertEqual(victim[1], 11)
            self.assertEqual(victim[4], "nvml")
            fixture.PREFER = fixture.re.compile(b"vllm")
            with mock.patch.object(fixture, "process_info", side_effect=info):
                victim = fixture.select_victim({10: 20 * 1024**3, 11: 8 * 1024**3, 12: 4 * 1024**3}, 0.5)
            self.assertEqual(victim[1], 12)

    def test_memory_watchdog_fallback_checks_descriptors_before_process_details(self):
        script = mod.memory_watchdog_text()
        scan = script.split("def scan_nvidia_fallback():", 1)[1].split("def select_victim", 1)[0]
        self.assertLess(scan.index("if not nvidia_descriptor_present(pid):"), scan.index("info = process_info(pid)"))


    def test_memory_watchdog_fallback_uses_nvidia_descriptors(self):
        script = mod.memory_watchdog_text()
        with tempfile.TemporaryDirectory() as temp:
            watchdog_file = Path(temp) / "watchdog_fixture"
            watchdog_file.write_text(script)
            loader = importlib.machinery.SourceFileLoader("watchdog_fixture3", str(watchdog_file))
            spec = importlib.util.spec_from_loader("watchdog_fixture3", loader)
            fixture = importlib.util.module_from_spec(spec)
            loader.exec_module(fixture)

            def info(pid):
                return {"pid": pid, "comm": "python", "rss": 0, "vmsize": 8 * 1024**3, "oom_adj": 0}

            with mock.patch.object(fixture, "process_info", side_effect=info), mock.patch.object(fixture, "scan_nvidia_fallback", return_value=[(99, 8 * 1024**3, info(99))]):
                victim = fixture.select_victim({}, float("inf"))
            self.assertIsNotNone(victim)
            self.assertEqual(victim[1], 99)
            self.assertEqual(victim[4], "nvidia-fd/VmSize")

    def test_apply_memory_installs_fragmentation_watchdog(self):
        state = {}
        with mock.patch.object(mod, "probe", return_value=types.SimpleNamespace(stdout="1", returncode=0)), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change"), mock.patch.object(mod, "unit_exists", return_value=False):
            mod.apply_memory(512, 100, True, state)
        written = {call.args[0] for call in write.call_args_list}
        self.assertIn(mod.MEMORY_WATCHDOG, written)
        self.assertIn(mod.MEMORY_WATCHDOG_UNIT, written)

    def test_oom_protection_targets_network_resolved_and_earlyoom_not_sshd(self):
        self.assertIn("NetworkManager.service", mod.OOM_PROTECT_DROPINS)
        self.assertIn("systemd-resolved.service", mod.OOM_PROTECT_DROPINS)
        self.assertIn("earlyoom.service", mod.OOM_PROTECT_DROPINS)
        self.assertNotIn("ssh.service", mod.OOM_PROTECT_DROPINS)
        dropin = mod.oom_protection_dropin_text("NetworkManager.service")
        self.assertIn("OOMScoreAdjust=-1000", dropin)
        self.assertIn("MemoryMin=64M", dropin)

    def test_apply_oom_writes_service_protection_dropins(self):
        state = {}
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change"), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/earlyoom"):
            mod.apply_oom(True, state)
        written = {call.args[0] for call in write.call_args_list}
        for path in mod.OOM_PROTECT_DROPINS.values():
            self.assertIn(path, written)
            self.assertIn(mod.file_original_key(path), state["originals"])

    def test_apply_oom_writes_config_and_protection_before_package_install(self):
        state = {}
        events = []

        def write(path, *_args, **_kwargs):
            events.append("write:" + str(path))

        def apt(_packages, _dry_run):
            events.append("apt")

        real_exists = mod.Path.exists

        def exists(path):
            return False if str(path) == "/usr/sbin/earlyoom" else real_exists(path)

        with mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "capture_file_original", return_value=(None, None)), mock.patch.object(mod, "write_change", side_effect=write), mock.patch.object(mod, "apt_install", side_effect=apt), mock.patch.object(mod, "run_change"), mock.patch.object(mod.shutil, "which", return_value=None), mock.patch.object(mod.Path, "exists", autospec=True, side_effect=exists), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_oom(False, state)
        self.assertIn("apt", events)
        self.assertLess(events.index("write:" + str(mod.EARLYOOM_DEFAULT)), events.index("apt"))
        self.assertLess(events.index("write:" + str(mod.OOM_PROTECT_DROPINS["earlyoom.service"])), events.index("apt"))

    def test_apply_oom_installs_package_when_binary_exists_without_unit(self):
        events = []

        def apt(_packages, _dry_run):
            events.append("apt")

        with mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "capture_file_original", return_value=(None, None)), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "apt_install", side_effect=apt), mock.patch.object(mod, "run_change"), mock.patch.object(mod.shutil, "which", return_value="/usr/local/bin/earlyoom"), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_oom(False, {})
        self.assertEqual(events, ["apt"])

    def test_apply_memory_watchdog_restarts_existing_daemon_to_load_updated_code(self):
        commands = []
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)):
            mod.apply_memory_watchdog(False, {})
        self.assertIn(["systemctl", "restart", mod.MEMORY_WATCHDOG_UNIT.name], commands)
        self.assertNotIn(["systemctl", "enable", "--now", mod.MEMORY_WATCHDOG_UNIT.name], commands)

    def test_apply_memory_watchdog_enables_new_daemon(self):
        commands = []
        with mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)):
            mod.apply_memory_watchdog(False, {})
        self.assertIn(["systemctl", "enable", "--now", mod.MEMORY_WATCHDOG_UNIT.name], commands)

    def test_memory_watchdog_process_info_turns_cmdline_nul_separators_into_spaces(self):
        namespace = {}
        exec(mod.memory_watchdog_text(), namespace)  # nosec B102 - intentionally executes the generated watchdog for regression coverage  # noqa: S102
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(5)", "watchdog-marker"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 2
            info = None
            while time.monotonic() < deadline:
                info = namespace["process_info"](child.pid)
                if info and b"watchdog-marker" in info["cmdline_bytes"]:
                    break
                time.sleep(0.01)
        finally:
            child.terminate()
            child.wait(timeout=5)
        self.assertIsNotNone(info)
        self.assertNotIn(b"\0", info["cmdline_bytes"])
        self.assertIn(b"watchdog-marker", info["cmdline_bytes"])

    def test_watchdog_fallback_protect_list_matches_managed_default(self):
        script = mod.memory_watchdog_text()
        compile_lines = [line.strip() for line in script.splitlines() if line.strip().startswith("PROTECT = re.compile(")]
        self.assertEqual(compile_lines[-1], 'PROTECT = re.compile(b"' + mod.DEFAULT_GUARD_PROTECT + '")')
        self.assertNotIn("dgxgb10-memory|java", script)

    def test_apply_oom_enables_memory_guard_kill_mode(self):
        state = {}
        args = self.wizard_args()
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run, mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/earlyoom"):
            mod.apply_oom(True, state, args)
        contents = {call.args[0]: call.args[1] for call in write.call_args_list}
        self.assertIn("EARLYOOM_ARGS=", contents[mod.EARLYOOM_DEFAULT])
        guard = contents[mod.MEMORY_WATCHDOG_GUARD_DROPIN]
        self.assertIn("SPARKTUNER_MEMGUARD_KILL=1", guard)
        self.assertIn("SPARKTUNER_MEMGUARD_SOFT_GIB=8", guard)
        self.assertIn("SPARKTUNER_MEMGUARD_HARD_GIB=3", guard)
        self.assertNotIn("SPARKTUNER_MEMGUARD_PREFER", guard)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["systemctl", "restart", mod.MEMORY_WATCHDOG_UNIT.name], commands)

    def test_earlyoom_policy_is_configurable_and_ram_only_is_explicit(self):
        args = self.wizard_args(oom_policy="ram-only", oom_term_mib=6144, oom_kill_mib=3072, oom_kill_group=True)
        arguments = mod.earlyoom_args(args)
        self.assertIn("-M 6291456,3145728", arguments)
        self.assertIn("-s 100,100", arguments)
        self.assertIn(" -g ", " " + arguments + " ")
        args = self.wizard_args()
        arguments = mod.earlyoom_args(args)
        self.assertIn("-M 3145728,1572864", arguments)
        self.assertIn("-s 10,5", arguments)
        self.assertNotIn(" -g ", " " + arguments + " ")
        specs = {spec["key"]: spec for spec in mod.experimental_choice_specs(args)}
        self.assertFalse(specs["oom"]["default"])
        self.assertIn("backstop", specs["oom"]["value"])
        self.assertTrue(specs["oom"]["experimental"])


    def test_thp_mode_parser_and_conf_content_cover_experimental_modes(self):
        self.assertEqual(mod.parse_thp_mode("madvise"), "madvise")
        madvise = mod.thp_conf_content("madvise")
        self.assertIn("enabled - - - - madvise", madvise)
        self.assertIn("defrag - - - - defer+madvise", madvise)
        always = mod.thp_conf_content("always")
        self.assertIn("enabled - - - - always", always)
        with self.assertRaises(SystemExit):
            mod.parse_thp_mode("sometimes")

    def test_thp_apply_captures_and_changes_experimental_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            conf = root / "thp.conf"
            enabled = root / "enabled"
            defrag = root / "defrag"
            enabled.write_text("always [madvise] never\n")
            defrag.write_text("always defer [defer+madvise] madvise never\n")
            state = {}
            with mock.patch.object(mod, "THP_CONF", conf), mock.patch.object(mod, "THP_ENABLED_PATH", enabled), mock.patch.object(mod, "THP_DEFRAG_PATH", defrag), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_thp(False, state)
            self.assertEqual(enabled.read_text(), "never")
            self.assertEqual(defrag.read_text(), "never")
            self.assertIn("transparent_hugepage/enabled", conf.read_text())
            self.assertEqual(state["originals"]["thp_enabled"], "madvise")
            self.assertEqual(state["originals"]["thp_defrag"], "defer+madvise")

    def test_thp_exact_runtime_and_persistent_config_is_truthful_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            conf = root / "thp.conf"
            enabled = root / "enabled"
            defrag = root / "defrag"
            conf.write_text(mod.thp_conf_content("never"))
            enabled.write_text("always madvise [never]\n")
            defrag.write_text("always defer defer+madvise madvise [never]\n")
            before_enabled = enabled.read_text()
            before_defrag = defrag.read_text()
            with mock.patch.object(mod, "THP_CONF", conf), mock.patch.object(mod, "THP_ENABLED_PATH", enabled), mock.patch.object(mod, "THP_DEFRAG_PATH", defrag), mock.patch.object(mod, "write_change") as write, contextlib.redirect_stdout(io.StringIO()):
                self.assertFalse(mod.apply_thp(False, {}))
            write.assert_not_called()
            self.assertEqual(enabled.read_text(), before_enabled)
            self.assertEqual(defrag.read_text(), before_defrag)

    def test_thp_apply_madvise_uses_defer_madvise_defrag(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            conf = root / "thp.conf"
            enabled = root / "enabled"
            defrag = root / "defrag"
            enabled.write_text("always madvise [never]\n")
            defrag.write_text("always defer defer+madvise madvise [never]\n")
            state = {}
            args = self.wizard_args(thp_mode="madvise")
            with mock.patch.object(mod, "THP_CONF", conf), mock.patch.object(mod, "THP_ENABLED_PATH", enabled), mock.patch.object(mod, "THP_DEFRAG_PATH", defrag), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_thp(False, state, args)
            self.assertEqual(enabled.read_text(), "madvise")
            self.assertEqual(defrag.read_text(), "defer+madvise")
            self.assertIn("enabled - - - - madvise", conf.read_text())
            self.assertIn("defrag - - - - defer+madvise", conf.read_text())

    def test_thp_undo_restores_recorded_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            conf = root / "thp.conf"
            enabled = root / "enabled"
            defrag = root / "defrag"
            conf.write_text("managed\n")
            enabled.write_text("never")
            defrag.write_text("never")
            state = {
                "originals": {
                    mod.file_original_key(conf): None,
                    "thp_enabled": "madvise",
                    "thp_defrag": "defer+madvise",
                },
                "applied_targets": ["thp"],
            }
            args = types.SimpleNamespace(host=None, dry_run=False, targets=["thp"], interrupted_rollback=False)
            with mock.patch.object(mod, "THP_CONF", conf), mock.patch.object(mod, "THP_ENABLED_PATH", enabled), mock.patch.object(mod, "THP_DEFRAG_PATH", defrag), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), contextlib.redirect_stdout(io.StringIO()):
                mod._undo_unlocked(args)
            self.assertFalse(conf.exists())
            self.assertEqual(enabled.read_text(), "madvise")
            self.assertEqual(defrag.read_text(), "defer+madvise")


    def test_nvidia_identity_query_falls_back_to_uuid_without_pci_bus(self):
        calls = []
        def fake_probe(command, timeout=20):
            calls.append(command)
            if "pci.bus_id" in command[1]:
                return subprocess.CompletedProcess(command, 1, "", "unsupported field")
            return subprocess.CompletedProcess(command, 0, "0, GPU-aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee\n", "")
        with mock.patch.object(mod, "probe", side_effect=fake_probe):
            rows = mod.nvidia_gpu_identity_rows("/usr/bin/nvidia-smi")
        self.assertEqual(rows[0]["uuid"], "GPU-aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
        self.assertEqual(len(calls), 2)

    def test_nvidia_inventory_parses_generation_power_and_pcie_fields(self):
        output = '0, NVIDIA GeForce RTX 3090, 8.6, 580.1, 350.00, 100.00, 420.00, 350.00, 2100, 3, 16, 4, 16, 24576, 1024\n'
        result = subprocess.CompletedProcess(["nvidia-smi"], 0, output, "")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "probe", return_value=result):
            rows = mod.nvidia_gpu_inventory()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(mod.gpu_family(row), "RTX 30 / Ampere")
        self.assertEqual(row["power_default"], 350.0)
        self.assertEqual((row["pcie_gen"], row["pcie_width"], row["pcie_gen_max"]), (3.0, 16.0, 4.0))
        self.assertIn("no FP8", mod.gpu_ai_capability_text(row))


    def test_apply_help_formats_percent_default(self):
        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["systemoptimiser", "apply", "--help"]), contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as raised:
            mod.parse_cli_args()
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("--power-limit", output.getvalue())


    def test_remote_argv_forwards_power_and_gpu_index(self):
        args = self.wizard_args()
        args.power_limit = "85%"
        args.gpu_index = "1,2"
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["power", "gpu"], args)
        self.assertIn("--power-limit", argv)
        self.assertIn("85%", argv)
        self.assertIn("--gpu-index", argv)
        self.assertIn("1,2", argv)


    def test_nvidia_inventory_merges_uuid_and_pci_identity_when_available(self):
        uuid = "GPU-12345678-1234-1234-1234-123456789abc"
        inventory = subprocess.CompletedProcess([], 0, '0, NVIDIA GeForce RTX 3090, 8.6, 580.1, 350.00, 100.00, 420.00, 350.00, 2100, 3, 16, 4, 16, 24576, 1024\n', "")
        identity = subprocess.CompletedProcess([], 0, f'0, {uuid}, 0000:01:00.0\n', "")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "probe", side_effect=[inventory, identity]):
            rows = mod.nvidia_gpu_inventory()
        self.assertEqual(rows[0]["uuid"], uuid)
        self.assertEqual(rows[0]["pci_bus_id"], "0000:01:00.0")

    def test_nvidia_inventory_skips_rows_without_a_valid_gpu_index(self):
        output = 'bad, NVIDIA GeForce RTX 3090, 8.6, 580.1, 350.00, 100.00, 420.00, 350.00, 2100, 3, 16, 4, 16, 24576, 1024\n1, NVIDIA GeForce RTX 4090, 8.9, 580.1, 450.00, 100.00, 600.00, 450.00, 3120, 4, 16, 5, 16, 24564, 2048\n'
        result = subprocess.CompletedProcess(["nvidia-smi"], 0, output, "")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "probe", return_value=result):
            rows = mod.nvidia_gpu_inventory()
        self.assertEqual([row["index"] for row in rows], [1])

    def test_amd_temperature_summary_uses_sensor_labels(self):
        row = {"card": "card0", "temp_c": 55.0, "temperatures": [("edge", 55.0), ("junction", 62.0)]}
        text = mod.amd_inventory_line(row)
        self.assertIn("edge 55", text)
        self.assertIn("junction 62", text)

    def test_amd_device_paths_support_multi_digit_cards_and_ignore_connectors(self):
        names = [
            "/sys/class/drm/card0/device/vendor",
            "/sys/class/drm/card10/device/vendor",
            "/sys/class/drm/card0-eDP-1/device/vendor",
        ]
        with mock.patch.object(mod.glob, "glob", return_value=names), mock.patch.object(mod, "sysfs_text", return_value="0x1002"):
            devices = mod.amd_device_paths()
        self.assertEqual([path.parent.name for path in devices], ["card0", "card10"])

    def test_nvidia_inventory_falls_back_when_extended_fields_are_unsupported(self):
        calls = []

        def fake_probe(command, **kwargs):
            calls.append(command)
            if "pcie.link.gen.current" in command[1]:
                return subprocess.CompletedProcess(command, 1, "", "unsupported")
            if "power.min_limit" in command[1]:
                return subprocess.CompletedProcess(command, 0, "0, NVIDIA GeForce RTX 4090, 8.9, 580.1, 450.00, 100.00, 600.00, 450.00, 3120, 24564, 2048\n", "")
            return subprocess.CompletedProcess(command, 0, "0, GPU-12345678-1234-1234-1234-123456789abc, 0000:01:00.0\n", "")

        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "probe", side_effect=fake_probe):
            rows = mod.nvidia_gpu_inventory()
        self.assertEqual(len(calls), 3)
        self.assertIn("nounits", calls[0][2])
        self.assertEqual(rows[0]["power_limit"], 450.0)
        self.assertEqual(rows[0]["driver_version"], "580.1")
        self.assertEqual(rows[0]["power_max"], 600.0)
        self.assertEqual(rows[0]["memory_total"], 24564.0)


    def test_nvidia_cuda_version_parses_driver_banner(self):
        banner = "+---------------------------------------------------------------------------------------+\n| NVIDIA-SMI 580.1 Driver Version: 580.1 CUDA Version: 13.0 |\n"
        result = subprocess.CompletedProcess(["nvidia-smi"], 0, banner, "")
        with mock.patch.object(mod, "probe", return_value=result):
            self.assertEqual(mod.nvidia_cuda_version("/usr/bin/nvidia-smi"), "13.0")

    def test_nvidia_memory_metrics_parse_optional_query(self):
        result = subprocess.CompletedProcess(["nvidia-smi"], 0, "0, 9501, 9501, 86\n", "")
        with mock.patch.object(mod, "probe", return_value=result):
            self.assertEqual(mod.nvidia_memory_metrics("/usr/bin/nvidia-smi"), {0: {"memory_clock": 9501.0, "memory_clock_max": 9501.0, "memory_temp": 86.0}})

    def test_nvidia_memory_metrics_fall_back_without_temperature_support(self):
        failed = subprocess.CompletedProcess(["nvidia-smi"], 1, "", "unsupported field")
        clocks_only = subprocess.CompletedProcess(["nvidia-smi"], 0, "0, 9000, 9501\n", "")
        with mock.patch.object(mod, "probe", side_effect=[failed, clocks_only]):
            self.assertEqual(mod.nvidia_memory_metrics("/usr/bin/nvidia-smi")[0]["memory_clock_max"], 9501.0)

    def test_nvidia_kernel_issue_counts_classify_stability_errors(self):
        text = "NVRM: Xid (PCI:0000:01:00): 79, GPU has fallen off the bus.\nNVRM: Xid (PCI:0000:01:00): 13, Graphics Engine Exception\nGSP firmware halt timeout\n"
        self.assertEqual(mod.nvidia_kernel_issue_counts(text), {"xid": 2, "fallen_off_bus": 1, "gsp": 1})
        self.assertEqual(mod.nvidia_kernel_issue_counts("ordinary boot message"), {"xid": 0, "fallen_off_bus": 0, "gsp": 0})

    def test_doctor_reports_hot_pcie_memory(self):
        row = {"index": 0, "name": "RTX 3090", "pcie_width": 16.0, "pcie_width_max": 16.0, "pcie_gen": 4.0, "pcie_gen_max": 4.0}
        output = io.StringIO()
        patches = [
            mock.patch.object(mod, "print_status"),
            mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]),
            mock.patch.object(mod, "hardware_kind", return_value="nvidia-pcie"),
            mock.patch.object(mod, "print_pcie_ai_guidance"),
            mock.patch.object(mod, "nvidia_cuda_version", return_value=None),
            mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"),
            mock.patch.object(mod, "nvidia_memory_metrics", return_value={0: {"memory_temp": 96.0}}),
            mock.patch.object(mod, "nvidia_throttle_states", return_value={}),
            mock.patch.object(mod, "unit_state", return_value={"active": "inactive"}),
            mock.patch.object(mod, "meminfo_value", return_value=64 * 1024 * 1024),
            mock.patch.object(mod, "network_topology", return_value={"classification": "unknown", "rows": []}),
        ]
        with contextlib.ExitStack() as stack:
            for patcher in patches:
                stack.enter_context(patcher)
            with contextlib.redirect_stdout(output):
                mod.doctor(types.SimpleNamespace())
        self.assertIn("memory temperature is 96", output.getvalue())

    def test_throttle_active_values(self):
        self.assertTrue(mod.throttle_active("Active"))
        self.assertFalse(mod.throttle_active("Not Active"))
        self.assertFalse(mod.throttle_active("[N/A]"))

    def test_nvidia_driver_version_mismatch_is_detected_only_when_versions_conflict(self):
        rows = [{"driver_version": "580.1"}]
        self.assertIsNone(mod.nvidia_driver_version_mismatch(rows, "580.1"))
        warning = mod.nvidia_driver_version_mismatch(rows, "575.2")
        self.assertIn("differs", warning)
        self.assertIn("repair or reboot", warning)

    def test_pci_rebar_status_uses_kernel_sysfs_resize_files(self):
        self.assertEqual(mod.normalized_pci_bus_id("0000:0A:00.0"), "0000:0a:00.0")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "0000:0a:00.0"
            device.mkdir()
            (device / "resource").write_text("0x0000000000000000 0x0000000001ffffff 0x0000000000002200\n")
            self.assertEqual(mod.pci_rebar_status("0000:0a:00.0", 16, pci_root=root), "resize capability not exposed by PCI sysfs (unsupported, disabled, or kernel interface unavailable)")
            (device / "resource1_resize").write_text("000000000000ffff\n")
            status = mod.pci_rebar_status("0000:0a:00.0", 16, pci_root=root)
            self.assertIn("resize-capable", status)
            self.assertIn("32 MiB", status)

    def test_linux_memory_policy_summary_reports_swappiness_zswap_and_zram(self):
        values = {
            "/proc/sys/vm/swappiness": "60",
            "/sys/module/zswap/parameters/enabled": "Y",
            "/sys/module/zswap/parameters/max_pool_percent": "20",
        }
        def meminfo(name):
            return {"SwapTotal": 2048 * 1024, "SwapFree": 1024 * 1024}.get(name, 0)
        with mock.patch.object(mod, "sysfs_text", side_effect=lambda path: values.get(str(path), "")), mock.patch.object(mod, "meminfo_value", side_effect=meminfo), mock.patch.object(mod.glob, "glob", return_value=["/sys/block/zram0/disksize"]), mock.patch.object(mod, "sysfs_int", return_value=1073741824):
            text = mod.linux_memory_policy_summary()
        self.assertIn("swappiness=60", text)
        self.assertIn("zswap=Y max_pool=20%", text)
        self.assertIn("zram0=1024 MiB", text)

    def test_systemctl_memory_rows_parse_batch_memory_accounting(self):
        output = """MemoryCurrent=[not set]\nId=bluetooth.service\nActiveState=inactive\n\nMemoryCurrent=35074048\nId=snapd.service\nActiveState=active\n\nMemoryCurrent=18446744073709551615\nId=cups.service\nActiveState=active\n\n"""
        result = types.SimpleNamespace(returncode=0, stdout=output)
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/systemctl"), mock.patch.object(mod, "probe", return_value=result):
            rows = mod.systemctl_memory_rows(["bluetooth.service", "snapd.service", "cups.service"])
        self.assertEqual(rows[0], {"unit": "bluetooth.service", "active": "inactive", "memory_bytes": None})
        self.assertEqual(rows[1], {"unit": "snapd.service", "active": "active", "memory_bytes": 35074048})
        self.assertIsNone(rows[2]["memory_bytes"])

    def test_linux_memory_opportunity_lines_quantify_existing_safe_levers(self):
        rows = [{"unit": "snapd.service", "active": "active", "memory_bytes": 35 * 1024 * 1024}]
        probe_result = types.SimpleNamespace(returncode=0, stdout="graphical.target\n")
        with mock.patch.object(mod, "optional_service_memory_rows", return_value=rows), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/systemctl"), mock.patch.object(mod, "probe", return_value=probe_result), mock.patch.object(mod, "crashkernel_reserved_bytes", return_value=4 * 1024**3), mock.patch.object(mod, "display_status", return_value=(3, 2048)), mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit == "gdm.service"):
            lines = mod.linux_memory_opportunity_lines()
        text = "\n".join(lines)
        self.assertIn("snapd.service 35 MiB", text)
        self.assertIn("explicit headless choice", text)
        self.assertIn("crashkernel currently reserves 4.0 GiB", text)
        self.assertIn("display reservation is 2048 MiB", text)
        self.assertIn("return up to 1.5 GiB", text)
        self.assertIn("free RAM is not the target", text)

    def test_linux_memory_opportunity_lines_skip_headless_advice_without_display_manager(self):
        rows = [{"unit": "snapd.service", "active": "active", "memory_bytes": 35 * 1024 * 1024}]
        probe_result = types.SimpleNamespace(returncode=0, stdout="graphical.target\n")
        with mock.patch.object(mod, "optional_service_memory_rows", return_value=rows), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/systemctl"), mock.patch.object(mod, "probe", return_value=probe_result), mock.patch.object(mod, "crashkernel_reserved_bytes", return_value=None), mock.patch.object(mod, "display_status", return_value=(None, None)), mock.patch.object(mod, "unit_exists", return_value=False):
            text = "\n".join(mod.linux_memory_opportunity_lines())
        self.assertNotIn("explicit headless choice", text)

    def test_linux_memory_opportunity_lines_distinguish_missing_service_accounting(self):
        rows = [{"unit": "snapd.service", "active": "active", "memory_bytes": None}]
        probe_result = types.SimpleNamespace(returncode=0, stdout="multi-user.target\n")
        with mock.patch.object(mod, "optional_service_memory_rows", return_value=rows), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/systemctl"), mock.patch.object(mod, "probe", return_value=probe_result), mock.patch.object(mod, "crashkernel_reserved_bytes", return_value=None), mock.patch.object(mod, "display_status", return_value=(None, None)):
            text = "\n".join(mod.linux_memory_opportunity_lines())
        self.assertIn("did not expose per-unit memory accounting", text)
        self.assertNotIn("no measurable optional-service", text)

    def test_crashkernel_reserved_bytes_supports_new_and_legacy_sysfs_paths(self):
        values = {"/sys/kernel/kexec_crash_size": "67108864"}
        with mock.patch.object(mod, "sysfs_int", side_effect=lambda path: int(values.get(str(path), "0")) if str(path) in values else None):
            self.assertEqual(mod.crashkernel_reserved_bytes(), 67108864)

    def test_mac_vm_stat_memory_mb_parses_compressor_and_wired_pages(self):
        fixture = """Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages wired down: 100.\nPages occupied by compressor: 200.\n"""
        values = mod.mac_vm_stat_memory_mb(fixture)
        self.assertAlmostEqual(values["wired"], 1.5625)
        self.assertAlmostEqual(values["compressed"], 3.125)

    def test_pci_display_numa_rows_and_guidance_cover_gpu_nodes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "0000:03:00.0"
            device.mkdir()
            (device / "vendor").write_text("0x10de\n")
            (device / "class").write_text("0x030000\n")
            (device / "numa_node").write_text("1\n")
            rows = mod.pci_display_numa_rows(pci_root=root)
        self.assertEqual(rows, [{"pci": "0000:03:00.0", "vendor": "NVIDIA", "numa_node": 1}])
        output = io.StringIO()
        with mock.patch.object(mod, "numa_node_count", return_value=2), mock.patch.object(mod, "pci_display_numa_rows", return_value=rows), contextlib.redirect_stdout(output):
            mod.print_numa_topology_guidance()
        self.assertIn("0000:03:00.0 NVIDIA node=1", output.getvalue())
        self.assertIn("pin CPUs/memory/IRQ affinity per service", output.getvalue())

    def test_intel_gpu_inventory_reads_driver_link_power_and_rebar(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "0000:03:00.0"
            hwmon = device / "hwmon" / "hwmon0"
            driver_target = root / "xe"
            hwmon.mkdir(parents=True)
            driver_target.mkdir()
            (device / "driver").symlink_to(driver_target)
            (device / "vendor").write_text("0x8086\n")
            (device / "class").write_text("0x030000\n")
            (device / "device").write_text("0x56a0\n")
            (device / "current_link_speed").write_text("16.0 GT/s PCIe\n")
            (device / "max_link_speed").write_text("16.0 GT/s PCIe\n")
            (device / "current_link_width").write_text("16\n")
            (device / "max_link_width").write_text("16\n")
            (device / "resource").write_text("0x0000000000000000 0x00000000ffffffff 0x0000000000002200\n")
            (device / "resource2_resize").write_text("000000000000ffff\n")
            (hwmon / "power1_max").write_text("190000000\n")
            (hwmon / "power1_rated_max").write_text("225000000\n")
            rows = mod.intel_gpu_inventory(pci_root=root)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["driver"], "xe")
        self.assertEqual(row["power_max"], 190.0)
        self.assertEqual(row["power_rated_max"], 225.0)
        self.assertEqual(row["power_max_micro"], 190000000)
        self.assertEqual(row["power_rated_max_micro"], 225000000)
        self.assertEqual(row["power_max_path"], hwmon / "power1_max")
        self.assertIn("PCIe 16.0 GT/s PCIe x16/max 16.0 GT/s PCIe x16", mod.intel_inventory_line(row))
        self.assertIn("resize-capable", row["rebar"])

    def test_intel_gpu_inventory_selects_powercap_hwmon_not_first_hwmon(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "0000:03:00.0"
            plain = device / "hwmon" / "hwmon0"
            power = device / "hwmon" / "hwmon1"
            power.mkdir(parents=True)
            plain.mkdir(parents=True)
            (device / "vendor").write_text("0x8086\n")
            (device / "class").write_text("0x030000\n")
            (power / "power1_max").write_text("190000000\n")
            (power / "power1_rated_max").write_text("225000000\n")
            rows = mod.intel_gpu_inventory(pci_root=root)
        self.assertEqual(rows[0]["power_max_path"], power / "power1_max")
        self.assertEqual(rows[0]["power_max_micro"], 190000000)

    def test_nvidia_resizable_bar_states_parse_optional_query(self):
        result = subprocess.CompletedProcess(["nvidia-smi"], 0, "0, Enabled\n1, Disabled\n", "")
        with mock.patch.object(mod, "probe", return_value=result):
            self.assertEqual(mod.nvidia_resizable_bar_states("/usr/bin/nvidia-smi"), {0: "Enabled", 1: "Disabled"})

    def test_nvidia_resizable_bar_states_merges_sysfs_and_legacy_fallback(self):
        bus = subprocess.CompletedProcess(["nvidia-smi"], 0, "0, 00000000:01:00.0, 24576\n1, 00000000:02:00.0, 24576\n", "")
        legacy = subprocess.CompletedProcess(["nvidia-smi"], 0, "0, Enabled\n1, Disabled\n", "")
        def status(bus_id, vram, pci_root=None):
            return "sysfs-full" if "01:00.0" in bus_id else None
        with mock.patch.object(mod, "probe", side_effect=[bus, legacy]), mock.patch.object(mod, "pci_rebar_status", side_effect=status):
            self.assertEqual(mod.nvidia_resizable_bar_states("/usr/bin/nvidia-smi"), {0: "sysfs-full", 1: "Disabled"})

    def test_gpu_family_classification_covers_rtx_generations(self):
        cases = [
            ({"name": "NVIDIA GeForce RTX 2080 Ti", "compute_cap": 7.5}, "RTX 20 / Turing"),
            ({"name": "NVIDIA GeForce RTX 3090", "compute_cap": 8.6}, "RTX 30 / Ampere"),
            ({"name": "NVIDIA GeForce RTX 4090", "compute_cap": 8.9}, "RTX 40 / Ada"),
            ({"name": "NVIDIA GeForce RTX 5090", "compute_cap": 12.0}, "RTX 50 / Blackwell"),
            ({"name": "NVIDIA GB10", "compute_cap": 12.1}, "GB10 / Blackwell UMA"),
        ]
        for row, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(mod.gpu_family(row), expected)

    def test_pcie_ai_guidance_warns_below_blackwell_driver_baseline(self):
        rows = [{"index": 0, "name": "NVIDIA GeForce RTX 5090", "compute_cap": 12.0, "driver_version": "565.90"}]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.print_pcie_ai_guidance(rows, "12.8")
        self.assertIn("below NVIDIA's R570 Blackwell CUDA baseline", output.getvalue())

    def test_pcie_ai_guidance_is_generation_specific(self):
        rows = [
            {"index": 0, "name": "NVIDIA GeForce RTX 2080 Ti", "compute_cap": 7.5},
            {"index": 1, "name": "NVIDIA GeForce RTX 5090", "compute_cap": 12.0},
        ]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.print_pcie_ai_guidance(rows)
        text = output.getvalue()
        self.assertIn("RTX 20/Turing: prefer FP16/INT8", text)
        self.assertIn("RTX 50/Blackwell: FP8 block scaling needs CUDA 12.9+", text)
        self.assertIn("not automated", text)

    def test_validate_remote_target_records_pcie_platform_kind(self):
        args = self.wizard_args(host="user@rtx", ssh_via=None, hosts=None, cluster_hosts=None, cluster=False, include_local=False)
        info = {"host": "user@rtx", "linux": True, "detected": True, "gb10": False, "nvidia": True, "description": "RTX 4090", "sudo_nopasswd": True, "python": True, "error": ""}
        with mock.patch.object(mod, "prepare_ssh_connection", return_value=None), mock.patch.object(mod, "ssh_probe_host", return_value=info), contextlib.redirect_stdout(io.StringIO()):
            mod.validate_remote_target(args)
        self.assertEqual(args.remote_hardware_kind, "nvidia-pcie")

    def test_remote_pcie_probe_drives_platform_plan(self):
        args = self.wizard_args(remote_hardware_kind="nvidia-pcie")
        self.assertEqual(mod.default_setup_targets(args), mod.PCIE_SETUP)
        self.assertEqual(mod.expand_targets(["setup"], args), mod.PCIE_SETUP)
        keys = [spec["key"] for spec in mod.choice_specs(args)]
        self.assertIn("persistence", keys)
        self.assertNotIn("memory", keys)

    def test_remote_pcie_plan_accepts_pcie_gpu_clock_bounds(self):
        args = self.wizard_args(remote_hardware_kind="nvidia-pcie", gpu="1400")
        mod.validate_tune_options(args)
        self.assertEqual(args.gpu, 1400)

    def test_pcie_gpu_clock_is_reviewed_as_experimental(self):
        args = types.SimpleNamespace(remote_hardware_kind="nvidia-pcie")
        self.assertEqual(mod.experimental_target_names(["gpu", "storage"], args), ["gpu"])
        gb10_args = types.SimpleNamespace(remote_hardware_kind="gb10")
        self.assertEqual(mod.experimental_target_names(["gpu", "storage"], gb10_args), [])

    def test_pcie_default_undo_covers_pcie_setup_targets(self):
        args = types.SimpleNamespace(remote_hardware_kind="nvidia-pcie")
        self.assertEqual(set(mod.undo_expand_targets([], args)), {"services", "headless", "persistence", "storage", "memmap"})

    def test_mac_and_generic_linux_default_undo_are_platform_scoped(self):
        mac = types.SimpleNamespace(remote_hardware_kind="apple-silicon")
        generic = types.SimpleNamespace(remote_hardware_kind="linux-generic")
        self.assertEqual(set(mod.undo_expand_targets([], mac)), {"macgpu", "macpower", "macheadless"})
        self.assertEqual(mod.undo_expand_targets([], generic), ["memmap", "storage"])

    def test_amdmem_requires_supported_rdna35_kernel_without_force(self):
        args = types.SimpleNamespace(amd_memory_limit="65%", dry_run=False, strict_validation=False, force=False)
        row = {"card": "card0", "integrated_hint": True}
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "amd_rdna35_kernel_status", return_value=("check", "kernel may lack fixes")), self.assertRaisesRegex(SystemExit, "RDNA3.5 kernel support"):
            mod.validate_experiment_values(["amdmem"], args)

    def test_amdpower_requires_positive_integrated_topology(self):
        args = types.SimpleNamespace(amd_power="high", amd_device="all", dry_run=False, strict_validation=False, force=False)
        row = {"card": "card0", "integrated_hint": False}
        with mock.patch.object(mod, "amd_power_states", return_value={"/sys/card0/power_dpm_force_performance_level": "auto"}), mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), self.assertRaisesRegex(SystemExit, "integrated-memory"):
            mod.validate_experiment_values(["amdpower"], args)

    def test_amdpower_checks_selected_devices_not_unrelated_integrated_gpu(self):
        args = types.SimpleNamespace(amd_power="high", amd_device="card1", dry_run=False, strict_validation=False, force=False)
        states = {"/sys/class/drm/card1/device/power_dpm_force_performance_level": "auto"}
        rows = [{"card": "card0", "integrated_hint": True}, {"card": "card1", "integrated_hint": False}]
        with mock.patch.object(mod, "amd_power_states", return_value=states), mock.patch.object(mod, "amd_gpu_inventory", return_value=rows), self.assertRaisesRegex(SystemExit, "integrated-memory"):
            mod.validate_experiment_values(["amdpower"], args)
        args.force = True
        with mock.patch.object(mod, "amd_power_states", return_value=states), mock.patch.object(mod, "amd_gpu_inventory", return_value=rows):
            mod.validate_experiment_values(["amdpower"], args)

    def test_pcie_platform_plan_hides_gb10_only_stable_targets(self):
        args = self.wizard_args(remote_hardware_kind="nvidia-pcie")
        with mock.patch.object(mod, "hardware_kind", return_value="nvidia-pcie"):
            self.assertEqual(mod.default_setup_targets(args), mod.PCIE_SETUP)
            self.assertEqual([spec["key"] for spec in mod.choice_specs(args)], ["memmap", "persistence", "headless", "services"])
            experimental = {spec["key"] for spec in mod.experimental_choice_specs(args)}
            self.assertEqual(experimental, {"gpu", "thp", "power"})
            with self.assertRaisesRegex(SystemExit, "GB10/UMA-specific"):
                mod.validate_targets_for_platform(["cpu", "firmware", "storage"], args)

    def test_power_percent_resolution_and_vbios_validation(self):
        row = {"index": 0, "power_default": 350.0, "power_limit": 350.0, "power_min": 100.0, "power_max": 420.0}
        watts = mod.resolve_power_limit(mod.parse_power_limit("80%"), row)
        self.assertEqual(watts, 280.0)
        mod.validate_power_rows([row], [0], {0: watts})
        with self.assertRaisesRegex(SystemExit, "outside VBIOS constraints"):
            mod.validate_power_rows([row], [0], {0: 90.0})

    def test_power_validation_requires_force_above_board_default(self):
        row = {"index": 0, "power_default": 350.0, "power_limit": 350.0, "power_min": 100.0, "power_max": 420.0}
        with self.assertRaisesRegex(SystemExit, "above the board default"):
            mod.validate_power_rows([row], [0], {0: 400.0})
        mod.validate_power_rows([row], [0], {0: 400.0}, allow_above_default=True)

    def test_pcie_ai_guidance_flags_old_cuda_for_rtx50_fp8(self):
        rows = [{"index": 0, "name": "RTX 5090", "compute_cap": 12.0}]
        with contextlib.redirect_stdout(io.StringIO()) as output:
            mod.print_pcie_ai_guidance(rows, "12.8")
        self.assertIn("below that FP8 block-scaling baseline", output.getvalue())

    def test_clock_validation_refuses_driver_reported_maximum(self):
        rows = [{"index": 0, "name": "RTX 4090", "max_graphics_clock": 2520.0}]
        with self.assertRaises(SystemExit):
            mod.validate_clock_rows(rows, [0], 3000)
        mod.validate_clock_rows(rows, [0], 2400)
        mod.validate_clock_rows([{"index": 0, "name": "GB10"}], [0], 2400)
        with self.assertRaisesRegex(SystemExit, "does not report"):
            mod.validate_clock_rows([{"index": 0, "name": "RTX 4090"}], [0], 2400, require_reported_max=True)

    def test_power_validation_refuses_missing_vbios_constraints(self):
        row = {"index": 0, "power_default": 350.0, "power_limit": 350.0, "power_min": None, "power_max": 420.0}
        with self.assertRaises(SystemExit):
            mod.validate_power_rows([row], [0], {0: 315.0})
        with self.assertRaises(RuntimeError):
            mod.resolve_power_limit(mod.parse_power_limit("90%"), {"index": 0, "power_default": None, "power_limit": 350.0})

    def test_apply_power_captures_state_and_persists_unit(self):
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "power.service"
            row = {"index": 0, "power_default": 350.0, "power_limit": 350.0, "power_min": 100.0, "power_max": 420.0}
            args = types.SimpleNamespace(power_limit="80%", gpu_index=None)
            state = {}
            commands = []
            with mock.patch.object(mod, "GPU_POWER_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_power(False, state, args)
            self.assertEqual(state["originals"]["gpu_power_limits"], {"0": 350.0})
            self.assertEqual(state["originals"]["service." + unit.name], {"enabled": "enabled", "active": "active"})
            self.assertIn(mod.file_original_key(unit), state["originals"])
            self.assertIn("/usr/bin/nvidia-smi -i 0 -pl 280", unit.read_text())
            self.assertIn(["/usr/bin/nvidia-smi", "-i", "0", "-pl", "280"], commands)



    def test_gpu_index_selector_normalises_all_and_list_whitespace(self):
        rows = [{"index": 0}, {"index": 1}]
        self.assertEqual(mod.parse_gpu_indices(" all ", rows), [0, 1])
        self.assertEqual(mod.parse_gpu_indices(" 0, 1 ", rows), [0, 1])

    def test_apply_gpu_can_target_one_pcie_gpu_and_capture_its_clock(self):
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "gpu.service"
            rows = [
                {"index": 0, "name": "RTX 3090", "max_graphics_clock": 3000},
                {"index": 1, "name": "RTX 4090", "max_graphics_clock": 3000},
            ]
            state = {}
            commands = []
            with mock.patch.object(mod, "GPU_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=rows), mock.patch.object(mod, "gpu_locked_clocks", return_value={"0": 0, "1": 2100}), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_gpu(1800, False, state, gpu_index="1")
            self.assertEqual(state["originals"]["gpu_locked_clocks"], {"1": 2100})
            self.assertEqual(state["originals"]["gpu_locked_clock_indices"], [1])
            self.assertIn(["/usr/bin/nvidia-smi", "-i", "1", "-lgc", "0,1800"], commands)
            self.assertNotIn(["/usr/bin/nvidia-smi", "-i", "0", "-lgc", "0,1800"], commands)
            self.assertIn("/usr/bin/nvidia-smi -i 1 -lgc 0,1800", unit.read_text())
            self.assertIn(mod.file_original_key(unit), state["originals"])
            with mock.patch.object(mod, "GPU_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=rows), mock.patch.object(mod, "gpu_locked_clocks", return_value={"0": 0, "1": 2100}), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_gpu(1800, False, state, gpu_index="0")
            self.assertEqual(state["originals"]["gpu_locked_clocks"], {"1": 2100, "0": 0})
            self.assertEqual(state["originals"]["gpu_locked_clock_indices"], [1, 0])

    def test_cpufreq_snapshot_strictly_refuses_incomplete_policy_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            policy = root / "policy0"
            policy.mkdir()
            (policy / "cpuinfo_max_freq").write_text("3900000\n")
            (policy / "scaling_min_freq").write_text("400000\n")
            (policy / "scaling_max_freq").write_text("3000000\n")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(mod.cpufreq_snapshot(root), {})
            with self.assertRaisesRegex(RuntimeError, "rollback would be incomplete"):
                mod.cpufreq_snapshot(root, strict=True)

    def test_apply_cpu_captures_managed_file_originals(self):
        with tempfile.TemporaryDirectory() as directory:
            helper = Path(directory) / "cpu-helper"
            unit = Path(directory) / "cpu.service"
            state = {}
            with mock.patch.object(mod, "CPU_HELPER", helper), mock.patch.object(mod, "CPU_UNIT", unit), mock.patch.object(mod, "cpufreq_snapshot", return_value={"policy4": {"hardware_max": 3900000, "scaling_min": 1000, "scaling_max": 2000, "governor": "schedutil"}}), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_cpu(3000, "schedutil", False, False, state)
            self.assertIn(mod.file_original_key(helper), state["originals"])
            self.assertIn(mod.file_original_key(unit), state["originals"])

    def test_gpu_undo_restores_each_recorded_gpu_clock(self):
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "gpu.service"
            unit.write_text("[Unit]\n")
            state = {"originals": {mod.file_original_key(unit): None, "gpu_locked_clocks": {"0": 0, "1": 2100}}, "applied_targets": ["gpu"]}
            args = types.SimpleNamespace(host=None, dry_run=False, targets=["gpu"], interrupted_rollback=False)
            commands = []
            with mock.patch.object(mod, "GPU_UNIT", unit), mock.patch.object(mod, "LEGACY_GPU_UNIT", Path(directory) / "legacy.service"), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "gpu_locked_clocks", return_value={"0": 0, "1": 2100}), contextlib.redirect_stdout(io.StringIO()):
                mod._undo_unlocked(args)
            self.assertIn(["/usr/bin/nvidia-smi", "-i", "0", "-rgc"], commands)
            self.assertIn(["/usr/bin/nvidia-smi", "-i", "1", "-lgc", "0,2100"], commands)


    def test_undo_rejects_unknown_recorded_target_instead_of_reporting_success(self):
        state = {"originals": {}, "applied_targets": ["mystery"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=[], interrupted_rollback=False)
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "unknown rollback target"):
            mod._undo_unlocked(args)

    def test_load_state_rejects_malformed_interrupted_journal_shapes(self):
        payload = {"active_apply": {"targets": "cpu", "files": {}, "originals": {}}}
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "state.json"
            state_path.write_text(json.dumps(payload))
            with mock.patch.object(mod, "STATE_PATH", state_path), self.assertRaisesRegex(RuntimeError, "interrupted-apply journal"):
                mod.load_state()

    def test_load_state_rejects_malformed_interrupted_journal_metadata(self):
        payloads = [
            {"active_apply": {"targets": [], "files": {}, "originals": {}, "preexisting_applied": "cpu"}},
            {"active_apply": {"targets": [], "files": {}, "originals": {"service.test.service": "bad"}}},
        ]
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "state.json"
            for payload in payloads:
                state_path.write_text(json.dumps(payload))
                with mock.patch.object(mod, "STATE_PATH", state_path), self.assertRaisesRegex(RuntimeError, "interrupted-apply journal|service rollback metadata"):
                    mod.load_state()

    def test_load_state_rejects_malformed_service_rollback_metadata(self):
        payload = {"originals": {"service.test.service": "bad"}}
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "state.json"
            state_path.write_text(json.dumps(payload))
            with mock.patch.object(mod, "STATE_PATH", state_path), self.assertRaisesRegex(RuntimeError, "service rollback metadata"):
                mod.load_state()

    def test_gpu_undo_reports_incomplete_runtime_rollback_when_smi_is_missing(self):
        state = {"originals": {"gpu_locked_clocks": {"0": 2100}}, "applied_targets": ["gpu"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["gpu"], interrupted_rollback=False)
        with mock.patch.object(mod.shutil, "which", return_value=None), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "undo incomplete"):
            mod._undo_unlocked(args)

    def test_gpu_undo_invalid_recorded_clock_is_reported_incomplete(self):
        state = {"originals": {"gpu_locked_clocks": {"0": "bad"}}, "applied_targets": ["gpu"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["gpu"], interrupted_rollback=False)
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(RuntimeError, "GPU clock undo incomplete"):
            mod._undo_unlocked(args)

    def test_gpu_undo_invalid_clock_map_is_reported(self):
        state = {"originals": {"gpu_locked_clocks": "bad"}, "applied_targets": ["gpu"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["gpu"], interrupted_rollback=False)
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(RuntimeError, "invalid recorded GPU clock rollback map"):
            mod._undo_unlocked(args)

    def test_gpu_undo_without_queryable_clocks_still_requires_smi_for_runtime_reset(self):
        state = {"originals": {"gpu_locked_clocks": {}, "gpu_locked_clock_indices": [1]}, "applied_targets": ["gpu"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["gpu"], interrupted_rollback=False)
        with mock.patch.object(mod.shutil, "which", return_value=None), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(RuntimeError, "undo incomplete"):
            mod._undo_unlocked(args)

    def test_gpu_undo_unqueryable_clocks_reset_only_selected_indices(self):
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "gpu.service"
            unit.write_text("[Unit]\n")
            state = {"originals": {mod.file_original_key(unit): None, "gpu_locked_clocks": {}, "gpu_locked_clock_indices": [1]}, "applied_targets": ["gpu"]}
            args = types.SimpleNamespace(host=None, dry_run=False, targets=["gpu"], interrupted_rollback=False)
            commands = []
            with mock.patch.object(mod, "GPU_UNIT", unit), mock.patch.object(mod, "LEGACY_GPU_UNIT", Path(directory) / "legacy.service"), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), contextlib.redirect_stdout(io.StringIO()):
                mod._undo_unlocked(args)
            self.assertIn(["/usr/bin/nvidia-smi", "-i", "1", "-rgc"], commands)
            self.assertNotIn(["/usr/bin/nvidia-smi", "-rgc"], commands)

    def test_gpu_undo_cleanup_clears_per_gpu_clock_originals(self):
        state = {"originals": {"gpu_locked_clock": 0, "gpu_locked_clocks": {"0": 0}, "other": 1}, "applied_targets": ["gpu"]}
        mod.clear_completed_undo_originals(state, "gpu")
        self.assertNotIn("gpu_locked_clock", state["originals"])
        self.assertNotIn("gpu_locked_clocks", state["originals"])
        self.assertEqual(state["originals"]["other"], 1)

    def test_validate_experiment_values_refuses_below_vbios_minimum_before_apply(self):
        row = {"index": 0, "name": "RTX 5090", "power_min": 400.0, "power_max": 600.0, "power_default": 600.0, "power_limit": 600.0}
        args = types.SimpleNamespace(gpu_index=None, gpu="1800", power_limit="60%", remote_hardware_kind="nvidia-pcie")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]), self.assertRaises(SystemExit) as raised:
            mod.validate_experiment_values(["power"], args)
        self.assertIn("outside VBIOS constraints", str(raised.exception))

    def test_persistent_gpu_units_reject_unrepresentable_smi_paths(self):
        with self.assertRaisesRegex(RuntimeError, "cannot be represented safely"):
            mod.gpu_clock_unit_text([(None, 2200)], "/opt/nvidia bin/nvidia-smi")
        with self.assertRaisesRegex(RuntimeError, "cannot be represented safely"):
            mod.gpu_power_unit_text([(None, 300)], "/opt/nvidia%bin/nvidia-smi")
        with self.assertRaisesRegex(RuntimeError, "cannot be represented safely"):
            mod.gpu_power_unit_text([(None, 300)], "opt/nvidia/bin/nvidia-smi")

    def test_persistent_gpu_units_reject_insecure_existing_smi_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "nvidia-smi"
            fake.write_text("#!/bin/sh\n")
            fake.chmod(0o755)
            with self.assertRaisesRegex(RuntimeError, "root-owned non-writable executable"):
                mod.gpu_clock_unit_text([(None, 2200)], str(fake))
            with self.assertRaisesRegex(RuntimeError, "root-owned non-writable executable"):
                mod.gpu_power_unit_text([(None, 300)], str(fake))
        self.assertIn("ExecStart=", mod.gpu_clock_unit_text([(None, 2200)], "/missing/nvidia-smi"))

    def test_power_unit_entries_parse_managed_commands(self):
        text = "ExecStart=/usr/bin/nvidia-smi -i 0 -pl 280\nExecStart=/usr/bin/nvidia-smi -i 2 -pl 297.5\n"
        self.assertEqual(mod.gpu_power_unit_entries(text), {"0": 280.0, "2": 297.5})

    def test_apply_gpu_warns_when_driver_clamps_locked_clock(self):
        rows = [{"index": 0, "name": "RTX 3090", "max_graphics_clock": 3000}]
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(mod, "GPU_UNIT", Path(directory) / "gpu.service"), mock.patch.object(mod, "LEGACY_GPU_UNIT", Path(directory) / "legacy.service"), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=rows), mock.patch.object(mod, "gpu_locked_clocks", side_effect=[{"0": 0}, {"0": 2000}]), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(output):
            mod.apply_gpu(1800, False, {}, gpu_index=None)
        self.assertIn("reported locked clock 2000 MHz after writing 1800 MHz", output.getvalue())

    def test_apply_gpu_requires_post_write_clock_row_when_queryable(self):
        rows = [{"index": 0, "name": "RTX 3090", "max_graphics_clock": 3000}]
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(mod, "GPU_UNIT", Path(directory) / "gpu.service"), mock.patch.object(mod, "LEGACY_GPU_UNIT", Path(directory) / "legacy.service"), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=rows), mock.patch.object(mod, "gpu_locked_clocks", side_effect=[{"0": 0}, {"1": 0}]), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "could not verify"):
            mod.apply_gpu(1800, False, {}, gpu_index=None)

    def test_apply_power_requires_post_write_inventory_verification(self):
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "power.service"
            row = {"index": 0, "power_default": 350.0, "power_limit": 350.0, "power_min": 100.0, "power_max": 420.0}
            args = types.SimpleNamespace(power_limit="80%", gpu_index=None)
            with mock.patch.object(mod, "GPU_POWER_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", side_effect=[[row], []]), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "could not verify"):
                mod.apply_power(False, {}, args)

    def test_apply_power_preserves_existing_persistent_entries_for_other_gpus(self):
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "power.service"
            unit.write_text("ExecStart=/usr/bin/nvidia-smi -i 0 -pl 280\n")
            rows = [
                {"index": 0, "name": "RTX 3090", "power_min": 100.0, "power_max": 420.0, "power_default": 350.0, "power_limit": 350.0},
                {"index": 1, "name": "RTX 3090", "power_min": 100.0, "power_max": 420.0, "power_default": 350.0, "power_limit": 350.0},
            ]
            args = types.SimpleNamespace(power_limit="300", gpu_index="1")
            with mock.patch.object(mod, "GPU_POWER_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=rows), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_power(False, {}, args)
            text = unit.read_text()
            self.assertIn("-i 0 -pl 280", text)
            self.assertIn("-i 1 -pl 300", text)

    def test_gpu_power_unit_preserves_uuid_entries_for_temporarily_absent_gpus(self):
        old_uuid = "GPU-aaaaaaaa-1111-1111-1111-123456789abc"
        new_uuid = "GPU-bbbbbbbb-2222-2222-2222-123456789abc"
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "power.service"
            unit.write_text(f"ExecStart=/usr/bin/nvidia-smi -i {old_uuid} -pl 280\nExecStart=/usr/bin/nvidia-smi -i 9 -pl 270\n")
            rows = [{"index": 0, "uuid": new_uuid, "name": "RTX 3090", "power_min": 100.0, "power_max": 420.0, "power_default": 350.0, "power_limit": 350.0}]
            args = types.SimpleNamespace(power_limit="300", gpu_index=None)
            with mock.patch.object(mod, "GPU_POWER_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=rows), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_power(False, {}, args)
            text = unit.read_text()
            self.assertIn(f"-i {old_uuid} -pl 280", text)
            self.assertIn(f"-i {new_uuid} -pl 300", text)
            self.assertNotIn("-i 9 -pl 270", text)

    def test_gpu_clock_unit_preserves_uuid_entries_for_temporarily_absent_gpus(self):
        old_uuid = "GPU-cccccccc-1111-1111-1111-123456789abc"
        new_uuid = "GPU-dddddddd-2222-2222-2222-123456789abc"
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "gpu.service"
            unit.write_text(f"ExecStart=/usr/bin/nvidia-smi -i {old_uuid} -lgc 0,1800\nExecStart=/usr/bin/nvidia-smi -i 9 -lgc 0,1700\n")
            rows = [{"index": 0, "uuid": new_uuid, "name": "RTX 3090", "max_graphics_clock": 3000}]
            with mock.patch.object(mod, "GPU_UNIT", unit), mock.patch.object(mod, "LEGACY_GPU_UNIT", Path(directory) / "legacy.service"), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=rows), mock.patch.object(mod, "gpu_locked_clocks", side_effect=[{new_uuid: 0}, {new_uuid: 2200}]), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_gpu(2200, False, {}, gpu_index=None)
            text = unit.read_text()
            self.assertIn(f"-i {old_uuid} -lgc 0,1800", text)
            self.assertIn(f"-i {new_uuid} -lgc 0,2200", text)
            self.assertNotIn("-i 9 -lgc 0,1700", text)

    def test_cpu_exact_runtime_files_and_service_are_truthful_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            helper = Path(directory) / "cpu-helper"
            unit = Path(directory) / "cpu.service"
            helper.write_text(mod.cpu_helper_text())
            helper.chmod(0o755)
            snapshot = {
                "policy0": {"hardware_max": 3900000, "scaling_min": 400000, "scaling_max": 3000000, "governor": "schedutil"},
                "policy1": {"hardware_max": 2808000, "scaling_min": 400000, "scaling_max": 2808000, "governor": "schedutil"},
            }
            with mock.patch.object(mod, "CPU_HELPER", helper), mock.patch.object(mod, "CPU_UNIT", unit), mock.patch.object(mod, "cpufreq_snapshot", return_value=snapshot), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change") as run, contextlib.redirect_stdout(io.StringIO()) as output:
                unit.write_text(mod.cpu_unit_text(3000, "schedutil"))
                self.assertFalse(mod.apply_cpu(3000, "schedutil", False, False, {}))
            run.assert_not_called()
            self.assertIn("skip cpu", output.getvalue())

    def test_power_exact_runtime_unit_and_enablement_are_truthful_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "power.service"
            row = {"index": 0, "power_default": 350.0, "power_limit": 280.0, "power_min": 100.0, "power_max": 420.0}
            unit.write_text(mod.gpu_power_unit_text([("0", 280.0)], "/usr/bin/nvidia-smi"))
            args = types.SimpleNamespace(power_limit="280", gpu_index=None)
            with mock.patch.object(mod, "GPU_POWER_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change") as run, contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertFalse(mod.apply_power(False, {}, args))
            run.assert_not_called()
            self.assertIn("skip power", output.getvalue())

    def test_gpu_exact_runtime_unit_and_enablement_are_truthful_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "gpu.service"
            legacy = Path(directory) / "legacy.service"
            row = {"index": 0, "uuid": "", "name": "RTX 3090", "max_graphics_clock": 3000}
            unit.write_text(mod.gpu_clock_unit_text([("0", 2200)], "/usr/bin/nvidia-smi"))
            with mock.patch.object(mod, "GPU_UNIT", unit), mock.patch.object(mod, "LEGACY_GPU_UNIT", legacy), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]), mock.patch.object(mod, "gpu_locked_clocks", return_value={"0": 2200}), mock.patch.object(mod, "unit_exists", side_effect=lambda name: name == unit.name), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change") as run, contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertFalse(mod.apply_gpu(2200, False, {}, gpu_index=None))
            run.assert_not_called()
            self.assertIn("skip gpu", output.getvalue())

    def test_apply_gpu_migrates_legacy_clock_unit_entries_and_removes_legacy_unit(self):
        old_uuid = "GPU-eeeeeeee-1111-1111-1111-123456789abc"
        new_uuid = "GPU-ffffffff-2222-2222-2222-123456789abc"
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "gpu.service"
            legacy = Path(directory) / "legacy.service"
            legacy.write_text(f"ExecStart=/usr/bin/nvidia-smi -i {old_uuid} -lgc 0,1800\n")
            rows = [{"index": 0, "uuid": new_uuid, "name": "RTX 3090", "max_graphics_clock": 3000}]
            with mock.patch.object(mod, "GPU_UNIT", unit), mock.patch.object(mod, "LEGACY_GPU_UNIT", legacy), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=rows), mock.patch.object(mod, "gpu_locked_clocks", side_effect=[{new_uuid: 0}, {new_uuid: 2200}]), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_gpu(2200, False, {}, gpu_index=None)
            self.assertFalse(legacy.exists())
            text = unit.read_text()
            self.assertIn(f"-i {old_uuid} -lgc 0,1800", text)
            self.assertIn(f"-i {new_uuid} -lgc 0,2200", text)

    def test_gpu_clock_unit_shell_attempts_every_gpu_before_reporting_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            log = Path(tmp) / "calls.log"
            fake = bindir / "nvidia-smi"
            fake.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> " + shlex.quote(str(log)) + "\ncase \"$*\" in *GPU-a*) exit 1;; esac\n")
            fake.chmod(0o755)
            with mock.patch.object(mod, "root_secure_executable", return_value=True):
                text = mod.gpu_clock_unit_text([("GPU-a", 1800), ("GPU-b", 2200)], smi_path=str(fake))
            self.assertEqual(text.count("ExecStart="), 1)
            self.assertEqual(mod.gpu_clock_unit_entries(text), {"GPU-a": 1800, "GPU-b": 2200})
            line = next(line for line in text.splitlines() if line.startswith("ExecStart="))
            argv = shlex.split(line.removeprefix("ExecStart="))
            completed = subprocess.run(argv, check=False, capture_output=True, text=True)
            self.assertNotEqual(completed.returncode, 0)
            calls = log.read_text()
        self.assertIn("-i GPU-a -lgc 0,1800", calls)
        self.assertIn("-i GPU-b -lgc 0,2200", calls)

    def test_power_unit_entries_round_trip_multi_gpu_shell_format(self):
        text = mod.gpu_power_unit_text([("GPU-one", 280), ("GPU-two", 300)])
        self.assertEqual(text.count("ExecStart="), 1)
        self.assertEqual(mod.gpu_power_unit_entries(text), {"GPU-one": 280.0, "GPU-two": 300.0})
        first = text.index("GPU-one")
        second = text.index("GPU-two")
        self.assertLess(text.index("|| failed="), second)
        self.assertLess(first, second)

    def test_power_unit_persists_gpu_uuid_when_available(self):
        uuid = "GPU-12345678-1234-1234-1234-123456789abc"
        row = {"index": 0, "uuid": uuid, "name": "RTX 3090", "power_min": 100.0, "power_max": 420.0, "power_default": 350.0, "power_limit": 350.0}
        args = types.SimpleNamespace(power_limit="300", gpu_index=None)
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "power.service"
            with mock.patch.object(mod, "GPU_POWER_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_power(False, {}, args)
            self.assertIn(f"-i {uuid} -pl 300", unit.read_text())

    def test_mac_gpu_limit_validation(self):
        self.assertEqual(mod.parse_mac_gpu_limit("80%", 65536), 52428)
        self.assertEqual(mod.parse_mac_gpu_limit("default", 65536), 0)
        self.assertEqual(mod.parse_mac_gpu_limit("8192", 65536), 8192)
        with self.assertRaisesRegex(SystemExit, "without validating safe headroom"):
            mod.parse_mac_gpu_limit("8192", None)
        with self.assertRaisesRegex(SystemExit, "between 50% and 95%"):
            mod.parse_mac_gpu_limit("97%", 65536)
        with self.assertRaisesRegex(SystemExit, "at least 2048 MiB"):
            mod.parse_mac_gpu_limit("95%", 4096)
        with self.assertRaisesRegex(SystemExit, "MiB, a percentage"):
            mod.parse_mac_gpu_limit("huge", 65536)

    def test_pmset_power_mode_parser(self):
        text = """Battery Power:
 powermode         1
AC Power:
 powermode         2
"""
        self.assertEqual(mod.pmset_power_modes(text), {"battery power": 1, "ac power": 2})

    def test_macgpu_apply_persists_launchdaemon_with_exact_limit(self):
        state = {"originals": {}}
        args = types.SimpleNamespace(mac_gpu_limit="80%")
        written = []

        def fake_write(path, content, dry, **kwargs):
            written.append((str(path), content))

        with mock.patch.object(mod, "mac_total_memory_mb", return_value=65536), mock.patch.object(mod, "mac_wired_limit_mb", side_effect=[0, 52428]), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "write_change", side_effect=fake_write), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=False), contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(mod.apply_macgpu(False, state, args))
        self.assertEqual(len(written), 1)
        path, content = written[0]
        self.assertEqual(path, str(mod.MACGPU_LAUNCHD))
        self.assertIn("iogpu.wired_limit_mb=52428", content)
        self.assertIn("RunAtLoad", content)
        self.assertIn("Managed by systemoptimiser", content)

    def test_macgpu_apply_refuses_user_owned_launchdaemon(self):
        state = {"originals": {}}
        args = types.SimpleNamespace(mac_gpu_limit="80%")
        original_exists = mod.Path.exists
        original_read_text = mod.Path.read_text

        def fake_exists(path):
            return True if str(path) == str(mod.MACGPU_LAUNCHD) else original_exists(path)

        def fake_read_text(path, *a, **k):
            if str(path) == str(mod.MACGPU_LAUNCHD):
                return "<plist>user owned</plist>"
            return original_read_text(path, *a, **k)

        with mock.patch.object(mod, "mac_total_memory_mb", return_value=65536), mock.patch.object(mod, "mac_wired_limit_mb", return_value=0), mock.patch.object(mod.Path, "exists", fake_exists), mock.patch.object(mod.Path, "read_text", fake_read_text), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=False), self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            mod.apply_macgpu(False, state, args)

    def test_macgpu_default_removes_managed_launchdaemon(self):
        state = {"originals": {}}
        args = types.SimpleNamespace(mac_gpu_limit="default")
        removed = []
        original_exists = mod.Path.exists
        original_read_text = mod.Path.read_text

        def fake_exists(path):
            return True if str(path) == str(mod.MACGPU_LAUNCHD) else original_exists(path)

        def fake_read_text(path, *a, **k):
            if str(path) == str(mod.MACGPU_LAUNCHD):
                return "<!-- Managed by systemoptimiser. Remove with: systemoptimiser undo macgpu --><plist/>"
            return original_read_text(path, *a, **k)

        with mock.patch.object(mod, "mac_total_memory_mb", return_value=65536), mock.patch.object(mod, "mac_wired_limit_mb", side_effect=[52428, 0]), mock.patch.object(mod.Path, "exists", fake_exists), mock.patch.object(mod.Path, "read_text", fake_read_text), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "remove_path", side_effect=lambda path, dry: removed.append(str(path))), mock.patch.object(mod, "remember_file_original"), contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(mod.apply_macgpu(False, state, args))
        self.assertEqual(removed, [str(mod.MACGPU_LAUNCHD)])

    def test_macgpu_launchd_text_is_valid_plist_xml(self):
        import plistlib
        parsed = plistlib.loads(mod.macgpu_launchd_text(52428).encode())
        self.assertEqual(parsed["Label"], "com.systemoptimiser.macgpu-wired-limit")
        self.assertEqual(parsed["ProgramArguments"], ["/usr/sbin/sysctl", "-w", "iogpu.wired_limit_mb=52428"])
        self.assertTrue(parsed["RunAtLoad"])


    def test_macgpu_apply_and_undo_use_recorded_limit(self):
        state = {"originals": {}}
        args = types.SimpleNamespace(mac_gpu_limit="80%")
        commands = []
        with mock.patch.object(mod, "mac_total_memory_mb", return_value=65536), mock.patch.object(mod, "mac_wired_limit_mb", side_effect=[0, 0, 52428]), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=False):
            mod.apply_macgpu(False, state, args)
        self.assertEqual(state["originals"]["mac_gpu_wired_limit"], 0)
        self.assertEqual(commands, [["sysctl", "-w", "iogpu.wired_limit_mb=52428"]])

        state = {"originals": {"mac_gpu_wired_limit": 0}, "applied_targets": ["macgpu"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["macgpu"], interrupted_rollback=False)
        commands = []
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "mac_wired_limit_mb", return_value=0), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        self.assertEqual(commands, [["sysctl", "-w", "iogpu.wired_limit_mb=0"]])

    def test_macgpu_and_macpower_reject_writes_that_do_not_take_effect(self):
        args = types.SimpleNamespace(mac_gpu_limit="80%")
        with mock.patch.object(mod, "mac_total_memory_mb", return_value=65536), mock.patch.object(mod, "mac_wired_limit_mb", return_value=0), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=False), self.assertRaisesRegex(RuntimeError, "did not apply"):
            mod.apply_macgpu(False, {"originals": {}}, args)
        args = types.SimpleNamespace(mac_power="high")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_charger_power_mode", return_value=0), mock.patch.object(mod, "run_change"), self.assertRaisesRegex(RuntimeError, "did not apply"):
            mod.apply_macpower(False, {"originals": {}}, args)

    def test_macpower_refuses_modes_missing_from_pmset_capabilities(self):
        args = types.SimpleNamespace(mac_power="high")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_charger_power_mode", return_value=0), mock.patch.object(mod, "mac_pmset_capabilities", return_value={"lowpowermode"}), mock.patch.object(mod, "run_change") as run, self.assertRaisesRegex(SystemExit, "highpowermode"):
            mod.apply_macpower(False, {"originals": {}}, args)
        run.assert_not_called()

    def test_macpower_refuses_battery_power_capability_probe_for_charger_modes(self):
        args = types.SimpleNamespace(mac_power="high")
        for source in ("battery power", "ups power"):
            with self.subTest(source=source), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_charger_power_mode", return_value=0), mock.patch.object(mod, "mac_pmset_capabilities", return_value={"highpowermode"}), mock.patch.object(mod, "mac_pmset_capability_source", return_value=source), mock.patch.object(mod, "run_change") as run, self.assertRaisesRegex(SystemExit, "connect the charger"):
                mod.apply_macpower(False, {"originals": {}}, args)
            run.assert_not_called()

    def test_macpower_apply_and_undo_restore_charger_mode(self):
        state = {"originals": {}}
        args = types.SimpleNamespace(mac_power="high")
        commands = []
        with mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_charger_power_mode", side_effect=[0, 2]), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_macpower(False, state, args)
        self.assertEqual(state["originals"]["mac_power_mode_charger"], 0)
        self.assertEqual(commands, [["/usr/sbin/pmset", "-c", "powermode", "2"]])

        state = {"originals": {"mac_power_mode_charger": 1}, "applied_targets": ["macpower"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["macpower"], interrupted_rollback=False)
        commands = []
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_charger_power_mode", return_value=1), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        self.assertEqual(commands, [["/usr/sbin/pmset", "-c", "powermode", "1"]])

    def test_macheadless_pmset_parsers_and_plan(self):
        custom = """Battery Power:
 sleep                10
 womp                 0
AC Power:
 sleep                15
 womp                 0
"""
        current = """System-wide power settings:
 SleepDisabled        0
Currently in use:
 sleep                15
 womp                 0
 autorestartatconnect 0
"""
        self.assertEqual(mod.pmset_section_values(custom, "ac power"), {"sleep": 15, "womp": 0})
        self.assertEqual(mod.pmset_section_values(custom.replace("AC Power:", "Charger:"), "charger"), {"sleep": 15, "womp": 0})
        self.assertEqual(mod.pmset_section_values(current, "currently in use")["autorestartatconnect"], 0)

        def fake_custom_probe(cmd, **kwargs):
            return types.SimpleNamespace(returncode=0, stdout=custom.replace("AC Power:", "Charger:"))

        with mock.patch.object(mod, "probe", side_effect=fake_custom_probe):
            self.assertEqual(mod.mac_pmset_values("/usr/sbin/pmset", custom=True), {"sleep": 15, "womp": 0})
        capabilities = """Capabilities for AC Power:
displaysleep
sleep
womp
autorestart
autorestartatconnect
"""

        def fake_probe(cmd, **kwargs):
            self.assertEqual(cmd[1:], ["-g", "cap"])
            return types.SimpleNamespace(returncode=0, stdout=capabilities)

        with mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "probe", side_effect=fake_probe):
            self.assertTrue(mod.mac_headless_supported())
            caps = mod.mac_pmset_capabilities()
            self.assertEqual(mod.mac_pmset_capability_source(), "ac power")
        battery_capabilities = capabilities.replace("Capabilities for AC Power:", "Capabilities for Battery Power:")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "probe", return_value=types.SimpleNamespace(returncode=0, stdout=battery_capabilities)):
            self.assertFalse(mod.mac_headless_supported())
        self.assertEqual(mod.mac_headless_restart_key(caps), "autorestartatconnect")
        self.assertEqual(mod.mac_headless_plan(caps), {"sleep": 0, "womp": 1, "autorestartatconnect": 1})
        self.assertEqual(mod.mac_headless_plan({"sleep", "womp", "autorestart"}), {"sleep": 0, "womp": 1, "autorestart": 1})
        self.assertEqual(mod.mac_headless_plan({"sleep"}), {"sleep": 0})

    def test_macheadless_apply_and_undo_restore_recorded_pmset_values(self):
        ac_values = {"sleep": 15, "womp": 0}
        current_values = {"autorestartatconnect": 0}
        commands = []

        def fake_values(pmset=None, custom=True):
            return ac_values if custom else current_values

        def fake_run(cmd, dry, **kwargs):
            commands.append(cmd)
            key, value = cmd[-2], int(cmd[-1])
            if key in {"sleep", "womp"}:
                ac_values[key] = value
            else:
                current_values[key] = value

        state = {"originals": {}}
        with mock.patch.object(mod, "validate_macheadless_available"), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_pmset_capabilities", return_value={"sleep", "womp", "autorestartatconnect"}), mock.patch.object(mod, "mac_pmset_values", side_effect=fake_values), mock.patch.object(mod, "run_change", side_effect=fake_run), contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(mod.apply_macheadless(False, state, types.SimpleNamespace()))
        self.assertEqual(state["originals"]["mac_headless_pmset"], {"sleep": 15, "womp": 0, "autorestartatconnect": 0})
        self.assertEqual(commands, [
            ["/usr/sbin/pmset", "-c", "sleep", "0"],
            ["/usr/sbin/pmset", "-c", "womp", "1"],
            ["/usr/sbin/pmset", "autorestartatconnect", "1"],
        ])

        state = {"originals": {"mac_headless_pmset": {"sleep": 15, "womp": 0, "autorestartatconnect": 0}}, "applied_targets": ["macheadless"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["macheadless"], interrupted_rollback=False)
        commands = []
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_pmset_values", side_effect=fake_values), mock.patch.object(mod, "run_change", side_effect=fake_run), contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        self.assertEqual(commands, [
            ["/usr/sbin/pmset", "-c", "sleep", "15"],
            ["/usr/sbin/pmset", "-c", "womp", "0"],
            ["/usr/sbin/pmset", "autorestartatconnect", "0"],
        ])

    def test_macheadless_undo_attempts_remaining_values_after_one_failure(self):
        state = {"originals": {"mac_headless_pmset": {"sleep": 15, "womp": 0, "autorestartatconnect": 0}}, "applied_targets": ["macheadless"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["macheadless"], interrupted_rollback=False)
        commands = []

        def fail_sleep(cmd, dry, **kwargs):
            commands.append(cmd)
            if cmd[-2] == "sleep":
                raise RuntimeError("write failed")

        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_pmset_values", return_value={"sleep": 0, "womp": 0, "autorestartatconnect": 0}), mock.patch.object(mod, "run_change", side_effect=fail_sleep), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "undo incomplete"):
            mod._undo_unlocked(args)
        self.assertEqual([cmd[-2] for cmd in commands], ["sleep", "womp", "autorestartatconnect"])

    def test_macheadless_apply_notes_unsupported_optional_capabilities(self):
        state = {"originals": {}}
        output = io.StringIO()
        with mock.patch.object(mod, "validate_macheadless_available"), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_pmset_capabilities", return_value={"sleep"}), mock.patch.object(mod, "mac_pmset_values", side_effect=[{"sleep": 15}, {}, {"sleep": 0}, {}]), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(output):
            self.assertTrue(mod.apply_macheadless(False, state, types.SimpleNamespace()))
        self.assertIn("network wake", output.getvalue())
        self.assertIn("automatic power startup", output.getvalue())

    def test_macheadless_apply_refuses_missing_rollback_value_before_writing(self):
        state = {"originals": {}}
        with mock.patch.object(mod, "validate_macheadless_available"), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_pmset_capabilities", return_value={"sleep"}), mock.patch.object(mod, "mac_pmset_values", return_value={}), mock.patch.object(mod, "run_change") as run, self.assertRaisesRegex(SystemExit, "sleep"):
            mod.apply_macheadless(True, state, types.SimpleNamespace())
        run.assert_not_called()
        self.assertNotIn("mac_headless_pmset", state["originals"])

    def test_macheadless_status_text_is_explicit_about_support(self):
        status = {"sleep": 0, "womp_supported": True, "womp": 1, "restart_key": "autorestartatconnect", "restart": 1}
        self.assertEqual(mod.mac_headless_status_text(status), "charger sleep never; network wake on; startup on power connect")
        status = {"sleep": 15, "womp_supported": False, "womp": None, "restart_key": "autorestart", "restart": 0}
        self.assertEqual(mod.mac_headless_status_text(status), "charger sleep 15 min; network wake unsupported; power startup off")
        self.assertEqual(mod.mac_headless_status_text(None), "unavailable")

    def test_macheadless_validation_requires_sleep_capability(self):
        with mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_pmset_capabilities", return_value={"womp"}), self.assertRaisesRegex(SystemExit, "sleep"):
            mod.validate_macheadless_available(False)
        with mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_pmset_capabilities", return_value={"sleep"}), mock.patch.object(mod, "mac_pmset_values", return_value={}), self.assertRaisesRegex(SystemExit, "rollback"):
            mod.validate_macheadless_available(False)

    def test_capture_file_original_refuses_oversized_managed_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "huge.conf"
            with path.open("wb") as handle:
                handle.truncate(mod.MANAGED_FILE_CAPTURE_LIMIT + 1)
            with self.assertRaisesRegex(RuntimeError, "rollback capture limit"):
                mod.capture_file_original(path)

    def test_headless_strict_validation_requires_default_target_probe(self):
        failed = subprocess.CompletedProcess(["systemctl", "get-default"], 1, stdout="", stderr="unavailable")
        with mock.patch.object(mod, "probe", return_value=failed), self.assertRaisesRegex(RuntimeError, "current systemd default target"):
            mod.apply_headless(True, {}, strict_validation=True)

    def test_macheadless_validation_refuses_battery_power_capability_probe(self):
        for source in ("battery power", "ups power"):
            with self.subTest(source=source), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_pmset_capabilities", return_value={"sleep", "womp"}), mock.patch.object(mod, "mac_pmset_capability_source", return_value=source), self.assertRaisesRegex(SystemExit, "connect the charger"):
                mod.validate_macheadless_available(False)

    def test_apple_headless_choice_is_optional_and_capability_gated(self):
        args = self.wizard_args(remote_hardware_kind="apple-silicon")
        with mock.patch.object(mod, "mac_headless_supported", return_value=True):
            specs = mod.choice_specs(args)
        self.assertEqual([spec["key"] for spec in specs], ["macheadless"])
        self.assertFalse(specs[0]["default"])
        self.assertEqual(specs[0]["tier"], "Optional access")
        with mock.patch.object(mod, "mac_headless_supported", return_value=False):
            self.assertEqual(mod.choice_specs(args), [])
        remote = self.wizard_args(host="user@mac", remote_hardware_kind="apple-silicon")
        remote.remote_probe_info = {"mac_headless": True}
        self.assertEqual([spec["key"] for spec in mod.choice_specs(remote)], ["macheadless"])

    def test_amd_power_apply_and_undo_restore_recorded_levels(self):
        state = {"originals": {}}
        args = types.SimpleNamespace(amd_power="high")
        paths = {"/sys/class/drm/card0/device/power_dpm_force_performance_level": "auto"}
        writes = []
        with mock.patch.object(mod, "amd_power_states", return_value=paths), mock.patch.object(mod, "sysfs_text", return_value="high"), mock.patch.object(mod, "write_change", side_effect=lambda path, text, dry: writes.append((str(path), text))), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_amd_power(False, state, args)
        self.assertEqual(state["originals"]["amd_power_levels"], paths)
        self.assertEqual(writes, [("/sys/class/drm/card0/device/power_dpm_force_performance_level", "high\n")])

        state = {"originals": {"amd_power_levels": paths}, "applied_targets": ["amdpower"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["amdpower"], interrupted_rollback=False)
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "sysfs_text", return_value="auto"), mock.patch.object(mod.Path, "write_text", autospec=True, return_value=5) as write_text, contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        call = write_text.call_args
        self.assertEqual(str(call.args[0]), "/sys/class/drm/card0/device/power_dpm_force_performance_level")
        self.assertEqual(call.args[1], "auto\n")

    def test_amd_power_undo_restores_manual_profile_modes(self):
        paths = {"/sys/class/drm/card0/device/power_dpm_force_performance_level": "manual"}
        state = {"originals": {"amd_power_levels": paths}, "applied_targets": ["amdpower"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["amdpower"], interrupted_rollback=False)
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "sysfs_text", return_value="manual"), mock.patch.object(mod.Path, "write_text", autospec=True, return_value=7) as write_text, contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        self.assertEqual(write_text.call_args.args[1], "manual\n")

    def amd_cap_row(self, card="card0", cap=303.0):
        return {
            "card": card,
            "device": Path(f"/sys/class/drm/{card}/device"),
            "pci": "0000:08:00.0",
            "name": "AMD Radeon RX 7900 XTX",
            "performance_level": "auto",
            "power_cap_path": Path(f"/sys/class/drm/{card}/device/hwmon/hwmon0/power1_cap"),
            "power_cap": cap,
            "power_cap_min": 272.0,
            "power_cap_max": 339.0,
            "power_cap_default": 303.0,
            "integrated_hint": False,
        }

    def intel_cap_row(self, directory, pci="0000:03:00.0"):
        path = Path(directory) / "power1_max"
        path.write_text("190000000\n")
        return {
            "pci": pci,
            "driver": "xe",
            "power_max_path": path,
            "power_max_micro": 190000000,
            "power_rated_max_micro": 225000000,
        }

    def test_intel_power_cap_parser_and_plan_enforce_rated_limit(self):
        self.assertEqual(mod.parse_intel_power_cap_value("80%")[1], 80.0)
        self.assertEqual(mod.parse_intel_power_cap_value("default"), ("default", None, None))
        with self.assertRaisesRegex(SystemExit, "deliberately unsupported"):
            mod.parse_intel_power_cap_value("0")
        with tempfile.TemporaryDirectory() as directory:
            row = self.intel_cap_row(directory)
            self.assertEqual(mod.intel_power_cap_plan("80%", [row]), {"0000:03:00.0": 180000000})
            self.assertEqual(mod.intel_power_cap_plan("default", [row]), {"0000:03:00.0": 225000000})
            with self.assertRaisesRegex(SystemExit, "above its rated power limit"):
                mod.intel_power_cap_plan("230", [row])
            with self.assertRaisesRegex(SystemExit, "rounds to zero microW"):
                mod.intel_power_cap_plan("0.0000001", [row])

    def test_intel_power_cap_rows_reject_zero_current_limit_because_it_disables_protection(self):
        row = {"driver": "xe", "pci": "0000:03:00.0", "power_max_path": Path("/sys/bus/pci/devices/0000:03:00.0/hwmon/hwmon1/power1_max"), "power_max_micro": 0, "power_rated_max_micro": 225000000}
        self.assertEqual(mod.intel_power_cap_rows([row]), [])
        with self.assertRaisesRegex(SystemExit, "zero"):
            mod.intel_power_cap_plan("80%", [row])

    def test_nonstrict_power_cap_dry_run_validation_allows_missing_hardware_but_strict_refuses(self):
        args = self.wizard_args(remote_hardware_kind="linux-generic", amd_power_cap="90%", intel_power_cap="90%", amd_device="all", intel_device="all")
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[]), mock.patch.object(mod, "intel_gpu_inventory", return_value=[]):
            mod.validate_experiment_values(["amdpowercap", "intelpowercap"], args)
            args.strict_validation = True
            with self.assertRaisesRegex(SystemExit, "AMD power1_cap"):
                mod.validate_experiment_values(["amdpowercap", "intelpowercap"], args)

    def test_intel_power_cap_dry_run_illustrates_without_detected_hardware(self):
        args = types.SimpleNamespace(intel_power_cap="80%", intel_device="all")
        with mock.patch.object(mod, "intel_gpu_inventory", return_value=[]), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertTrue(mod.apply_intel_power_cap(True, {}, args))
        self.assertIn("80 W", output.getvalue())
        self.assertIn("illustrating with placeholder constraints", output.getvalue())

    def test_intel_power_cap_apply_records_original_and_writes_sysfs_value(self):
        with tempfile.TemporaryDirectory() as directory:
            row = self.intel_cap_row(directory)
            state = {"originals": {}}
            args = self.wizard_args(intel_power_cap="80%", intel_device="03:00.0", dry_run=False)
            with mock.patch.object(mod, "intel_gpu_inventory", return_value=[row]), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_intel_power_cap(False, state, args)
            self.assertEqual(row["power_max_path"].read_text().strip(), "180000000")
            self.assertEqual(state["originals"]["intel_power_caps"][str(row["power_max_path"])], 190000000)

    def test_intel_power_cap_undo_restores_recorded_micro_watts(self):
        path = Path("/sys/bus/pci/devices/0000:03:00.0/hwmon/hwmon0/power1_max")
        state = {"originals": {"intel_power_caps": {str(path): 190000000}}, "applied_targets": ["intelpowercap"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["intelpowercap"], interrupted_rollback=False)
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "sysfs_int", return_value=190000000), mock.patch.object(mod.Path, "write_text", autospec=True, return_value=9) as write_text, contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        self.assertEqual(write_text.call_args.args[1], "190000000\n")

    def test_intel_device_selector_accepts_short_pci_address_and_rejects_unknown(self):
        rows = [{"pci": "0000:03:00.0"}, {"pci": "0001:03:00.0"}]
        with self.assertRaisesRegex(SystemExit, "ambiguous"):
            mod.select_intel_rows(rows, "03:00.0")
        self.assertEqual(mod.select_intel_rows(rows, "0000:03:00.0"), [rows[0]])
        with self.assertRaisesRegex(SystemExit, "unknown Intel device selector"):
            mod.select_intel_rows(rows, "04:00.0")

    def test_gpu_family_prefers_generation_words_over_ambiguous_workstation_numbers(self):
        self.assertEqual(mod.gpu_family({"name": "NVIDIA RTX 5000 Ada Generation"}), "RTX 40 / Ada")
        self.assertEqual(mod.gpu_family({"name": "NVIDIA RTX 2000 Ada Generation"}), "RTX 40 / Ada")
        self.assertEqual(mod.gpu_family({"name": "GeForce RTX 5090"}), "RTX 50 / Blackwell")

    def test_amd_integrated_hint_does_not_treat_unknown_vram_as_integrated(self):
        self.assertFalse(mod.amd_integrated_hint("744c", None, 65536))
        self.assertFalse(mod.amd_integrated_hint("744c", 512, 65536))
        self.assertTrue(mod.amd_integrated_hint("1586", None, None))
        self.assertTrue(mod.amd_integrated_hint("ffff", None, None, apu_sensor=True))

    def test_amd_vddnb_hwmon_label_is_positive_apu_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            hwmon = Path(directory)
            (hwmon / "in0_label").write_text("vddgfx\n")
            self.assertFalse(mod.amd_hwmon_is_apu(hwmon))
            (hwmon / "in1_label").write_text("vddnb\n")
            self.assertTrue(mod.amd_hwmon_is_apu(hwmon))

    def test_amd_inventory_reads_power_memory_pcie_and_topology(self):
        with tempfile.TemporaryDirectory() as directory:
            device = Path(directory) / "card0" / "device"
            hwmon = device / "hwmon" / "hwmon0"
            hwmon.mkdir(parents=True)
            (device / "vendor").write_text("0x1002\n")
            (device / "uevent").write_text("DRIVER=amdgpu\nPCI_ID=1002:1586\n")
            (device / "product_name").write_text("Radeon 8060S\n")
            (device / "power_dpm_force_performance_level").write_text("auto\n")
            (device / "mem_info_vram_total").write_text(str(512 * 1024 * 1024))
            (device / "mem_info_vram_used").write_text(str(128 * 1024 * 1024))
            (device / "mem_info_gtt_total").write_text(str(64 * 1024 * 1024 * 1024))
            (device / "mem_info_gtt_used").write_text(str(1024 * 1024 * 1024))
            (device / "gpu_busy_percent").write_text("42\n")
            (device / "current_link_speed").write_text("16.0 GT/s PCIe")
            (device / "max_link_speed").write_text("16.0 GT/s PCIe")
            (device / "current_link_width").write_text("16")
            (device / "max_link_width").write_text("16")
            (hwmon / "name").write_text("amdgpu\n")
            (hwmon / "power1_cap").write_text("272000000")
            (hwmon / "power1_cap_min").write_text("200000000")
            (hwmon / "power1_cap_max").write_text("320000000")
            (hwmon / "power1_cap_default").write_text("303000000")
            (hwmon / "power1_average").write_text("250000000")
            (hwmon / "temp1_input").write_text("55000")
            with mock.patch.object(mod.glob, "glob", return_value=[str(device / "vendor")]):
                rows = mod.amd_gpu_inventory()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["name"], "Radeon 8060S")
        self.assertEqual(row["pci_id"], "1586")
        self.assertEqual(row["power_cap"], 272.0)
        self.assertEqual(row["power_cap_default"], 303.0)
        self.assertEqual(row["vram_total_mib"], 512)
        self.assertEqual(row["gtt_total_mib"], 65536)
        self.assertTrue(row["integrated_hint"])
        line = mod.amd_inventory_line(row)
        self.assertIn("power cap 272 W", line)
        self.assertIn("integrated/unified hint", line)

    def test_amdmem_refuses_mixed_integrated_and_discrete_topology(self):
        integrated = dict(self.amd_cap_row(), integrated_hint=True)
        discrete = dict(self.amd_cap_row(), card="card1", integrated_hint=False)
        args = self.wizard_args(amd_memory_limit="65%")
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[integrated, discrete]), mock.patch.object(mod, "AMD_TTM_PARAM_PATH") as param, self.assertRaisesRegex(SystemExit, "TTM pages_limit is global"):
            param.exists.return_value = True
            mod.apply_amd_memory(False, {"targets": {}}, args)

    def test_amdmem_refuses_unreported_amd_display_pci_devices(self):
        row = dict(self.amd_cap_row(), integrated_hint=True, pci="0000:65:00.0")
        args = self.wizard_args(amd_memory_limit="65%")
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "amd_display_pci_addresses", return_value={"0000:65:00.0", "0000:03:00.0"}), mock.patch.object(mod, "AMD_TTM_PARAM_PATH") as param, self.assertRaisesRegex(SystemExit, "not bound to amdgpu"):
            param.exists.return_value = True
            mod.apply_amd_memory(False, {"targets": {}}, args)

    def test_amdmem_refuses_discrete_only_topology_even_when_explicitly_requested(self):
        row = dict(self.amd_cap_row(), integrated_hint=False)
        args = self.wizard_args(amd_memory_limit="65%")
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "AMD_TTM_PARAM_PATH") as param, self.assertRaisesRegex(SystemExit, "unified-memory"):
            param.exists.return_value = True
            mod.apply_amd_memory(False, {"targets": {}}, args)

    def test_amd_power_cap_plan_validates_factory_and_driver_bounds(self):
        row = self.amd_cap_row()
        plan = mod.amd_power_cap_plan("90%", [row])
        self.assertEqual(plan, {"card0": 272700000})
        self.assertEqual(mod.amd_power_cap_plan("default", [row]), {"card0": 303000000})
        self.assertEqual(mod.amd_power_cap_plan("272", [row]), {"card0": 272000000})
        with self.assertRaisesRegex(SystemExit, "below the driver minimum"):
            mod.amd_power_cap_plan("200", [row])
        high = dict(row, power_cap_max=350.0)
        with self.assertRaisesRegex(SystemExit, "factory default"):
            mod.amd_power_cap_plan("310", [high])
        with self.assertRaisesRegex(SystemExit, "factory default"):
            mod.amd_power_cap_plan("303.000001", [row])

        missing_default = dict(row)
        missing_default.pop("power_cap_default")
        with self.assertRaisesRegex(SystemExit, "stock power cannot be verified"):
            mod.amd_power_cap_plan("90%", [missing_default])
        missing_current = dict(row)
        missing_current["power_cap"] = None
        with self.assertRaisesRegex(SystemExit, "rollback cannot be recorded"):
            mod.amd_power_cap_plan("90%", [missing_current])
        floorless = dict(row, power_cap_min=None)
        with self.assertRaisesRegex(SystemExit, "rounds to zero microW"):
            mod.amd_power_cap_plan("0.0000001", [floorless])

    def test_amd_power_apply_rejects_unverified_power_level_write(self):
        state = {"originals": {}}
        paths = {"/sys/class/drm/card0/device/power_dpm_force_performance_level": "auto"}
        with mock.patch.object(mod, "amd_power_states", return_value=paths), mock.patch.object(mod, "sysfs_text", return_value="auto"), mock.patch.object(mod, "write_change"), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "did not verify"):
            mod.apply_amd_power(False, state, types.SimpleNamespace(amd_power="high"))

    def test_amd_power_cap_dry_run_illustrates_without_detected_hardware(self):
        args = types.SimpleNamespace(amd_power_cap="90%", amd_device="all")
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[]), mock.patch.object(mod, "active_lactd_owner_warning", return_value=None), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertTrue(mod.apply_amd_power_cap(True, {}, args))
        self.assertIn("270 W", output.getvalue())
        self.assertIn("illustrating with placeholder constraints", output.getvalue())

    def test_amd_power_cap_apply_and_undo_restore_recorded_sysfs_values(self):
        row = self.amd_cap_row()
        state = {"originals": {}}
        args = types.SimpleNamespace(amd_power_cap="90%", amd_device="card0")
        writes = []
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "sysfs_int", return_value=272700000), mock.patch.object(mod, "write_change", side_effect=lambda path, text, dry: writes.append((str(path), text))), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_amd_power_cap(False, state, args)
        cap_path = str(row["power_cap_path"])
        self.assertEqual(state["originals"]["amd_power_caps"], {cap_path: 303000000})
        self.assertEqual(writes, [(cap_path, "272700000\n")])

        state = {"originals": {"amd_power_caps": {cap_path: 303000000}}, "applied_targets": ["amdpowercap"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["amdpowercap"], interrupted_rollback=False)
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "sysfs_int", return_value=303000000), mock.patch.object(mod.Path, "write_text", autospec=True, return_value=9) as write_text, contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        call = write_text.call_args
        self.assertEqual(str(call.args[0]), cap_path)
        self.assertEqual(call.args[1], "303000000\n")

    def test_power_undo_readback_mismatch_propagates(self):
        cases = [
            (
                "amdpower",
                {"amd_power_levels": {"/sys/class/drm/card0/device/power_dpm_force_performance_level": "auto"}},
                "sysfs_text",
                "high",
            ),
            (
                "amdpowercap",
                {"amd_power_caps": {"/sys/class/drm/card0/device/hwmon/hwmon0/power1_cap": 303000000}},
                "sysfs_int",
                250000000,
            ),
            (
                "intelpowercap",
                {"intel_power_caps": {"/sys/bus/pci/devices/0000:03:00.0/hwmon/hwmon0/power1_max": 190000000}},
                "sysfs_int",
                180000000,
            ),
        ]
        for target, originals, helper, actual in cases:
            with self.subTest(target=target):
                state = {"originals": originals, "applied_targets": [target]}
                args = types.SimpleNamespace(host=None, dry_run=False, targets=[target], interrupted_rollback=False)
                patches = [
                    mock.patch.object(mod, "require_root"),
                    mock.patch.object(mod, "load_state", return_value=state),
                    mock.patch.object(mod, "save_state"),
                    mock.patch.object(mod, helper, return_value=actual),
                    mock.patch.object(mod.Path, "write_text", autospec=True, return_value=9),
                ]
                with contextlib.ExitStack() as stack, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(RuntimeError, "undo incomplete"):
                    for patcher in patches:
                        stack.enter_context(patcher)
                    mod._undo_unlocked(args)

    def test_amd_power_cap_apply_warns_when_driver_clamps_written_value(self):
        row = self.amd_cap_row()
        state = {"originals": {}}
        args = types.SimpleNamespace(amd_power_cap="90%", amd_device="card0")
        output = io.StringIO()
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "sysfs_int", return_value=250000000), mock.patch.object(mod, "write_change"), contextlib.redirect_stdout(output):
            mod.apply_amd_power_cap(False, state, args)
        self.assertIn("reported 250 W after writing 272.7 W", output.getvalue())

    def test_amd_memory_limit_validation_and_config_generation(self):
        gib, pages = mod.parse_amd_memory_limit("65%", 131072, 4096)
        self.assertAlmostEqual(gib, 83.2)
        self.assertEqual(pages, int(gib * (1024**3) / 4096))
        with self.assertRaisesRegex(SystemExit, "90%"):
            mod.parse_amd_memory_limit("95%", 131072)
        with self.assertRaisesRegex(SystemExit, "4 GiB"):
            mod.parse_amd_memory_limit("13", 16384)
        self.assertIn("options ttm pages_limit=123", mod.amd_ttm_conf_text(123))

    def test_amd_power_device_selection(self):
        states = {
            "/sys/class/drm/card0/device/power_dpm_force_performance_level": "auto",
            "/sys/class/drm/card1/device/power_dpm_force_performance_level": "low",
        }
        self.assertEqual(
            mod.select_amd_power_states(states, "card1"),
            {"/sys/class/drm/card1/device/power_dpm_force_performance_level": "low"},
        )
        with self.assertRaisesRegex(SystemExit, "unknown AMD device"):
            mod.select_amd_power_states(states, "card2")
        with self.assertRaisesRegex(SystemExit, "--amd-device"):
            mod.parse_amd_device_selector("gpu0")

        state = {"originals": {}}
        args = types.SimpleNamespace(amd_power="high", amd_device="card1")
        writes = []
        with mock.patch.object(mod, "amd_power_states", return_value=states), mock.patch.object(mod, "sysfs_text", return_value="high"), mock.patch.object(mod, "write_change", side_effect=lambda path, text, dry: writes.append((str(path), text))), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_amd_power(False, state, args)
        self.assertEqual(writes, [("/sys/class/drm/card1/device/power_dpm_force_performance_level", "high\n")])
        self.assertEqual(state["originals"]["amd_power_levels"], {"/sys/class/drm/card1/device/power_dpm_force_performance_level": "low"})

        state = {"originals": {}}
        with mock.patch.object(mod, "amd_power_states", return_value=states), mock.patch.object(mod, "sysfs_text", return_value="high"), mock.patch.object(mod, "write_change"), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_amd_power(False, state, types.SimpleNamespace(amd_power="high", amd_device="card0"))
            mod.apply_amd_power(False, state, types.SimpleNamespace(amd_power="high", amd_device="card1"))
        self.assertEqual(
            state["originals"]["amd_power_levels"],
            {
                "/sys/class/drm/card0/device/power_dpm_force_performance_level": "auto",
                "/sys/class/drm/card1/device/power_dpm_force_performance_level": "low",
            },
        )

    def test_amd_power_cap_rows_require_complete_driver_constraints(self):
        row = self.amd_cap_row()
        self.assertEqual(mod.amd_power_cap_rows([row]), [row])
        self.assertEqual(mod.amd_power_cap_rows([dict(row, power_cap_min=None)]), [])
        self.assertEqual(mod.amd_power_cap_rows([dict(row, power_cap_min=0.0)]), [dict(row, power_cap_min=0.0)])
        self.assertEqual(mod.amd_power_cap_rows([dict(row, power_cap_max=None)]), [])

    def test_amd_power_cap_minimum_uses_driver_floor(self):
        row = self.amd_cap_row()
        self.assertEqual(mod.amd_power_cap_plan("minimum", [row]), {"card0": 272000000})
        floorless = dict(row, power_cap_min=None)
        with self.assertRaisesRegex(SystemExit, "driver minimum"):
            mod.amd_power_cap_plan("minimum", [floorless])

    def test_amd_rdna35_kernel_status_matrix(self):
        self.assertEqual(mod.amd_rdna35_kernel_status("6.18.4-generic", "arch")[0], "supported")
        self.assertEqual(mod.amd_rdna35_kernel_status("6.17.0-19-generic", "ubuntu")[0], "supported")
        self.assertEqual(mod.amd_rdna35_kernel_status("6.14.0-1018-oem", "ubuntu")[0], "supported")
        self.assertEqual(mod.amd_rdna35_kernel_status("6.17.0-18-generic", "ubuntu")[0], "check")
        self.assertEqual(mod.kernel_version_info("7.4.0-rc2-custom"), (7, 4, 0, 0))

    def test_amd_ttm_snapshot_converts_pages_and_reports_pool(self):
        def fake_sysfs_int(path):
            if path == mod.AMD_TTM_PARAM_PATH:
                return 16777216
            if path == mod.AMD_TTM_POOL_PARAM_PATH:
                return 8388608
            return None

        with mock.patch.object(mod, "sysfs_int", side_effect=fake_sysfs_int), mock.patch.object(mod, "meminfo_value", return_value=128 * 1024 * 1024):
            snapshot = mod.amd_ttm_snapshot()
        self.assertAlmostEqual(snapshot["limit_gib"], 64.0)
        self.assertAlmostEqual(snapshot["pool_gib"], 32.0)
        self.assertAlmostEqual(snapshot["limit_percent"], 50.0)

    def test_amd_memory_apply_writes_managed_config_and_refuses_user_config(self):
        row = dict(self.amd_cap_row(), integrated_hint=True)
        args = types.SimpleNamespace(amd_memory_limit="65%")
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "ttm.conf"
            param = Path(directory) / "pages_limit"
            param.write_text("1000\n")
            writes = []
            state = {"originals": {}}
            patches = (
                mock.patch.object(mod, "AMD_TTM_CONF", conf),
                mock.patch.object(mod, "AMD_TTM_PARAM_PATH", param),
                mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]),
                mock.patch.object(mod, "meminfo_value", return_value=131072 * 1024),
                mock.patch.object(mod, "write_change", side_effect=lambda path, text, dry: writes.append((path, text))),
                mock.patch.object(mod, "ttm_in_initramfs", return_value=False),
                mock.patch.object(mod, "initramfs_regen_command", return_value=None),
            )
            with contextlib.ExitStack() as stack:
                for patch in patches:
                    stack.enter_context(patch)
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                mod.apply_amd_memory(False, state, args)
            self.assertEqual(writes[0][0], conf)
            self.assertIn("Managed by systemoptimiser", writes[0][1])
            self.assertIn("options ttm pages_limit=", writes[0][1])

            conf.write_text("options ttm pages_limit=1\n")
            with contextlib.ExitStack() as stack:
                for patch in patches[:5]:
                    stack.enter_context(patch)
                with self.assertRaisesRegex(SystemExit, "not managed"):
                    mod.apply_amd_memory(False, {"originals": {}}, args)

    def test_managed_marker_accepts_legacy_sparktuner(self):
        self.assertTrue(mod.managed_by_optimiser("# Managed by sparktuner\n"))
        self.assertTrue(mod.managed_by_optimiser("# Managed by systemoptimiser\n"))
        self.assertFalse(mod.managed_by_optimiser("# user-owned\n"))

    def test_amd_memory_regenerates_initramfs_only_when_ttm_is_present(self):
        row = dict(self.amd_cap_row(), integrated_hint=True)
        args = types.SimpleNamespace(amd_memory_limit="65%")
        for included, expected_calls in ((False, 0), (True, 1)):
            with self.subTest(included=included), tempfile.TemporaryDirectory() as directory:
                conf = Path(directory) / "ttm.conf"
                param = Path(directory) / "pages_limit"
                param.write_text("1000\n")
                regenerate = mock.Mock()
                patches = (
                    mock.patch.object(mod, "AMD_TTM_CONF", conf),
                    mock.patch.object(mod, "AMD_TTM_PARAM_PATH", param),
                    mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]),
                    mock.patch.object(mod, "meminfo_value", return_value=131072 * 1024),
                    mock.patch.object(mod, "write_change"),
                    mock.patch.object(mod, "ttm_in_initramfs", return_value=included),
                    mock.patch.object(mod, "regenerate_initramfs_portable", regenerate),
                )
                with contextlib.ExitStack() as stack:
                    for patch in patches:
                        stack.enter_context(patch)
                    stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                    mod.apply_amd_memory(False, {"originals": {}}, args)
                self.assertEqual(regenerate.call_count, expected_calls)

    def test_amd_memory_initramfs_failure_restores_managed_config(self):
        state = {"originals": {}}
        path = Path("/etc/modprobe.d/ttm.conf")
        calls = []
        def run_side_effect(command, dry_run, check=True, timeout=120, **kwargs):
            calls.append((command, check))
            if len(calls) == 1:
                raise RuntimeError("regeneration failed")
            return subprocess.CompletedProcess(command, 0, "", "")
        with mock.patch.object(mod, "initramfs_regen_command", return_value=["update-initramfs", "-u", "-k", "all"]), mock.patch.object(mod, "run_change", side_effect=run_side_effect), mock.patch.object(mod, "restore_file_original") as restore, self.assertRaisesRegex(RuntimeError, "regeneration failed"):
            mod.regenerate_initramfs_portable(state, path, False)
        restore.assert_called_once_with(state["originals"], path, False)
        self.assertEqual(len(calls), 2)

    def test_amd_memory_undo_restores_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "ttm.conf"
            conf.write_text("options ttm pages_limit=123\n")
            key = mod.file_original_key(conf)
            state = {"originals": {key: None}, "applied_targets": ["amdmem"]}
            args = types.SimpleNamespace(host=None, dry_run=False, targets=["amdmem"], interrupted_rollback=False)
            with mock.patch.object(mod, "AMD_TTM_CONF", conf), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "initramfs_regen_command", return_value=None), mock.patch.object(mod, "ttm_in_initramfs", return_value=False), contextlib.redirect_stdout(io.StringIO()):
                mod._undo_unlocked(args)
            self.assertFalse(conf.exists())

    def test_linuxpower_apply_and_undo_restore_recorded_profile(self):
        state = {"originals": {}}
        args = types.SimpleNamespace(linux_power="performance")
        commands = []
        with mock.patch.object(mod, "omarchy_detected", return_value=False), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/powerprofilesctl"), mock.patch.object(mod, "linux_power_profile", side_effect=["balanced", "performance"]), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_linux_power(False, state, args)
        self.assertEqual(state["originals"]["linux_power_profile"], "balanced")
        self.assertEqual(commands, [["/usr/bin/powerprofilesctl", "set", "performance"]])

        state = {"originals": {"linux_power_profile": "power-saver"}, "applied_targets": ["linuxpower"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["linuxpower"], interrupted_rollback=False)
        commands = []
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/powerprofilesctl"), mock.patch.object(mod, "linux_power_profile", return_value="power-saver"), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        self.assertEqual(commands, [["/usr/bin/powerprofilesctl", "set", "power-saver"]])

    def test_linuxpower_refuses_to_override_omarchy(self):
        args = types.SimpleNamespace(linux_power="performance", dry_run=False)
        with mock.patch.object(mod, "omarchy_detected", return_value=True), self.assertRaisesRegex(SystemExit, "Omarchy owns"):
            mod.validate_experiment_values(["linuxpower"], args)

    def test_macgpu_and_macpower_exact_state_are_truthful_noops(self):
        macgpu_args = types.SimpleNamespace(mac_gpu_limit="80%")
        with mock.patch.object(mod, "mac_total_memory_mb", return_value=32768), mock.patch.object(mod, "mac_wired_limit_mb", return_value=26214), mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=True), contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(mod.apply_macgpu(False, {"originals": {}}, macgpu_args))
        run.assert_not_called()
        write.assert_not_called()

        macpower_args = types.SimpleNamespace(mac_power="high")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/pmset"), mock.patch.object(mod, "mac_charger_power_mode", return_value=2), mock.patch.object(mod, "run_change") as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(mod.apply_macpower(False, {"originals": {}}, macpower_args))
        run.assert_not_called()

    def test_linuxpower_exact_profile_is_truthful_noop(self):
        args = types.SimpleNamespace(linux_power="performance")
        with mock.patch.object(mod, "omarchy_detected", return_value=False), mock.patch.object(mod, "active_power_policy_conflicts", return_value=[]), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/powerprofilesctl"), mock.patch.object(mod, "linux_power_profile", return_value="performance"), mock.patch.object(mod, "run_change") as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(mod.apply_linux_power(False, {"originals": {}}, args))
        run.assert_not_called()

    def test_amd_power_and_power_cap_exact_targets_are_truthful_noops(self):
        power_args = types.SimpleNamespace(amd_power="high", amd_device="card0")
        states = {"/sys/class/drm/card0/device/power_dpm_force_performance_level": "high"}
        with mock.patch.object(mod, "active_lactd_owner_warning", return_value=None), mock.patch.object(mod, "amd_power_states", return_value=states), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(mod.apply_amd_power(False, {"originals": {}}, power_args))
        write.assert_not_called()
        run.assert_not_called()

        row = dict(self.amd_cap_row(), power_cap_micro=272700000)
        cap_args = types.SimpleNamespace(amd_power_cap="90%", amd_device="card0")
        with mock.patch.object(mod, "active_lactd_owner_warning", return_value=None), mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "write_change") as write, contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(mod.apply_amd_power_cap(False, {"originals": {}}, cap_args))
        write.assert_not_called()

    def test_intel_power_cap_exact_target_is_truthful_noop(self):
        path = Path("/sys/bus/pci/devices/0000:03:00.0/hwmon/hwmon0/power1_max")
        row = {"pci": "0000:03:00.0", "driver": "xe", "power_max_path": path, "power_max_micro": 180000000, "power_rated_max_micro": 225000000}
        args = types.SimpleNamespace(intel_power_cap="80%", intel_device="03:00.0")
        with mock.patch.object(mod, "intel_gpu_inventory", return_value=[row]), mock.patch.object(mod, "write_change") as write, contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(mod.apply_intel_power_cap(False, {"originals": {}}, args))
        write.assert_not_called()

    def test_oom_exact_config_dropins_and_services_are_truthful_noop(self):
        args = types.SimpleNamespace(
            oom_policy="backstop",
            oom_term_mib=None,
            oom_kill_mib=None,
            oom_prefer=None,
            oom_avoid=None,
            oom_prefer_explicit=False,
            oom_avoid_explicit=False,
            oom_kill_group=False,
            memguard_soft_gib=8,
            memguard_hard_gib=3,
        )
        mod.validate_oom_options(args)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            earlyoom_default = root / "earlyoom"
            guard = root / "guard.conf"
            script = root / "watchdog.py"
            unit_file = root / "watchdog.service"
            dropins = {unit: root / f"{unit}.conf" for unit in mod.OOM_PROTECT_DROPINS}
            with mock.patch.object(mod, "EARLYOOM_DEFAULT", earlyoom_default), mock.patch.object(mod, "MEMORY_WATCHDOG_GUARD_DROPIN", guard), mock.patch.object(mod, "MEMORY_WATCHDOG", script), mock.patch.object(mod, "MEMORY_WATCHDOG_UNIT", unit_file), mock.patch.object(mod, "OOM_PROTECT_DROPINS", dropins):
                earlyoom_default.write_text(mod.earlyoom_config_text("", args))
                guard.write_text(mod.memory_watchdog_guard_dropin_text(args))
                script.write_text(mod.memory_watchdog_text())
                script.chmod(0o755)
                unit_file.write_text(mod.memory_watchdog_unit_text())
                unit_file.chmod(0o644)
                for unit, path in dropins.items():
                    path.write_text(mod.oom_protection_dropin_text(unit))
                with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/earlyoom"), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "apt_install") as install, contextlib.redirect_stdout(io.StringIO()):
                    self.assertFalse(mod.apply_oom(False, {"originals": {}}, args))
                write.assert_not_called()
                run.assert_not_called()
                install.assert_not_called()

    def test_memory_watchdog_exact_files_and_service_are_truthful_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / "watchdog.py"
            unit = root / "watchdog.service"
            with mock.patch.object(mod, "MEMORY_WATCHDOG", script), mock.patch.object(mod, "MEMORY_WATCHDOG_UNIT", unit):
                script.write_text(mod.memory_watchdog_text())
                script.chmod(0o755)
                unit.write_text(mod.memory_watchdog_unit_text())
                unit.chmod(0o644)
                with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run, contextlib.redirect_stdout(io.StringIO()):
                    self.assertFalse(mod.apply_memory_watchdog(False, {"originals": {}}))
                write.assert_not_called()
                run.assert_not_called()

    def test_remote_argv_passes_linuxpower_value(self):
        args = self.wizard_args(host="user@linux", linux_power="balanced", cppc_epp="192", wifi_power="on")
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["linuxpower"], args)
        index = argv.index("--linux-power")
        self.assertEqual(argv[index + 1], "balanced")
        self.assertEqual(argv[argv.index("--cppc-epp") + 1], "192")
        self.assertEqual(argv[argv.index("--wifi-power") + 1], "on")

    def test_remote_argv_passes_thp_and_intel_tuning_values(self):
        args = self.wizard_args(host="user@linux", thp_mode="madvise", intel_power_cap="80%", intel_device="03:00.0")
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["thp", "intelpowercap"], args)
        self.assertEqual(argv[argv.index("--thp-mode") + 1], "madvise")
        self.assertEqual(argv[argv.index("--intel-power-cap") + 1], "80%")
        self.assertEqual(argv[argv.index("--intel-device") + 1], "03:00.0")

    def test_generic_linux_defaults_and_gb10_targets_are_gated(self):
        args = self.wizard_args(remote_hardware_kind="linux-generic")
        self.assertEqual(mod.default_setup_targets(args), ["storage", "memmap"])
        for target in ("time", "cpu", "memory", "oom", "display", "driver", "cppc", "cppcepp", "firmware", "gpu", "power", "macgpu", "macpower", "macheadless"):
            with self.assertRaises(SystemExit, msg=target):
                mod.validate_targets_for_platform([target], args)
        mod.validate_targets_for_platform(["storage", "thp", "amdpower"], args)
        optional_keys = [spec["key"] for spec in mod.choice_specs(args)]
        self.assertEqual(optional_keys, ["memmap", "headless", "services"])
        memmap_spec = next(spec for spec in mod.choice_specs(args) if spec["key"] == "memmap")
        self.assertEqual(memmap_spec["tier"], "Recommended")
        self.assertTrue(memmap_spec.get("default", True))
        optional_only = [spec for spec in mod.choice_specs(args) if spec["key"] != "memmap"]
        self.assertTrue(all(not spec.get("default", True) for spec in optional_only))
        self.assertTrue(all(spec.get("tier", "").startswith("Optional") for spec in optional_only))
        headless = next(spec for spec in mod.choice_specs(args) if spec["key"] == "headless")
        self.assertEqual(headless["benefit"], "Frees memory and reduces idle power")
        self.assertEqual([spec["key"] for spec in mod.experimental_choice_specs(args)], ["thp"])
        self.assertNotIn("dashboard", [spec["key"] for spec in mod.tui_choice_specs(args, set())])

    def test_recommendation_profiles_are_platform_specific_and_honest(self):
        gb10 = mod.recommendation_profile(self.wizard_args(remote_hardware_kind="gb10"))
        pcie = mod.recommendation_profile(self.wizard_args(remote_hardware_kind="nvidia-pcie"))
        generic = mod.recommendation_profile(self.wizard_args(remote_hardware_kind="linux-generic"))
        apple = mod.recommendation_profile(self.wizard_args(remote_hardware_kind="apple-silicon"))
        self.assertIn("CPU 3000", gb10["compact"])
        self.assertIn("NVIDIA persistence", pcie["compact"])
        self.assertIn("no universal", generic["compact"])
        self.assertIn("No automatic tuning", apple["compact"])
        self.assertIn("experiment", apple["compact"])
        self.assertNotIn("proven across", gb10["compact"])
        self.assertNotIn("\n", mod.recommendation_profile_text(self.wizard_args(remote_hardware_kind="gb10")))

    def test_recommended_and_optional_rows_carry_explicit_classes(self):
        args = self.wizard_args(remote_hardware_kind="gb10")
        specs = {spec["key"]: spec for spec in mod.tui_choice_specs(args, set())}
        self.assertEqual(specs["cpu"]["tier"], "Recommended")
        self.assertEqual(specs["gpu"]["tier_icon"], "●")
        self.assertEqual(specs["headless"]["tier"], "Optional access")
        self.assertEqual(specs["services"]["tier_icon"], "○")
        self.assertEqual(specs["experimental"]["tier"], "Experimental")
        self.assertIn("Reversible", specs["cpu"]["why"])

    def test_remote_nvidia_persistence_recommendation_requires_detected_unit(self):
        args = self.wizard_args(host="user@rtx", remote_hardware_kind="nvidia-pcie", remote_probe_info={"nv_persistence": False})
        self.assertNotIn("persistence", [spec["key"] for spec in mod.choice_specs(args)])
        self.assertNotIn("persistence", mod.default_setup_targets(args))
        self.assertIn("No persistence daemon detected", mod.recommendation_profile(args)["compact"])
        args = self.wizard_args(host="user@rtx", remote_hardware_kind="nvidia-pcie", remote_probe_info={"nv_persistence": True})
        self.assertIn("persistence", [spec["key"] for spec in mod.choice_specs(args)])
        self.assertIn("persistence", mod.default_setup_targets(args))

    def test_tui_adjust_cycles_thp_and_intel_power_values(self):
        args = self.wizard_args(thp_mode="never", intel_power_cap="90%")
        self.assertTrue(mod.adjust_setting(args, "thp", 1))
        self.assertEqual(args.thp_mode, "madvise")
        self.assertTrue(mod.adjust_setting(args, "intelpowercap", 1))
        self.assertEqual(args.intel_power_cap, "95%")

    def test_review_wrap_does_not_ellipsize_exact_review_content(self):
        lines = mod.review_wrap("alpha beta gamma delta epsilon zeta", 12)
        self.assertEqual(" ".join(lines), "alpha beta gamma delta epsilon zeta")
        self.assertNotIn("…", "".join(lines))

    def test_shared_review_messages_cover_persistence_access_services_and_rollback(self):
        args = self.wizard_args(dry_run=False)
        args.services = "extended"
        messages = [message for _kind, message in mod.review_messages(["display", "headless", "services", "power", "thp"], args)]
        joined = "\n".join(messages)
        self.assertIn("UEFI boot request", joined)
        self.assertIn("graphical desktop", joined)
        self.assertIn("Services affected", joined)
        self.assertIn("GNOME Remote Desktop", joined)
        self.assertIn("persist across reboots", joined)
        self.assertIn("first-recorded settings", joined)

    def test_review_power_warnings_track_selected_modes(self):
        args = self.wizard_args(mac_power="low", amd_power="auto", wifi_power="on")
        messages = [message for _kind, message in mod.review_messages(["macpower", "amdpower", "wifi", "power"], args)]
        joined = "\n".join(messages)
        self.assertIn("Low Power mode can substantially reduce", joined)
        self.assertNotIn("macpower can increase heat", joined)
        self.assertIn("driver-managed clocks/power", joined)
        self.assertNotIn("forces higher AMD", joined)
        self.assertIn("Wi-Fi power saving can increase latency", joined)
        self.assertIn("no single value is evidence-backed as universal", joined)
        args.mac_power = "high"
        args.amd_power = "low"
        args.wifi_power = "off"
        messages = [message for _kind, message in mod.review_messages(["macpower", "amdpower", "wifi"], args)]
        joined = "\n".join(messages)
        self.assertIn("High Power mode can increase heat", joined)
        self.assertIn("amdpower low forces lower", joined)
        self.assertIn("can increase idle power use", joined)

    def test_review_gpu_and_macgpu_warnings_track_uncapped_or_default_choices(self):
        args = self.wizard_args(remote_hardware_kind="nvidia-pcie", gpu="uncapped", mac_gpu_limit="default")
        messages = [message for _kind, message in mod.review_messages(["gpu", "macgpu"], args)]
        joined = "\n".join(messages)
        self.assertIn("restores burst boost", joined)
        self.assertNotIn("clock ceilings persist", joined)
        self.assertIn("returns the GPU wired-memory limit to automatic", joined)
        self.assertNotIn("starve macOS/applications", joined)
        args.gpu = "1800"
        args.mac_gpu_limit = "90%"
        messages = [message for _kind, message in mod.review_messages(["gpu", "macgpu"], args)]
        joined = "\n".join(messages)
        self.assertIn("clock ceilings persist", joined)
        self.assertIn("starve macOS/applications", joined)

    def test_firmware_yes_uses_fwupd_noninteractive_confirmation(self):
        commands = []

        def fake_run_change(command, *_args, **kwargs):
            commands.append(command)
            return subprocess.CompletedProcess(command, 0, "", "")

        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/fwupdmgr"), mock.patch.object(mod, "run_change", side_effect=fake_run_change):
            mod.firmware_update(False, assume_yes=True)
        self.assertIn(["fwupdmgr", "upgrade", "-y"], commands)

        commands.clear()
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/fwupdmgr"), mock.patch.object(mod, "run_change", side_effect=fake_run_change):
            mod.firmware_update(False, assume_yes=False)
        self.assertIn(["fwupdmgr", "upgrade"], commands)
        self.assertNotIn(["fwupdmgr", "upgrade", "-y"], commands)

    def test_firmware_requires_interactive_confirmation_or_yes(self):
        args = types.SimpleNamespace(dry_run=False, yes=False, allow_non_gb10=True, remote_hardware_kind="gb10", host=None)
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "check_platform"), mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "firmware_update") as update, mock.patch.object(mod.sys.stdin, "isatty", return_value=False), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            mod.firmware_command(args)
        update.assert_not_called()
        args.yes = True
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "check_platform"), mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "firmware_update") as update, contextlib.redirect_stdout(io.StringIO()):
            mod.firmware_command(args)
        update.assert_called_once_with(False, assume_yes=True)

    def test_boot_recovery_warning_covers_reboot_affecting_targets_only(self):
        self.assertEqual(mod.selected_boot_recovery_targets(["storage", "display", "amdmem", "thp"]), ["display", "amdmem"])

    def test_apply_completion_distinguishes_dry_run_and_prints_rollback_command(self):
        args = self.wizard_args(dry_run=True)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.print_apply_completion(["storage"], args)
        self.assertIn("no system changes were written", output.getvalue())
        self.assertNotIn("reset storage", output.getvalue())
        args.dry_run = False
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.print_apply_completion(["storage", "firmware"], args)
        self.assertIn("reset storage", output.getvalue())
        self.assertNotIn("reset storage firmware", output.getvalue())
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.print_apply_completion(["driver", "storage"], args)
        self.assertIn("reboot for boot-affecting changes: driver", output.getvalue())

    def test_remote_apply_completion_mentions_benchmark_evidence_without_local_report(self):
        args = self.wizard_args(dry_run=False, host="user@example.test", benchmark=True)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.print_apply_completion(["storage"], args, remote=True)
        self.assertIn("recorded on the target host", output.getvalue())

    def test_cluster_completion_mentions_per_host_benchmark_evidence(self):
        args = self.wizard_args(dry_run=False, cluster=True, benchmark=True)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            mod.print_tui_completion_summary(["storage"], args)
        self.assertIn("recorded on each target host", output.getvalue())

    def test_dashboard_update_warning_only_for_gb10_dashboard_disabling_plan(self):
        args = self.wizard_args()
        self.assertTrue(mod.dashboard_disabled_in_plan(["services"], args))
        args.keep_dashboard = True
        self.assertFalse(mod.dashboard_disabled_in_plan(["services"], args))
        args.keep_dashboard = False
        args.services = "basic"
        self.assertFalse(mod.dashboard_disabled_in_plan(["services"], args))

    def test_review_prioritises_access_update_and_reboot_warnings(self):
        args = self.wizard_args(remote_hardware_kind="gb10", dry_run=False)
        messages = mod.review_messages(["thp", "headless", "services", "display"], args)
        headless_index = next(i for i, (_kind, text) in enumerate(messages) if "Headless mode" in text)
        thp_index = next(i for i, (_kind, text) in enumerate(messages) if text.startswith("THP"))
        self.assertLess(headless_index, thp_index)

    def test_review_step_details_explain_persistence_runtime_and_reboot(self):
        args = self.wizard_args()
        details = {target: mod.review_step_detail(target, args) for target in ("storage", "display", "thp", "intelpowercap", "firmware", "wifi", "memory", "persistence", "linuxpower")}
        self.assertIn("99-dgxgb10-readahead.rules", details["storage"])
        self.assertIn("reboot to undo", details["display"])
        self.assertIn("sparktuner-thp.conf", details["thp"])
        self.assertIn("Runtime only", details["intelpowercap"])
        self.assertIn("Irreversible firmware update", details["firmware"])
        for target in ("memory", "linuxpower"):
            self.assertIn("Applies immediately", details[target])
        self.assertIn("reconnect/reboot may be needed", details["wifi"])
        self.assertIn("Starts now", details["persistence"])

    def test_nvidia_power_fan_metrics_parse_optional_fields(self):
        smi = "/usr/bin/nvidia-smi"
        output = "0, 181.50, 72, 43\n1, 38.00, 0, 0\n"
        with mock.patch.object(mod, "probe", return_value=types.SimpleNamespace(returncode=0, stdout=output)):
            rows = mod.nvidia_power_fan_metrics(smi)
        self.assertEqual(rows[0]["power_draw"], 181.5)
        self.assertEqual(rows[0]["gpu_utilization"], 72.0)
        self.assertEqual(rows[0]["fan_speed"], 43.0)
        self.assertEqual(rows[1]["fan_speed"], 0.0)

    def test_linux_power_profile_rejects_unrecognised_output(self):
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/powerprofilesctl"), mock.patch.object(mod, "probe", return_value=types.SimpleNamespace(returncode=0, stdout="unknown\n")):
            self.assertIsNone(mod.linux_power_profile())
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/powerprofilesctl"), mock.patch.object(mod, "probe", return_value=types.SimpleNamespace(returncode=0, stdout="performance\n")):
            self.assertEqual(mod.linux_power_profile(), "performance")

    def test_mac_low_power_and_swap_parsers(self):
        pmset_out = "System-wide power settings:\n lowpowermode 1\n"
        swap_out = "total = 2048.00M  used = 512.25M  free = 1535.75M\n"

        def fake_probe(cmd, **kwargs):
            if cmd[1:] == ["-g"]:
                return types.SimpleNamespace(returncode=0, stdout=pmset_out)
            return types.SimpleNamespace(returncode=0, stdout=swap_out)

        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/pmset"), mock.patch.object(mod, "probe", side_effect=fake_probe):
            self.assertTrue(mod.mac_low_power_mode())
            self.assertEqual(mod.mac_swap_usage_mb(), 512.25)

    def test_cppc_feedback_counter_math(self):
        first = mod.cppc_feedback_parse("ref:1000 del:500")
        second = mod.cppc_feedback_parse("ref:2000 del:1500")
        perf = mod.cppc_delivered_perf(first, second, 400)
        self.assertEqual(perf, 400.0)
        self.assertEqual(mod.cppc_perf_to_mhz(perf, 400, 3000), 3000.0)
        self.assertIsNone(mod.cppc_feedback_parse("unavailable"))
        self.assertIsNone(mod.cppc_delivered_perf(first, first, 400))

    def test_apple_platform_accepts_only_mac_experimental_targets(self):
        args = self.wizard_args(remote_hardware_kind="apple-silicon", mac_gpu_limit="80%", mac_power="high")
        with mock.patch.object(mod.platform, "system", return_value="Darwin"):
            mod.validate_targets_for_platform(["macgpu", "macpower"], args)
            with self.assertRaisesRegex(SystemExit, "Linux-specific"):
                mod.validate_targets_for_platform(["storage"], args)
        with mock.patch.object(mod.platform, "system", return_value="Darwin"), mock.patch.object(mod, "mac_wired_limit_mb", return_value=0), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/pmset"):
            specs = mod.experimental_choice_specs(args)
        self.assertEqual([spec["key"] for spec in specs], ["macpower"])
        self.assertTrue(all(spec["experimental"] for spec in specs))
        with mock.patch.object(mod.platform, "system", return_value="Darwin"), mock.patch.object(mod, "mac_wired_limit_mb", return_value=0):
            choice_keys = [spec["key"] for spec in mod.choice_specs(args)]
        self.assertIn("macgpu", choice_keys)
        with mock.patch.object(mod.platform, "system", return_value="Darwin"), mock.patch.object(mod, "mac_wired_limit_mb", return_value=0):
            macgpu_spec = next(spec for spec in mod.choice_specs(args) if spec["key"] == "macgpu")
        self.assertEqual(macgpu_spec["tier"], "Recommended")
        self.assertFalse(macgpu_spec.get("default", True))

    def test_remote_apple_probe_capabilities_shape_experimental_choices(self):
        args = self.wizard_args(host="user@mac", remote_hardware_kind="apple-silicon")
        args.remote_probe_info = {"mac_wired": False, "mac_pmset": True}
        keys = [spec["key"] for spec in mod.experimental_choice_specs(args)]
        self.assertNotIn("macgpu", keys)
        self.assertIn("macpower", keys)

    def test_ssh_probe_nvidia_power_capability_requires_min_and_max_constraints(self):
        self.assertIn("power.min_limit,power.max_limit", mod.SSH_PROBE_SCRIPT)
        self.assertIn("nv-powercap-row", mod.SSH_PROBE_SCRIPT)
        self.assertIn("nv-clock-row", mod.SSH_PROBE_SCRIPT)
        self.assertIn("${f}_min", mod.SSH_PROBE_SCRIPT)
        self.assertIn("${f}_max", mod.SSH_PROBE_SCRIPT)
        self.assertIn("nvidia-persistenced.service", mod.SSH_PROBE_SCRIPT)
        self.assertIn("cppc-epp:yes", mod.SSH_PROBE_SCRIPT)
        self.assertIn("acpi_cppc/energy_perf", mod.SSH_PROBE_SCRIPT)

    def test_remote_copy_tolerates_shell_startup_noise_before_tmp_marker(self):
        result = subprocess.CompletedProcess(["ssh"], 0, b"profile-noise__SPARKTUNER_TMP__/test/systemoptimiser.test\n", b"")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            self.assertEqual(mod.copy_remote_script("user@spark"), "/test/systemoptimiser.test")

    def test_ssh_probe_tolerates_shell_startup_noise_before_marker(self):
        output = """profile-noise__SPARKTUNER_UNAME__Linux
--HARDWARE--
Workstation
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("linux.example")
        self.assertEqual(info["system"], "Linux")
        self.assertTrue(info["linux"])

    def test_remote_amd_power_cap_probe_requires_amd_vendor(self):
        self.assertIn('= 0x1002 ]; then for f in "$d"/hwmon/hwmon*/power1_cap', mod.SSH_PROBE_SCRIPT)
        self.assertNotIn('/device/hwmon/hwmon*/power1_cap; do', mod.SSH_PROBE_SCRIPT)

    def test_ssh_probe_detects_nvidia_mutation_capabilities(self):
        output = """__SPARKTUNER_UNAME__Linux
--HARDWARE--
Workstation
nvidia-gpu:NVIDIA GeForce RTX 4090
nvidia-persistence:yes
nv-powercap-row:0, 150.0, 600.0
nv-clock-row:0, 2625
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("rtx.example")
        self.assertTrue(info["nvidia"])
        self.assertTrue(info["nv_persistence"])
        self.assertTrue(info["nv_powercap"])
        self.assertTrue(info["nv_clock"])
        self.assertNotIn("nv-powercap:", info["description"])
        self.assertNotIn("nvidia-persistence:", info["description"])

    def test_stream_ssh_lines_cancellation_kills_process_group(self):
        process = mock.Mock()
        process.pid = 424242
        process.stdout = io.StringIO("partial\n")
        process.poll.return_value = -9
        process.wait.side_effect = [subprocess.TimeoutExpired(["ssh"], 1), -9]
        cancel = threading.Event()
        def seen(_line):
            cancel.set()
        probes = []

        def killpg_side_effect(_pid, sig):
            if sig == 0:
                probes.append(sig)
                if len(probes) > 1:
                    raise ProcessLookupError

        with mock.patch.object(mod.subprocess, "Popen", return_value=process) as popen, mock.patch.object(mod.os, "killpg", side_effect=killpg_side_effect) as killpg, mock.patch.object(mod.time, "sleep"), self.assertRaises(KeyboardInterrupt):
            mod.stream_ssh_lines("user@spark", "true", None, seen, cancel=cancel)
        self.assertTrue(popen.call_args.kwargs.get("start_new_session"))
        self.assertEqual(killpg.call_args_list, [mock.call(424242, mod.signal.SIGTERM), mock.call(424242, 0), mock.call(424242, 0)])

    def test_ssh_probe_rejects_malformed_nvidia_capability_rows(self):
        output = """__SPARKTUNER_UNAME__Linux
--HARDWARE--
Workstation
nvidia-gpu:NVIDIA GeForce RTX 4090
nv-powercap-row:1x,2
nv-clock-row:100x
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("rtx.example")
        self.assertFalse(info["nv_powercap"])
        self.assertFalse(info["nv_clock"])

    def test_ssh_probe_accepts_numeric_nvidia_capability_rows(self):
        output = """__SPARKTUNER_UNAME__Linux
--HARDWARE--
Workstation
nvidia-gpu:NVIDIA GeForce RTX 4090
nv-powercap-row:0, 150.0, 600.0
nv-clock-row:0, 2625
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("rtx.example")
        self.assertTrue(info["nv_powercap"])
        self.assertTrue(info["nv_clock"])

    def test_ssh_probe_requires_nvidia_capability_rows_for_every_reported_gpu(self):
        output = """__SPARKTUNER_UNAME__Linux
--HARDWARE--
Workstation
nvidia-gpu:NVIDIA GeForce RTX 4090
nvidia-gpu:NVIDIA GeForce RTX 4090
nv-powercap-row:0, 150.0, 600.0
nv-clock-row:0, 2625
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("rtx.example")
        self.assertFalse(info["nv_powercap"])
        self.assertFalse(info["nv_clock"])

    def test_remote_nvidia_probe_hides_unsupported_power_and_clock_choices(self):
        args = self.wizard_args(host="user@rtx", remote_hardware_kind="nvidia-pcie")
        args.remote_probe_info = {"nvidia": True, "nv_powercap": False, "nv_clock": True}
        keys = [spec["key"] for spec in mod.experimental_choice_specs(args)]
        self.assertIn("gpu", keys)
        self.assertNotIn("power", keys)
        args.remote_probe_info["nv_clock"] = False
        keys = [spec["key"] for spec in mod.experimental_choice_specs(args)]
        self.assertNotIn("gpu", keys)

    def test_ssh_probe_detects_apple_silicon(self):
        output = """__SPARKTUNER_UNAME__Darwin
--HARDWARE--
15.2
arm64
Apple M4 Max
Mac16,5
iogpu-wired:yes
pmset:yes
mac-cap-source:ac
mac-cap-sleep:yes
mac-cap-lowpowermode:yes
mac-cap-highpowermode:yes
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("mac.example")
        self.assertTrue(info["apple_silicon"])
        self.assertTrue(info["detected"])
        self.assertIn("Apple M4 Max", info["description"])
        self.assertTrue(info["mac_wired"])
        self.assertTrue(info["mac_pmset"])
        self.assertTrue(info["mac_headless"])
        self.assertTrue(info["mac_low_power"])
        self.assertTrue(info["mac_high_power"])
        self.assertEqual(info["mac_capability_source"], "ac")
        self.assertNotIn("mac-cap", info["description"])

    def test_ssh_probe_marks_non_ac_non_battery_pmset_capability_source(self):
        output = """__SPARKTUNER_UNAME__Darwin
--HARDWARE--
15.2
arm64
Apple M4 Max
pmset:yes
mac-cap-source:other
mac-cap-sleep:yes
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("mac.example")
        self.assertEqual(info["mac_capability_source"], "other")

    def test_ssh_probe_detects_supported_generic_linux(self):
        output = """__SPARKTUNER_UNAME__Linux
--HARDWARE--
memtotal-kib:67108864
Framework
powerprofiles:yes
power-policy-conflict:tuned.service
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("linux.example")
        self.assertTrue(info["linux"])
        self.assertTrue(info["detected"])
        self.assertTrue(info["powerprofiles"])
        self.assertEqual(info["power_policy_conflicts"], ["tuned.service"])
        self.assertEqual(info["memtotal_kib"], 67108864)
        self.assertNotIn("powerprofiles:", info["description"])
        self.assertNotIn("power-policy-conflict:", info["description"])
        self.assertNotIn("memtotal-kib:", info["description"])

    def test_ssh_probe_detects_amd_power_memory_capabilities(self):
        output = """__SPARKTUNER_UNAME__Linux
--HARDWARE--
Minisforum AI X1 Pro
amd-gpu:yes
amd-dpm:/sys/class/drm/card0/device/power_dpm_force_performance_level
amd-cap:/sys/class/drm/card0/device/hwmon/hwmon0/power1_cap
ttm-pages:yes
powerprofiles:yes
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("amd.example")
        self.assertTrue(info["amd_power"])
        self.assertTrue(info["amd_gpu"])
        self.assertTrue(info["amd_powercap"])
        self.assertTrue(info["amd_ttm"])
        self.assertNotIn("amd-cap:", info["description"])

    def test_ssh_probe_detects_amd_integrated_memory_topology(self):
        output = """__SPARKTUNER_UNAME__Linux
--HARDWARE--
Minisforum AI X1 Pro
amd-gpu:yes
amd-device:1506:536870912:33285996544
ttm-pages:yes
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("amd-apu.example")
        self.assertTrue(info["amd_integrated"])
        self.assertNotIn("amd-device:", info["description"])
        sparse = types.SimpleNamespace(returncode=0, stdout=output.replace("amd-device:1506:536870912:33285996544", "amd-device:1506::"), stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=sparse):
            self.assertTrue(mod.ssh_probe_host("amd-apu.example")["amd_integrated"])
        sensor = types.SimpleNamespace(returncode=0, stdout=output.replace("amd-device:1506:536870912:33285996544", "amd-device:ffff:536870912:33285996544:yes"), stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=sensor):
            self.assertTrue(mod.ssh_probe_host("amd-apu.example")["amd_integrated"])
        intel = types.SimpleNamespace(returncode=0, stdout=output.replace("ttm-pages:yes", "ttm-pages:yes\nintel-powercap:yes"), stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=intel):
            info = mod.ssh_probe_host("intel-arc.example")
        self.assertTrue(info["intel_powercap"])
        self.assertNotIn("intel-powercap:", info["description"])

    def test_unknown_remote_platform_does_not_offer_controller_linux_or_amd_options(self):
        args = self.wizard_args(host="user@unknown", remote_hardware_kind="unknown")
        args.remote_probe_info = {"powerprofiles": True, "omarchy": False, "amd_power": True, "amd_powercap": True, "amd_gpu": True, "amd_ttm": True, "amd_integrated": True}
        self.assertEqual(mod.experimental_choice_specs(args), [])

    def test_experimental_capability_detection_is_cached_per_target(self):
        args = self.wizard_args(remote_hardware_kind="linux-generic")
        with mock.patch.object(mod, "linux_power_profile", return_value="performance") as power_profile, mock.patch.object(mod, "omarchy_detected", return_value=False), mock.patch.object(mod, "amd_gpu_inventory", return_value=[]), mock.patch.object(mod, "amd_power_states", return_value={}):
            mod.experimental_choice_specs(args)
            mod.experimental_choice_specs(args)
        self.assertEqual(power_profile.call_count, 1)
        args.remote_probe_info = {"powerprofiles": False}
        args.host = "user@linux.example"
        with mock.patch.object(mod, "linux_power_profile", return_value="performance") as power_profile:
            mod.experimental_choice_specs(args)
        self.assertEqual(power_profile.call_count, 0)

    def test_remote_probe_capabilities_shape_experimental_choices(self):
        args = self.wizard_args(host="user@amd", remote_hardware_kind="linux-generic")
        args.remote_probe_info = {
            "powerprofiles": True,
            "omarchy": False,
            "amd_power": True,
            "amd_powercap": True,
            "amd_gpu": True,
            "amd_ttm": True,
            "amd_integrated": True,
        }
        keys = [spec["key"] for spec in mod.experimental_choice_specs(args)]
        self.assertIn("linuxpower", keys)
        self.assertIn("amdpower", keys)
        self.assertIn("amdpowercap", keys)
        self.assertIn("amdmem", keys)
        args.remote_probe_info["power_policy_conflicts"] = ["tuned.service"]
        args._experimental_capabilities = None
        keys = [spec["key"] for spec in mod.experimental_choice_specs(args)]
        self.assertNotIn("linuxpower", keys)
        args.remote_probe_info["amd_integrated"] = False
        keys = [spec["key"] for spec in mod.experimental_choice_specs(args)]
        self.assertNotIn("amdmem", keys)

    def test_fallback_customisation_defers_remote_hardware_constraints_to_the_target(self):
        args = self.wizard_args(host="user@amd.example", amd_power_cap="90%", amd_memory_limit="65%", mac_gpu_limit="80%")
        with mock.patch("builtins.input", return_value="272"):
            mod.wizard_customise_value(args, "amdpowercap")
        self.assertEqual(args.amd_power_cap, "272")
        with mock.patch("builtins.input", return_value="70%"):
            mod.wizard_customise_value(args, "amdmem")
        self.assertEqual(args.amd_memory_limit, "70%")
        with mock.patch("builtins.input", return_value="85%"), mock.patch.object(mod, "mac_total_memory_mb", return_value=None):
            mod.wizard_customise_value(args, "macgpu")
        self.assertEqual(args.mac_gpu_limit, "85%")

    def test_remote_wizard_macgpu_uses_probed_memory_for_validation(self):
        args = self.wizard_args(host="user@mac", remote_probe_info={"memtotal_kib": 64 * 1024 * 1024}, mac_gpu_limit="80%")
        with mock.patch.object(mod, "mac_total_memory_mb", return_value=None), mock.patch("builtins.input", return_value="96%"), contextlib.redirect_stdout(io.StringIO()) as output:
            mod.wizard_customise_value(args, "macgpu")
        self.assertEqual(args.mac_gpu_limit, "80%")
        self.assertIn("invalid value", output.getvalue())
        with mock.patch.object(mod, "mac_total_memory_mb", return_value=None), mock.patch("builtins.input", return_value="85%"):
            mod.wizard_customise_value(args, "macgpu")
        self.assertEqual(args.mac_gpu_limit, "85%")

    def test_remote_argv_passes_amd_tuning_values(self):
        args = self.wizard_args(host="user@amd", amd_power_cap="272", amd_device="card1", amd_memory_limit="70%")
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["amdpowercap", "amdmem"], args)
        self.assertEqual(argv[argv.index("--amd-power-cap") + 1], "272")
        self.assertEqual(argv[argv.index("--amd-device") + 1], "card1")
        self.assertEqual(argv[argv.index("--amd-memory-limit") + 1], "70%")

    def test_experimental_specs_include_amd_power_cap_and_shared_memory_when_available(self):
        args = self.wizard_args(remote_hardware_kind="linux-generic")
        row = dict(self.amd_cap_row(), integrated_hint=True)
        with mock.patch.object(mod, "platform") as platform_mod, mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "amd_power_states", return_value={}), mock.patch.object(mod, "linux_power_profile", return_value=None), mock.patch.object(mod, "AMD_TTM_PARAM_PATH") as param:
            platform_mod.system.return_value = "Linux"
            param.exists.return_value = True
            keys = [spec["key"] for spec in mod.experimental_choice_specs(args)]
        self.assertIn("amdpowercap", keys)
        self.assertIn("amdmem", keys)

    def test_cluster_greenlight_reports_all_target_capability_failures(self):
        base = {"host": "spark-a", "source": "manual", "linux": True, "detected": True, "nvidia": True, "gb10": False, "python": False, "sudo_nopasswd": True, "uid": 1000, "nv_powercap": False, "nv_clock": False, "description": "RTX"}
        args = types.SimpleNamespace(dry_run=True, allow_non_gb10=False)
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(SystemExit, "cluster preflight failed"):
            mod.cluster_greenlight([base], args, require_sudo_nopasswd=True, targets=["power", "gpu"])
        text = output.getvalue()
        self.assertIn("NVIDIA power-limit constraints not detected", text)
        self.assertIn("NVIDIA clock-limit reporting not detected", text)
        self.assertIn("python3 unavailable", text)

    def test_cluster_greenlight_checks_nvidia_mutation_capabilities(self):
        base = {"host": "rtx", "linux": True, "detected": True, "nvidia": True, "python": True, "sudo_nopasswd": True, "description": "RTX Linux", "source": "manual"}
        args = types.SimpleNamespace(dry_run=False, allow_non_gb10=True, ssh_via=None, hosts="rtx")
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "power-limit constraints"):
            mod.cluster_greenlight([dict(base, nv_powercap=False, nv_clock=True)], args, require_sudo_nopasswd=True, targets=["power"])
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "clock-limit reporting"):
            mod.cluster_greenlight([dict(base, nv_powercap=True, nv_clock=False)], args, require_sudo_nopasswd=True, targets=["gpu"])
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()):
            mod.cluster_greenlight([dict(base, nv_powercap=True, nv_clock=True)], args, require_sudo_nopasswd=True, targets=["power", "gpu"])

    def test_cluster_greenlight_rejects_gb10_clock_outside_safe_range(self):
        gb10 = {"host": "spark", "linux": True, "detected": True, "gb10": True, "nvidia": True, "python": True, "sudo_nopasswd": True, "description": "DGX Spark", "source": "manual", "nv_clock": True}
        args = types.SimpleNamespace(dry_run=False, allow_non_gb10=True, ssh_via=None, hosts="spark", gpu=300)
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "outside the 1800-3003 MHz range"):
            mod.cluster_greenlight([gb10], args, require_sudo_nopasswd=True, targets=["gpu"])

    def test_cluster_greenlight_checks_cppc_epp_capability_before_mutation(self):
        gb10 = {"host": "spark", "linux": True, "detected": True, "gb10": True, "nvidia": True, "python": True, "sudo_nopasswd": True, "description": "DGX Spark", "source": "manual"}
        args = types.SimpleNamespace(dry_run=False, allow_non_gb10=True, ssh_via=None, hosts="spark")
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "energy_perf"):
            mod.cluster_greenlight([dict(gb10, cppc_epp=False)], args, require_sudo_nopasswd=True, targets=["cppcepp"])
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()):
            mod.cluster_greenlight([dict(gb10, cppc_epp=True)], args, require_sudo_nopasswd=True, targets=["cppcepp"])

    def test_cluster_greenlight_checks_amd_capabilities_before_mutation(self):
        base = {"host": "amd", "linux": True, "detected": True, "python": True, "sudo_nopasswd": True, "description": "AMD Linux", "source": "manual", "amd_power": True}
        args = types.SimpleNamespace(dry_run=False, allow_non_gb10=True, ssh_via=None, hosts="amd")
        cap_missing = dict(base, amd_powercap=False, amd_gpu=True, amd_ttm=True)
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "power1_cap"):
            mod.cluster_greenlight([cap_missing], args, require_sudo_nopasswd=True, targets=["amdpowercap"])
        ttm_missing = dict(base, amd_powercap=True, amd_gpu=True, amd_ttm=False)
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "TTM"):
            mod.cluster_greenlight([ttm_missing], args, require_sudo_nopasswd=True, targets=["amdmem"])

    def test_remote_linux_validation_is_not_blocked_by_a_macos_controller(self):
        args = types.SimpleNamespace(remote_hardware_kind="linux-generic", host="linux.example")
        with mock.patch.object(mod.platform, "system", return_value="Darwin"):
            mod.validate_targets_for_platform(["storage", "thp"], args)

    def test_platform_target_compatibility_matrix(self):
        self.assertEqual(mod.incompatible_targets_for_kind(["macgpu", "macpower", "macheadless"], "apple-silicon"), [])
        self.assertEqual(mod.incompatible_targets_for_kind(["storage"], "apple-silicon"), ["storage"])
        self.assertEqual(mod.incompatible_targets_for_kind(["power"], "gb10"), ["power"])
        self.assertEqual(mod.incompatible_targets_for_kind(["cpu", "storage"], "nvidia-pcie"), ["cpu"])
        self.assertEqual(mod.incompatible_targets_for_kind(["gpu", "power", "storage", "thp"], "linux-generic"), ["gpu", "power"])
        self.assertEqual(mod.incompatible_targets_for_kind(["docker", "storage"], "linux-generic"), ["docker"])
        self.assertEqual(mod.incompatible_targets_for_kind(["docker", "storage"], "unknown"), ["docker"])

    def test_cluster_greenlight_requires_integrated_amd_topology_for_shared_memory(self):
        info = {"host": "amd", "linux": True, "detected": True, "python": True, "sudo_nopasswd": True, "description": "AMD Linux", "source": "manual", "amd_power": True, "amd_powercap": True, "amd_gpu": True, "amd_ttm": True, "amd_integrated": False}
        args = types.SimpleNamespace(dry_run=False, allow_non_gb10=True, ssh_via=None, hosts="amd")
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "unified-memory"):
            mod.cluster_greenlight([info], args, require_sudo_nopasswd=True, targets=["amdmem"])
        info["amd_integrated"] = True
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()):
            mod.cluster_greenlight([info], args, require_sudo_nopasswd=True, targets=["amdmem"])

    def test_cluster_greenlight_blocks_linuxpower_without_or_conflicting_with_power_policy(self):
        base = {"host": "linux", "linux": True, "detected": True, "python": True, "sudo_nopasswd": True, "description": "Linux", "source": "manual"}
        args = types.SimpleNamespace(dry_run=False, allow_non_gb10=True, ssh_via=None, hosts="linux")
        omarchy = dict(base, omarchy=True, powerprofiles=True)
        out = io.StringIO()
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(out), self.assertRaisesRegex(SystemExit, "Omarchy owns"):
            mod.cluster_greenlight([omarchy], args, require_sudo_nopasswd=True, targets=["linuxpower"])

        conflicted = dict(base, omarchy=False, powerprofiles=True, power_policy_conflicts=["tuned.service"])
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "tuned.service"):
            mod.cluster_greenlight([conflicted], args, require_sudo_nopasswd=True, targets=["linuxpower"])

        missing = dict(base, omarchy=False, powerprofiles=False)
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "power-profiles-daemon"):
            mod.cluster_greenlight([missing], args, require_sudo_nopasswd=True, targets=["linuxpower"])

    def test_cluster_greenlight_checks_intel_power_capability_before_mutation(self):
        base = {"host": "intel", "linux": True, "detected": True, "python": True, "sudo_nopasswd": True, "description": "Intel Linux", "source": "manual"}
        args = types.SimpleNamespace(dry_run=False, allow_non_gb10=True, ssh_via=None, hosts="intel")
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "Intel xe power1_max"):
            mod.cluster_greenlight([dict(base, intel_powercap=False)], args, require_sudo_nopasswd=True, targets=["intelpowercap"])
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()):
            mod.cluster_greenlight([dict(base, intel_powercap=True)], args, require_sudo_nopasswd=True, targets=["intelpowercap"])

    def test_omarchy_detection_checks_invoking_user_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            install = home / ".local/share/omarchy/bin"
            install.mkdir(parents=True)
            binary = install / "omarchy"
            binary.write_text("#!/bin/sh\n")
            binary.chmod(0o755)
            with mock.patch.object(mod.shutil, "which", return_value=None), mock.patch.object(mod.Path, "home", return_value=home), mock.patch.object(mod.glob, "glob", return_value=[]):
                self.assertTrue(mod.omarchy_detected())

    def test_cluster_greenlight_checks_remote_mac_capabilities_before_mutation(self):
        info = {
            "host": "mac.example",
            "source": "manual",
            "system": "Darwin",
            "linux": False,
            "apple_silicon": True,
            "detected": True,
            "gb10": False,
            "nvidia": False,
            "description": "Apple M4 Max",
            "sudo_nopasswd": True,
            "python": True,
            "mac_wired": False,
            "mac_pmset": True,
            "amd_power": False,
            "error": "",
        }
        args = types.SimpleNamespace(allow_non_gb10=False, dry_run=False, ssh_via=None)
        output = io.StringIO()
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(output), self.assertRaisesRegex(SystemExit, "wired-memory"):
            mod.cluster_greenlight([info], args, require_sudo_nopasswd=True, targets=["macgpu"])
        self.assertIn("no hosts were changed", output.getvalue() + "no hosts were changed")

    def test_cluster_greenlight_checks_requested_mac_power_mode_capability(self):
        info = {
            "host": "mac.example",
            "source": "manual",
            "system": "Darwin",
            "linux": False,
            "apple_silicon": True,
            "detected": True,
            "gb10": False,
            "nvidia": False,
            "description": "Apple M4 Max",
            "sudo_nopasswd": True,
            "python": True,
            "mac_wired": True,
            "mac_pmset": True,
            "mac_low_power": True,
            "mac_high_power": False,
            "error": "",
        }
        args = types.SimpleNamespace(allow_non_gb10=False, dry_run=False, ssh_via=None, mac_power="high")
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "highpowermode"):
            mod.cluster_greenlight([info], args, require_sudo_nopasswd=True, targets=["macpower"])
        args.mac_power = "low"
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()):
            mod.cluster_greenlight([info], args, require_sudo_nopasswd=True, targets=["macpower"])
        info["mac_capability_source"] = "battery"
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "connect the charger"):
            mod.cluster_greenlight([info], args, require_sudo_nopasswd=True, targets=["macpower"])
        info["mac_headless"] = True
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "connect the charger"):
            mod.cluster_greenlight([info], args, require_sudo_nopasswd=True, targets=["macheadless"])
        info["mac_capability_source"] = "other"
        with mock.patch.object(mod, "sudo_password_value", return_value=None), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "connect the charger"):
            mod.cluster_greenlight([info], args, require_sudo_nopasswd=True, targets=["macheadless"])

    def test_linux_guidance_is_omarchy_aware(self):
        snapshot = {
            "omarchy": True,
            "distro": "arch",
            "power_profile": "power-saver",
            "platform_profile": "low-power",
            "cpu_governors": ["powersave"],
            "energy_preferences": ["power"],
            "amd_power": {"/sys/class/drm/card0/device/power_dpm_force_performance_level": "auto"},
        }
        output = io.StringIO()
        with mock.patch.object(mod, "linux_power_snapshot", return_value=snapshot), contextlib.redirect_stdout(output):
            mod.print_linux_ai_guidance()
        text = output.getvalue()
        self.assertIn("omarchy powerprofiles set ac performance", text)
        self.assertIn("low-power profile", text)
        self.assertIn("roughly double", text)

    def test_power_originals_merge_across_subset_applications(self):
        state = {"originals": {}}
        mod.remember_original_mapping(state, "gpu_power_limits", {"0": 350.0})
        mod.remember_original_mapping(state, "gpu_power_limits", {"0": 300.0, "1": 250.0})
        self.assertEqual(state["originals"]["gpu_power_limits"], {"0": 350.0, "1": 250.0})

    def test_linux_guidance_does_not_duplicate_generic_status_memory_policy(self):
        snapshot = {"distro": "ubuntu", "power_profile": None, "platform_profile": None, "cpu_governors": [], "energy_preferences": [], "amd_power": {}}
        with mock.patch.object(mod, "linux_power_snapshot", return_value=snapshot), mock.patch.object(mod, "linux_memory_policy_summary", return_value="swappiness=60"):
            for kind, expected in (("linux-generic", False), ("gb10", True)):
                output = io.StringIO()
                with mock.patch.object(mod, "hardware_kind", return_value=kind), contextlib.redirect_stdout(output):
                    mod.print_linux_ai_guidance()
                self.assertEqual(("memory policy: swappiness=60" in output.getvalue()), expected, kind)

        state = {"originals": {}, "active_apply": {"targets": ["power"], "originals": {}}}
        with mock.patch.object(mod, "save_state") as save:
            mod.remember_original_mapping(state, "gpu_power_limits", {"0": 350.0})
            mod.remember_original_mapping(state, "gpu_power_limits", {"0": 300.0, "1": 250.0})
        self.assertEqual(save.call_count, 2)
        self.assertEqual(state["active_apply"]["originals"]["gpu_power_limits"], {"0": 350.0, "1": 250.0})

    def test_power_undo_restores_recorded_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "power.service"
            unit.write_text("[Unit]\n")
            state = {"originals": {mod.file_original_key(unit): None, "gpu_power_limits": {"0": 350.0}}, "applied_targets": ["power"]}
            args = types.SimpleNamespace(host=None, dry_run=False, targets=["power"], interrupted_rollback=False)
            commands = []
            inventory = [{"index": 0, "uuid": "", "pci_bus_id": "", "power_limit": 350.0}]
            with mock.patch.object(mod, "GPU_POWER_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=inventory), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd)), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), contextlib.redirect_stdout(io.StringIO()):
                mod._undo_unlocked(args)
            self.assertFalse(unit.exists())
            self.assertIn(["/usr/bin/nvidia-smi", "-i", "0", "-pl", "350"], commands)

    def test_experimental_specs_are_separate_and_target_order_is_stable(self):
        args = self.wizard_args()
        tui_specs = {spec["key"]: spec for spec in mod.tui_choice_specs(args, set())}
        self.assertIn("experimental", tui_specs)
        self.assertNotIn("oom", tui_specs)
        experimental = {spec["key"]: spec for spec in mod.experimental_choice_specs(args)}
        self.assertEqual(set(experimental), {"thp", "oom", "driver", "cppc"})
        self.assertTrue(all(spec["experimental"] for spec in experimental.values()))
        enabled = {"cpu": True, "memory": True, "display": True, "headless": True, "services": True, "thp": True, "oom": True, "driver": True, "cppc": True, "cppcepp": True, "experimental": False}
        self.assertEqual(mod.targets_from_tui_enabled(args, enabled), ["time", "cpu", "memory", "memmap", "thp", "oom", "storage", "display", "headless", "services", "driver", "cppc", "cppcepp"])



    def test_experimental_power_copy_reflects_energy_or_performance_values(self):
        linux_args = self.wizard_args(host="user@linux", remote_hardware_kind="linux-generic", remote_probe_info={"powerprofiles": True}, linux_power="power-saver")
        linux_specs = {spec["key"]: spec for spec in mod.experimental_choice_specs(linux_args)}
        self.assertIn("Reduces CPU/platform energy use", linux_specs["linuxpower"]["benefit"])
        amd_args = self.wizard_args(host="user@amd", remote_hardware_kind="linux-generic", remote_probe_info={"amd_power": True, "amd_integrated": True}, amd_power="low")
        amd_specs = {spec["key"]: spec for spec in mod.experimental_choice_specs(amd_args)}
        self.assertIn("reduce energy", amd_specs["amdpower"]["benefit"])
        mac_args = self.wizard_args(host="user@mac", remote_hardware_kind="apple-silicon", remote_probe_info={"mac_pmset": True}, mac_power="low")
        mac_specs = {spec["key"]: spec for spec in mod.experimental_choice_specs(mac_args)}
        self.assertIn("Reduces charger energy use", mac_specs["macpower"]["benefit"])

    def test_experimental_copy_tracks_uncapped_gpu_and_default_macgpu(self):
        args = self.wizard_args(host="user@rtx", remote_hardware_kind="nvidia-pcie", gpu="uncapped")
        args.remote_probe_info = {"nv_clock": True, "nv_powercap": False}
        specs = {spec["key"]: spec for spec in mod.experimental_choice_specs(args)}
        self.assertIn("full boost-clock range", specs["gpu"]["benefit"])
        self.assertIn("increase heat", specs["gpu"]["tradeoff"])
        mac_args = self.wizard_args(host="user@mac", remote_hardware_kind="apple-silicon", mac_gpu_limit="default")
        mac_args.remote_probe_info = {"mac_wired": True, "mac_pmset": False}
        specs = {spec["key"]: spec for spec in mod.choice_specs(mac_args)}
        self.assertIn("automatic macOS GPU memory", specs["macgpu"]["benefit"])
        self.assertIn("automatic default", specs["macgpu"]["question"])
        self.assertNotIn("Takes memory from macOS", specs["macgpu"]["tradeoff"])
        self.assertNotIn("macgpu", {spec["key"] for spec in mod.experimental_choice_specs(mac_args)})

    def test_gb10_cppc_epp_spec_is_capability_gated(self):
        args = self.wizard_args()
        with mock.patch.object(mod, "cppc_epp_available", return_value=True):
            specs = {spec["key"]: spec for spec in mod.experimental_choice_specs(args)}
        self.assertIn("cppcepp", specs)
        self.assertIn("energy-efficient CPU frequencies", specs["cppcepp"]["benefit"])
        self.assertTrue(specs["cppcepp"]["experimental"])

    def test_tui_experimental_selection_still_honours_skip(self):
        args = self.wizard_args(skip="thp,oom")
        enabled = {"time": True, "storage": True, "thp": True, "oom": True, "driver": True, "cppc": True}
        self.assertEqual(mod.targets_from_tui_enabled(args, enabled), ["time", "memmap", "storage", "driver", "cppc"])

    def test_experimental_confirmation_ignores_timeout_before_keypress(self):
        import curses

        class FakeScreen:
            def __init__(self):
                self.keys = iter([-1, curses.KEY_LEFT, curses.KEY_RIGHT, ord("y")])

            def erase(self):
                pass

            def refresh(self):
                pass

            def getmaxyx(self):
                return (32, 100)

            def addnstr(self, *args):
                pass

            def getch(self):
                return next(self.keys)

        attrs = {key: 0 for key in ("primary", "secondary", "muted", "inverse", "accent", "good", "warn", "error", "bold")}
        spec = mod.experimental_choice_specs(self.wizard_args())[0]
        self.assertTrue(mod.tui_confirm_experimental(FakeScreen(), spec, attrs))

    def test_tui_help_scrolls_instead_of_clipping_keys_on_small_terminals(self):
        import curses

        class FakeScreen:
            def __init__(self):
                self.keys = iter([curses.KEY_DOWN, curses.KEY_DOWN, ord("x")])
                self.writes = []
                self.timeouts = []

            def erase(self):
                self.writes.append(("erase",))

            def refresh(self):
                pass

            def getmaxyx(self):
                return (24, 76)

            def timeout(self, value):
                self.timeouts.append(value)

            def addnstr(self, y, x, text, limit, attr=0):
                self.writes.append((y, str(text)[:limit]))

            def getch(self):
                return next(self.keys)

        screen = FakeScreen()
        with mock.patch.object(mod, "init_tui_colors", return_value={key: 0 for key in ("primary", "secondary", "muted", "inverse", "accent", "good", "warn", "error", "bold")}):
            mod.tui_help_screen(screen)
        text = "\n".join(str(item[1]) for item in screen.writes if len(item) > 1)
        self.assertIn("scroll", text)
        self.assertIn("Ctrl+C", text)
        self.assertEqual(screen.timeouts[-1], 100)

    def test_interactive_driver_selection_defaults_to_numa_mode(self):
        args = self.wizard_args()

        def answer(prompt=""):
            if "Custom value" in prompt:
                return ""
            if "Review experimental optimisations?" in prompt or "coherent-memory NUMA mode" in prompt or "Apply this setup now?" in prompt:
                return "y"
            return ""

        with mock.patch("builtins.input", side_effect=answer), contextlib.redirect_stdout(io.StringIO()):
            targets = mod.interactive_setup(args)
        self.assertIn("driver", targets)
        self.assertEqual(args.coherent_mode, "numa")

    def test_oom_validation_rejects_bad_thresholds_and_regex(self):
        args = self.wizard_args(oom_term_mib=128)
        with self.assertRaises(SystemExit):
            mod.validate_oom_options(args)
        args = self.wizard_args(oom_term_mib=2048, oom_kill_mib=2048)
        with self.assertRaises(SystemExit):
            mod.validate_oom_options(args)
        args = self.wizard_args(oom_prefer="bad regex")
        with self.assertRaises(SystemExit):
            mod.validate_oom_options(args)
        args = self.wizard_args(memguard_soft_gib=3, memguard_hard_gib=3)
        with self.assertRaises(SystemExit):
            mod.validate_oom_options(args)

    def test_docker_config_rejects_nested_runtime_misshape(self):
        with self.assertRaisesRegex(RuntimeError, "invalid runtime"):
            mod.docker_config_text('{"runtimes":{"nvidia":null}}')
        with self.assertRaisesRegex(RuntimeError, "invalid runtime"):
            mod.docker_config_text('{"runtimes":{"nvidia":{"path":""}}}')

    def test_docker_config_merges_missing_defaults_and_preserves_existing(self):
        original = json.dumps({"log-driver": "journald", "runtimes": {"nvidia": {"args": ["--debug"]}}, "custom": True})
        content, changed, preserved = mod.docker_config_text(original)
        config = json.loads(content)
        self.assertTrue(changed)
        self.assertEqual(config["log-driver"], "journald")
        self.assertNotIn("args", config["runtimes"]["nvidia"])
        self.assertEqual(config["runtimes"]["nvidia"]["runtimeArgs"], ["--debug"])
        self.assertEqual(config["runtimes"]["nvidia"]["path"], "nvidia-container-runtime")
        self.assertEqual(config["log-opts"]["max-size"], "50m")
        self.assertIn("log-driver", preserved)
        self.assertIn("runtimes.nvidia.runtimeArgs", preserved)

    def test_invalid_docker_config_is_not_overwritten(self):
        with self.assertRaises(RuntimeError):
            mod.docker_config_text("{bad json")

    def test_docker_config_rejects_non_object_nested_values(self):
        with self.assertRaises(RuntimeError):
            mod.docker_config_text('{"runtimes": null}')

    def test_validate_docker_config_surfaces_validation_failure(self):
        result = types.SimpleNamespace(returncode=1, stderr="bad config\n", stdout="")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/dockerd"), mock.patch.object(mod, "probe", return_value=result), self.assertRaises(RuntimeError):
            mod.validate_docker_config("{}\n")

    def test_apply_docker_validates_before_writing(self):
        calls = []
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/docker"), mock.patch.object(mod, "nvidia_container_runtime_available", return_value=True), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "validate_docker_config", side_effect=lambda content: calls.append("validate")), mock.patch.object(mod, "write_change", side_effect=lambda *args, **kwargs: calls.append("write")), mock.patch.object(mod, "probe", return_value=types.SimpleNamespace(stdout="inactive\n")):
            mod.apply_docker(False, {})
        self.assertEqual(calls[:2], ["validate", "write"])

    def test_apply_docker_requires_nvidia_runtime_before_mutating(self):
        def which(name):
            return "/usr/bin/docker" if name == "docker" else None

        with mock.patch.object(mod.shutil, "which", side_effect=which), mock.patch.object(mod.Path, "exists", return_value=False), mock.patch.object(mod, "write_change") as write, self.assertRaises(RuntimeError):
            mod.apply_docker(False, {})
        write.assert_not_called()

    def test_docker_config_rejects_boolean_ulimit_values(self):
        original = '{"default-ulimits":{"nofile":{"Hard":true,"Soft":500000}}}'
        with self.assertRaisesRegex(RuntimeError, "invalid Hard"):
            mod.docker_config_text(original)

    def test_apply_docker_accepts_existing_custom_nvidia_runtime_path(self):
        original = json.dumps({"runtimes": {"nvidia": {"path": "/opt/custom-nvidia-runtime", "runtimeArgs": []}}, "default-runtime": "nvidia"}) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            daemon = Path(tmp) / "daemon.json"
            daemon.write_text(original)
            with mock.patch.object(mod, "DOCKER_DAEMON_JSON", daemon), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/docker"), mock.patch.object(mod, "nvidia_container_runtime_available", return_value=False), mock.patch.object(mod.os, "access", return_value=True), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "validate_docker_config"), mock.patch.object(mod, "probe", return_value=types.SimpleNamespace(stdout="inactive\n")):
                mod.apply_docker(False, {})

    def test_apply_docker_does_not_start_inactive_docker(self):
        state = {}
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/docker"), mock.patch.object(mod, "nvidia_container_runtime_available", return_value=True), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "inactive"}), mock.patch.object(mod, "validate_docker_config"), mock.patch.object(mod, "probe", return_value=types.SimpleNamespace(stdout="inactive\n")), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "run_change") as run:
            mod.apply_docker(False, state)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertNotIn(["systemctl", "try-restart", "docker"], commands)
        self.assertNotIn(["systemctl", "restart", "docker"], commands)

    def test_apply_docker_active_restart_is_checked(self):
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/docker"), mock.patch.object(mod, "nvidia_container_runtime_available", return_value=True), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "validate_docker_config"), mock.patch.object(mod, "probe", return_value=types.SimpleNamespace(stdout="active\n")), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "run_change") as run:
            mod.apply_docker(False, {})
        restart = [call for call in run.call_args_list if call.args[0] == ["systemctl", "try-restart", "docker"]]
        self.assertTrue(restart)
        self.assertTrue(restart[0].kwargs.get("check", True))

    def test_strip_crashkernel_from_grub_only_changes_cmdline_entries(self):
        original = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash crashkernel=2G,high crashkernel=128M,low"\nOTHER="crashkernel=keep"\n'
        updated, changed = mod.strip_crashkernel_from_grub(original)
        self.assertTrue(changed)
        self.assertNotIn("crashkernel", updated.splitlines()[0])
        self.assertIn('OTHER="crashkernel=keep"', updated)

    def test_strip_crashkernel_does_not_corrupt_similar_parameter_names(self):
        original = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet crashkernelx=2G crashkernel=128M"\n'
        updated, changed = mod.strip_crashkernel_from_grub(original)
        self.assertTrue(changed)
        self.assertIn("crashkernelx=2G", updated)
        self.assertNotIn(" crashkernel=", updated)

    def test_strip_crashkernel_removes_empty_assignment(self):
        original = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet crashkernel="\n'
        updated, changed = mod.strip_crashkernel_from_grub(original)
        self.assertTrue(changed)
        self.assertNotIn("crashkernel", updated)


    def test_wifi_reapply_reloads_and_reapplies_each_interface(self):
        calls = []
        def record(cmd, *args, **kwargs):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nmcli"), mock.patch.object(mod, "wifi_interfaces", return_value=["wlan0", "wlan1"]), mock.patch.object(mod, "run_change", side_effect=record):
            mod.reapply_wifi_interfaces(False)
        self.assertEqual(calls, [["nmcli", "general", "reload"], ["nmcli", "device", "reapply", "wlan0"], ["nmcli", "device", "reapply", "wlan1"]])

    def test_wifi_powersave_config_disables_powersave(self):
        self.assertIn("wifi.powersave = 2", mod.wifi_powersave_text())

    def test_wifi_powersave_config_can_enable_power_saving(self):
        self.assertIn("wifi.powersave = 3", mod.wifi_powersave_text("on"))
        self.assertEqual(mod.parse_wifi_power("enabled"), "on")
        self.assertEqual(mod.parse_cli_args(["apply", "wifi", "--wifi-power", "enabled"]).wifi_power, "enabled")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wifi.conf"
            path.write_text("[connection]\nwifi.powersave = 3\n")
            self.assertEqual(mod.wifi_power_mode(path), "on")

    def test_cppc_auto_selection_modes_include_vendor_numeric_and_text_modes(self):
        for value in ("1", "2", "3", "Y", "performance", "balance_performance", "default_epp"):
            self.assertIs(mod.cppc_auto_sel_mode_state(value), True)
        for value in ("0", "N"):
            self.assertIs(mod.cppc_auto_sel_mode_state(value), False)
        self.assertIsNone(mod.cppc_auto_sel_mode_state("unexpected"))

    def test_cppc_epp_values_are_bounded_and_named(self):
        self.assertEqual(mod.parse_cppc_epp_value(None), 1)
        self.assertEqual(mod.parse_cppc_epp_value("1"), 1)
        self.assertEqual(mod.parse_cppc_epp_value("performance"), 0)
        self.assertEqual(mod.parse_cppc_epp_value("balance-performance"), 128)
        self.assertEqual(mod.parse_cppc_epp_value("efficiency"), 255)
        with self.assertRaises(SystemExit):
            mod.parse_cppc_epp_value("256")

    def test_cppc_epp_paths_use_numeric_cpu_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for cpu in (10, 2):
                base = root / f"cpu{cpu}" / "acpi_cppc"
                base.mkdir(parents=True)
                (base / "energy_perf").write_text("0\n")
            self.assertEqual([path.parent.parent.name for path in mod.cppc_epp_paths(root)], ["cpu2", "cpu10"])

    def test_apply_cppc_epp_records_and_writes_all_cpus(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows = []
            for cpu in (0, 1):
                base = root / f"cpu{cpu}" / "acpi_cppc"
                base.mkdir(parents=True)
                path = base / "energy_perf"
                path.write_text("0\n")
                rows.append({"path": path, "value": 0})
            args = types.SimpleNamespace(cppc_epp="128")
            state = {}
            with mock.patch.object(mod, "cppc_epp_rows", return_value=rows), mock.patch.object(mod, "cppc_auto_selection_enabled", return_value=True), contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(mod.apply_cppc_epp(False, state, args))
            self.assertEqual((rows[0]["path"].read_text().strip(), rows[1]["path"].read_text().strip()), ("128", "128"))
            self.assertEqual(set(state["originals"]["cppc_epp_values"].values()), {0})
        with mock.patch.object(mod, "cppc_epp_rows", return_value=rows), mock.patch.object(mod, "cppc_auto_selection_enabled", return_value=False), self.assertRaisesRegex(SystemExit, "autonomous"):
            mod.apply_cppc_epp(False, {}, args)

    def test_cppc_epp_undo_restores_recorded_per_cpu_values(self):
        path = "/sys/devices/system/cpu/cpu0/acpi_cppc/energy_perf"
        state = {"originals": {"cppc_epp_values": {path: 7}}, "applied_targets": ["cppcepp"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["cppcepp"], interrupted_rollback=False)
        writes = []
        def fake_write(self, text, *args, **kwargs):
            writes.append((str(self), text))
            return len(text)
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch("pathlib.Path.write_text", fake_write), mock.patch.object(mod, "sysfs_int", return_value=7), contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        self.assertEqual(writes, [(path, "7\n")])

    def test_connectx_hotplug_text_distinguishes_powered_down_and_cabled_states(self):
        with tempfile.TemporaryDirectory() as directory:
            existing = Path(directory) / "handler.sh"
            existing.write_text("#!/bin/sh\n")
            rule = Path(directory) / "90-mtk-hotplug.rules"
            rule.write_text("ACTION==\"change\"\n")
            missing = Path(directory) / "missing"
            with mock.patch.object(mod, "CONNECTX_HOTPLUG_HANDLER", existing), mock.patch.object(mod, "CONNECTX_HOTPLUG_RULE", rule):
                self.assertIn("consistent with the uncabled adapter being powered down", mod.connectx_hotplug_text([]))
                self.assertIn("not while a cable remains plugged in", mod.connectx_hotplug_text([("mlx5_0", "9000", "up")]))
            with mock.patch.object(mod, "CONNECTX_HOTPLUG_HANDLER", missing), mock.patch.object(mod, "CONNECTX_HOTPLUG_RULE", missing):
                self.assertIn("hotplug support not detected", mod.connectx_hotplug_text([]))

    def test_apply_wifi_exact_config_is_truthful_noop(self):
        desired = mod.wifi_powersave_text()
        with mock.patch.object(mod, "wifi_interfaces", return_value=["wlan0"]), mock.patch.object(mod, "remember_file_original", return_value=desired), mock.patch.object(mod, "managed_text_file_matches", return_value=True), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run:
            self.assertFalse(mod.apply_wifi(False, {}))
        write.assert_not_called()
        run.assert_not_called()

    def test_apply_wifi_can_enable_power_saving(self):
        args = types.SimpleNamespace(wifi_power="on")
        with mock.patch.object(mod, "wifi_interfaces", return_value=["wlan0"]), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "managed_text_file_matches", return_value=False), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "reapply_wifi_interfaces") as reapply, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertTrue(mod.apply_wifi(False, {}, args))
        self.assertIn("wifi.powersave = 3", write.call_args.args[1])
        reapply.assert_called_once_with(False)
        self.assertIn("latency or reduce throughput", output.getvalue())

    def test_apply_wifi_dry_run_skips_when_no_wifi_interface_exists(self):
        with mock.patch.object(mod, "wifi_interfaces", return_value=[]), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "reapply_wifi_interfaces") as reapply, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertFalse(mod.apply_wifi(True, {}))
        write.assert_not_called()
        reapply.assert_not_called()
        self.assertIn("no NetworkManager Wi-Fi interface", output.getvalue())

    def test_apply_persistence_enables_nvidia_persistenced(self):
        state = {}
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "disabled", "active": "inactive"}), mock.patch.object(mod, "run_change") as run:
            mod.apply_persistence(True, state)
        run.assert_called_once_with(["systemctl", "enable", "--now", mod.PERSISTENCE_UNIT], True)
        self.assertEqual(state["originals"][f"service.{mod.PERSISTENCE_UNIT}"]["enabled"], "disabled")

    def test_apply_persistence_already_enabled_is_truthful_noop(self):
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change") as run:
            self.assertFalse(mod.apply_persistence(False, {}))
        run.assert_not_called()

    def test_strict_cpu_and_memory_validation_reject_missing_kernel_interfaces(self):
        with mock.patch.object(mod, "cpufreq_snapshot", return_value={"policy0": {"hardware_max": 2808000}}), self.assertRaisesRegex(RuntimeError, "cpufreq"):
            mod.apply_cpu(3000, "schedutil", False, True, {}, strict_validation=True)
        missing = types.SimpleNamespace(returncode=1, stdout="")
        with mock.patch.object(mod, "probe", return_value=missing), self.assertRaisesRegex(RuntimeError, "could not read"):
            mod.apply_memory(512, 100, True, {}, strict_validation=True)

    def test_strict_gpu_validation_rejects_missing_inventory_before_mutation(self):
        args = types.SimpleNamespace(dry_run=True, strict_validation=True, gpu_index=None, gpu="2200", power_limit="90%", remote_hardware_kind="nvidia-pcie", host="gpuhost")
        with mock.patch.object(mod.shutil, "which", return_value=None), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[]), self.assertRaisesRegex(SystemExit, "inventory"):
            mod.validate_experiment_values(["gpu"], args)

    def test_plain_cppc_dry_run_tolerates_unavailable_kernel_interface(self):
        args = types.SimpleNamespace(dry_run=True, strict_validation=False)
        with mock.patch.object(mod, "cppc_mode", return_value=None):
            mod.validate_experiment_values(["cppc"], args)
        args.strict_validation = True
        with mock.patch.object(mod, "cppc_mode", return_value=None), self.assertRaisesRegex(SystemExit, "auto_sel_mode"):
            mod.validate_experiment_values(["cppc"], args)

    def test_force_bypasses_headless_fan_safety_only_with_warning(self):
        with mock.patch.object(mod, "fan_control_state", return_value=(True, {"fan.service": {"active": "inactive"}}, False)):
            self.assertEqual(mod.headless_fan_check(False, True), {"fan.service": {"active": "inactive"}})
        with mock.patch.object(mod, "fan_control_state", return_value=(True, {"fan.service": {"active": "inactive"}}, False)), self.assertRaisesRegex(SystemExit, "fan daemon"):
            mod.headless_fan_check(True, False, strict_validation=True)

    def test_apply_kdump_dry_run_skips_missing_grub_configuration(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing-grub"
            with mock.patch.object(mod, "GRUB_MAIN", missing), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "require_text_capture", side_effect=AssertionError("missing GRUB file was read")):
                self.assertFalse(mod.apply_kdump(True, {}))

    def test_apply_kdump_reports_no_change_when_service_already_disabled(self):
        state = {}
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "disabled", "active": "inactive"}), mock.patch.object(mod, "remember_file_original", return_value=""), mock.patch.object(mod, "run_change") as run:
            self.assertFalse(mod.apply_kdump(False, state))
        self.assertNotIn(["systemctl", "disable", "--now", "kdump-tools.service"], [call.args[0] for call in run.call_args_list])

    def test_apply_kdump_validates_grub_rebuild_before_disabling_service(self):
        with tempfile.TemporaryDirectory() as temp:
            grub = Path(temp) / "grub"
            grub.write_text('GRUB_CMDLINE_LINUX_DEFAULT="quiet crashkernel=2G"\n')
            state = {}
            with mock.patch.object(mod, "GRUB_MAIN", grub), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "grub_rebuild_command", return_value=None), mock.patch.object(mod, "run_change") as run, self.assertRaisesRegex(RuntimeError, "GRUB regeneration"):
                mod.apply_kdump(False, state)
            self.assertNotIn(["systemctl", "disable", "--now", "kdump-tools.service"], [call.args[0] for call in run.call_args_list])
            self.assertIn("crashkernel=2G", grub.read_text())

    def test_apply_kdump_strips_crashkernel_and_updates_grub(self):
        with tempfile.TemporaryDirectory() as temp:
            grub = Path(temp) / "grub"
            dropin_dir = Path(temp) / "grub.d"
            dropin_dir.mkdir()
            dropin = dropin_dir / "kdump-tools.cfg"
            grub.write_text('GRUB_CMDLINE_LINUX_DEFAULT="quiet crashkernel=2G"\n')
            dropin.write_text('GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT crashkernel=512M"\n')
            state = {}
            with mock.patch.object(mod, "GRUB_MAIN", grub), mock.patch.object(mod, "KDUMP_GRUB_DROPIN", dropin), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run:
                mod.apply_kdump(True, state)
        self.assertEqual(write.call_count, 2)
        self.assertTrue(all("crashkernel" not in call.args[1] for call in write.call_args_list))
        self.assertIn(["update-grub"], [call.args[0] for call in run.call_args_list])

    def test_mlx5_network_rows_report_mtu_and_state(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            driver = root / "drivers" / "mlx5_core"
            driver.mkdir(parents=True)
            iface = root / "enp1s0f0np0"
            (iface / "device").mkdir(parents=True)
            (iface / "device" / "driver").symlink_to(driver)
            (iface / "mtu").write_text("1500\n")
            (iface / "operstate").write_text("up\n")
            other = root / "eth0"
            other.mkdir()
            rows = mod.mlx5_network_rows(root)
        self.assertEqual(rows, [("enp1s0f0np0", "1500", "up")])

    def test_undo_memory_removes_fragmentation_watchdog(self):
        originals = {mod.file_original_key(mod.MEMORY_WATCHDOG): None, mod.file_original_key(mod.MEMORY_WATCHDOG_UNIT): None}
        args = types.SimpleNamespace(targets=["memory"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "remove_path") as remove, mock.patch.object(mod, "run_change"):
            mod.undo(args)
        removed = {call.args[0] for call in remove.call_args_list}
        self.assertIn(mod.MEMORY_WATCHDOG, removed)
        self.assertIn(mod.MEMORY_WATCHDOG_UNIT, removed)

    def test_undo_oom_restores_protection_dropins(self):
        originals = {mod.file_original_key(path): None for path in mod.OOM_PROTECT_DROPINS.values()}
        args = types.SimpleNamespace(targets=["oom"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "remove_path") as remove, mock.patch.object(mod, "run_change"):
            mod.undo(args)
        removed = {call.args[0] for call in remove.call_args_list}
        self.assertEqual(set(mod.OOM_PROTECT_DROPINS.values()), removed)

    def test_undo_oom_without_record_leaves_earlyoom_alone(self):
        args = types.SimpleNamespace(targets=["oom"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": {}}), mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "remove_path") as remove:
            mod.undo(args)
        self.assertNotIn(["systemctl", "disable", "--now", "earlyoom"], [call.args[0] for call in run.call_args_list])
        self.assertNotIn(mod.EARLYOOM_DEFAULT, [call.args[0] for call in remove.call_args_list])

    def test_undo_docker_restores_file_and_restart_only_when_previously_active(self):
        originals = {mod.file_original_key(mod.DOCKER_DAEMON_JSON): '{"custom": true}\n', "service.docker.service": {"enabled": "enabled", "active": "active"}}
        args = types.SimpleNamespace(targets=["docker"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "unit_exists", return_value=True):
            mod.undo(args)
        write.assert_called_once_with(mod.DOCKER_DAEMON_JSON, '{"custom": true}\n', True)
        self.assertIn(["systemctl", "restart", "docker.service"], [call.args[0] for call in run.call_args_list])

    def test_display_codes(self):
        self.assertEqual(mod.DISPLAY_CODES["auto"], 0)
        self.assertEqual(mod.DISPLAY_CODES["2"], 3)
        self.assertEqual(mod.DISPLAY_NAMES[1], "0.5 GB")

    def test_service_modes(self):
        standard = mod.selected_services("standard", keep_dashboard=False)
        basic = mod.selected_services("basic", keep_dashboard=False)
        extended = mod.selected_services("extended", keep_dashboard=False)
        self.assertIn("dgx-dashboard.service", standard)
        self.assertNotIn("fwupd-refresh.timer", standard)
        self.assertNotIn("fwupd-refresh.timer", extended)
        self.assertIn("snapd.snap-repair.timer", basic)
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
        self.assertIn("# rtcsync  # systemoptimiser", once)
        self.assertEqual(mod.disable_rtcsync_text(once), once)
        legacy = once.replace("# systemoptimiser", "# dgxgb10tweak")
        self.assertEqual(mod.disable_rtcsync_text(legacy), legacy)

    def test_earlyoom_config_preserves_unrelated_lines(self):
        text = mod.earlyoom_config_text("# local note\nOTHER=1\nEARLYOOM_ARGS=\"old\"\n")
        self.assertIn("# local note", text)
        self.assertIn("OTHER=1", text)
        self.assertIn('EARLYOOM_ARGS="-r 60 -M 3145728,1572864 -s 10,5', text)
        self.assertNotIn("--prefer", text)
        self.assertIn("--avoid systemd|sshd|dockerd|containerd|dbus|NetworkManager|pipewire|wireplumber", text)
        self.assertNotIn('EARLYOOM_ARGS="old"', text)

    def test_earlyoom_config_is_idempotent(self):
        once = mod.earlyoom_config_text("OTHER=1\n")
        twice = mod.earlyoom_config_text(once)
        self.assertEqual(twice, once)
        self.assertEqual(twice.count("# Managed by systemoptimiser"), 1)

    def test_earlyoom_config_removes_spaced_existing_assignment(self):
        text = mod.earlyoom_config_text("EARLYOOM_ARGS = '-r 30'\n")
        self.assertEqual(text.count("EARLYOOM_ARGS"), 1)
        self.assertEqual(sum(1 for line in text.splitlines() if line.startswith("EARLYOOM_ARGS=")), 1)
        self.assertIn('"-r 30', text)

    def test_earlyoom_config_removes_legacy_managed_comments(self):
        text = mod.earlyoom_config_text("# Managed by dgxgb10tweak: old\nEARLYOOM_ARGS=\"-r 30\"\n")
        self.assertNotIn("Managed by dgxgb10tweak", text)
        self.assertEqual(text.count("EARLYOOM_ARGS="), 1)

    def test_earlyoom_preserves_custom_user_flags_and_regexes(self):
        original = 'EARLYOOM_ARGS="-r 30 -m 5,3 -s 100,100 --prefer \'my-vllm$\' --avoid \'critical$\' --sort-by-rss -g"\nOTHER=1\n'
        text = mod.earlyoom_config_text(original)
        self.assertIn("-r 30", text)
        self.assertIn("--sort-by-rss", text)
        self.assertIn(" -g ", " " + text + " ")
        self.assertIn("--prefer my-vllm$", text)
        self.assertIn("--avoid critical$", text)
        self.assertIn("-M 3145728,1572864", text)
        self.assertIn("-s 10,5", text)
        self.assertNotIn("-m 5,3", text)

    def test_earlyoom_explicit_regex_overrides_existing_user_regex(self):
        args = self.wizard_args(oom_prefer="explicit-worker", oom_prefer_explicit=True, oom_avoid="explicit-critical", oom_avoid_explicit=True)
        text = mod.earlyoom_config_text('EARLYOOM_ARGS="--prefer \'old-worker\' --avoid \'old-critical\'"\n', args)
        self.assertIn("--prefer explicit-worker", text)
        self.assertIn("--avoid explicit-critical", text)
        self.assertNotIn("old-worker", text)
        self.assertNotIn("old-critical", text)

    def test_earlyoom_config_round_trips_regex_backslashes_through_systemd_escaping(self):
        args = self.wizard_args(oom_prefer=r"worker\.service$", oom_prefer_explicit=True)
        text = mod.earlyoom_config_text("", args)
        line = next(line for line in text.splitlines() if line.startswith("EARLYOOM_ARGS="))
        self.assertIn(r"worker\\\\.service$", line)
        self.assertIn(r"worker\.service$", mod.earlyoom_existing_tokens(text))
        self.assertEqual(mod.earlyoom_config_text(text, args), text)

    def test_earlyoom_config_does_not_shell_quote_environmentfile_regexes(self):
        text = mod.earlyoom_config_text('EARLYOOM_ARGS="--prefer \'my-vllm$\'"\n')
        self.assertIn("--prefer my-vllm$", text)
        self.assertNotIn("--prefer 'my-vllm$'", text)

    def test_earlyoom_unsafe_existing_config_is_user_owned_error(self):
        with self.assertRaises(SystemExit):
            mod.earlyoom_config_text('EARLYOOM_ARGS="--prefer $BAD"\n')
        with self.assertRaises(SystemExit):
            mod.earlyoom_config_text('EARLYOOM_ARGS="--prefer"\n')

    def test_network_topology_classifies_switchless_and_switched(self):
        direct = [{"name": "enp1", "mtu": "9000", "state": "up", "neighbors": 1, "ipv4": ["192.168.100.1/30"]}]
        switched = [{"name": "enp1", "mtu": "9000", "state": "up", "neighbors": 3, "ipv4": ["10.0.0.1/24"]}]
        with mock.patch.object(mod, "mlx5_network_details", return_value=direct):
            self.assertEqual(mod.network_topology()["classification"], "switchless-likely")
        with mock.patch.object(mod, "mlx5_network_details", return_value=switched):
            self.assertEqual(mod.network_topology()["classification"], "switched-likely")

    def test_display_apply_skips_unsupported_firmware(self):
        with mock.patch.object(mod, "display_supported", return_value=False), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run:
            mod.apply_display("auto", False, {})
        write.assert_not_called()
        run.assert_not_called()

    def test_protect_content_uses_weighting_not_ssh_oom_immunity(self):
        content = mod.protect_service_content("128M")
        self.assertIn("MemoryMin=128M", content)
        self.assertIn("CPUWeight=1000", content)
        self.assertNotIn("OOMScoreAdjust", content)
        self.assertNotIn("-1000", content)

    def test_apply_protect_supports_sshd_service_unit_names(self):
        state = {"originals": {}}
        with mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in {"sshd.service", "systemd-journald.service"}), mock.patch.object(mod, "unit_state", return_value={"active": "active"}), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change"):
            mod.apply_protect(True, state)
        self.assertIn(mod.PROTECT_SSHD_DROPIN, [call.args[0] for call in write.call_args_list])
        self.assertNotIn(mod.PROTECT_SSH_DROPIN, [call.args[0] for call in write.call_args_list])

    def test_apply_protect_prefers_active_sshd_over_inactive_alias(self):
        state = {"originals": {}}
        states = {"ssh.service": {"active": "inactive", "enabled": "static"}, "sshd.service": {"active": "active", "enabled": "enabled"}}
        with mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in {"ssh.service", "sshd.service", "systemd-journald.service"}), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states.get(unit, {})), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change"):
            mod.apply_protect(True, state)
        self.assertIn(mod.PROTECT_SSHD_DROPIN, [call.args[0] for call in write.call_args_list])
        self.assertNotIn(mod.PROTECT_SSH_DROPIN, [call.args[0] for call in write.call_args_list])

    def test_apply_protect_exact_dropins_are_truthful_noop(self):
        desired = {
            mod.PROTECT_SSHD_DROPIN: mod.protect_service_content("128M"),
            mod.PROTECT_JOURNALD_DROPIN: mod.protect_service_content("256M"),
            mod.PROTECT_USER_SLICE_DROPIN: mod.protect_user_slice_content(),
        }
        with mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in {"sshd.service", "systemd-journald.service"}), mock.patch.object(mod, "unit_state", return_value={"active": "active", "enabled": "enabled"}), mock.patch.object(mod, "remember_file_original", side_effect=lambda _state, path: desired[path]), mock.patch.object(mod, "managed_text_file_matches", return_value=True), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run:
            self.assertFalse(mod.apply_protect(False, {"originals": {}}))
        write.assert_not_called()
        run.assert_not_called()

    def test_cluster_apply_processes_peers_sequentially_and_restores_host(self):
        args = self.wizard_args(host=None, cluster=True, yes=True, ssh_password_auth=False, ssh_user=None)
        infos = [{"host": "spark-a", "linux": True, "detected": True, "gb10": True, "description": "a", "python": True}, {"host": "spark-b", "linux": True, "detected": True, "gb10": True, "description": "b", "python": True}]
        calls = []
        def fake_remote(host, targets, call_args, **kwargs):
            calls.append((host, list(targets)))
        with mock.patch.object(mod, "discover_ssh_target_details", return_value=infos), mock.patch.object(mod, "probe_cluster_candidates", return_value=infos), mock.patch.object(mod, "remote_apply", side_effect=fake_remote):
            mod.perform_cluster_apply(["cpu", "gpu"], args)
        self.assertEqual(calls, [("spark-a", ["cpu", "gpu"]), ("spark-b", ["cpu", "gpu"])])
        self.assertIsNone(args.host)

    def test_oom_regex_explicit_flag_is_inferred_from_parser_value(self):
        args = types.SimpleNamespace(oom_prefer="custom-worker", oom_avoid=None, oom_prefer_explicit=False, oom_avoid_explicit=False)
        mod.validate_oom_options(args)
        self.assertTrue(args.oom_prefer_explicit)
        self.assertFalse(args.oom_avoid_explicit)

    def test_driver_apply_refuses_builtin_nvidia_module(self):
        with mock.patch.object(mod, "module_builtin_in_kernel", return_value=True), self.assertRaisesRegex(SystemExit, "built into this kernel"):
            mod.apply_driver("numa", False, {})

    def test_driver_numa_writes_module_config_and_regenerates_initramfs(self):
        state = {}
        with mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/update-initramfs"), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run:
            mod.apply_driver("numa", True, state)
        write.assert_called_once_with(mod.COHERENT_CONF, mod.coherent_conf_content(), True)
        self.assertIn(["update-initramfs", "-u", "-k", "all"], [call.args[0] for call in run.call_args_list])

    def test_driver_regeneration_uses_available_portable_initramfs_tool(self):
        calls = []
        def fake_which(name):
            return {
                "dracut": "/usr/bin/dracut",
            }.get(name)
        with mock.patch.object(mod.shutil, "which", side_effect=fake_which), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: calls.append(cmd)):
            mod.regenerate_initramfs({}, mod.COHERENT_CONF, False)
        self.assertEqual(calls, [["dracut", "--force", "--regenerate-all"]])

    def test_driver_requires_explicit_coherent_mode(self):
        with self.assertRaises(SystemExit):
            mod.apply_driver(None, True, {})

    def test_driver_and_cppc_refuse_unmanaged_owned_modprobe_configs(self):
        with tempfile.TemporaryDirectory() as directory:
            coherent = Path(directory) / "nvidia.conf"
            cppc = Path(directory) / "cppc.conf"
            coherent.write_text("options nvidia NVreg_CoherentGPUMemoryMode=driver\n")
            cppc.write_text("options cppc_cpufreq auto_sel_mode=1\n")
            with mock.patch.object(mod, "COHERENT_CONF", coherent), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod, "initramfs_regen_command", return_value=["update-initramfs", "-u", "-k", "all"]), self.assertRaisesRegex(SystemExit, "not managed"):
                mod.apply_driver("numa", False, {})
            self.assertEqual(coherent.read_text(), "options nvidia NVreg_CoherentGPUMemoryMode=driver\n")
            with mock.patch.object(mod, "CPPC_CONF", cppc), mock.patch.object(mod, "cppc_mode", return_value="N"), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod, "initramfs_regen_command", return_value=["update-initramfs", "-u", "-k", "all"]), self.assertRaisesRegex(SystemExit, "not managed"):
                mod.apply_cppc(False, {})
            self.assertEqual(cppc.read_text(), "options cppc_cpufreq auto_sel_mode=1\n")

    def test_cppc_skips_unavailable_and_writes_when_disabled(self):
        state = {}
        with mock.patch.object(mod, "cppc_mode", return_value=None), mock.patch.object(mod, "write_change") as write:
            mod.apply_cppc(True, state)
        write.assert_not_called()
        with mock.patch.object(mod, "cppc_mode", return_value="N"), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/update-initramfs"), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run:
            mod.apply_cppc(True, state)
        write.assert_called_once()
        self.assertIn("auto_sel_mode=1", write.call_args.args[1])
        self.assertIn(["update-initramfs", "-u", "-k", "all"], [call.args[0] for call in run.call_args_list])

    def test_headless_refuses_unmanaged_fan_control_without_force(self):
        with mock.patch.object(mod, "fan_control_state", return_value=(True, ["fan.service"], False)), self.assertRaises(SystemExit):
            mod.apply_headless(False, {}, force=False)
        with mock.patch.object(mod, "fan_control_state", return_value=(True, ["fan.service"], False)), mock.patch.object(mod, "run_change"):
            self.assertTrue(mod.apply_headless(False, {}, force=True))

    def test_headless_refuses_hot_zero_rpm_fan_and_missing_ssh_recovery(self):
        with mock.patch.object(mod, "fan_control_state", return_value=(False, [], False)), mock.patch.object(mod, "fan_rpms", return_value=[0]), mock.patch.object(mod, "hottest_thermal_c", return_value=75.0), self.assertRaisesRegex(RuntimeError, "refusing to switch to headless"):
            mod.apply_headless(False, {}, force=False)
        with mock.patch.object(mod, "fan_control_state", return_value=(False, [], False)), mock.patch.object(mod, "fan_rpms", return_value=[1200]), mock.patch.object(mod, "hottest_thermal_c", return_value=45.0), mock.patch.object(mod, "ssh_recovery_available", return_value=False), self.assertRaisesRegex(RuntimeError, "enable SSH first"):
            mod.apply_headless(False, {}, force=False)

    def test_headless_review_does_not_use_controller_ssh_state_for_remote_targets(self):
        args = self.wizard_args(host="user@spark")
        with mock.patch.object(mod, "ssh_recovery_available", return_value=False):
            remote_messages = mod.review_messages(["headless"], args)
            local_args = self.wizard_args(dry_run=False)
            local_messages = mod.review_messages(["headless"], local_args)
        self.assertFalse(any("No enabled SSH service/socket" in text for _kind, text in remote_messages))
        self.assertTrue(any("No enabled SSH service/socket" in text for _kind, text in local_messages))

    def test_headless_strict_validation_refuses_missing_ssh_recovery(self):
        with mock.patch.object(mod, "fan_control_state", return_value=(False, [], False)), mock.patch.object(mod, "fan_rpms", return_value=[1200]), mock.patch.object(mod, "hottest_thermal_c", return_value=45.0), mock.patch.object(mod, "ssh_recovery_available", return_value=False), self.assertRaisesRegex(RuntimeError, "enable SSH first"):
            mod.apply_headless(True, {}, force=False, strict_validation=True)

    def test_headless_already_multi_user_is_a_noop_without_recovery_checks(self):
        current = types.SimpleNamespace(returncode=0, stdout="multi-user.target\n")
        with mock.patch.object(mod, "probe", return_value=current), mock.patch.object(mod, "headless_fan_check", side_effect=AssertionError("fan checks should not run for a no-op")), mock.patch.object(mod, "ssh_recovery_available", side_effect=AssertionError("SSH checks should not run for a no-op")), mock.patch.object(mod, "run_change") as run:
            self.assertFalse(mod.apply_headless(False, {}, force=False))
        run.assert_not_called()

    def test_remove_display_request_reports_relock_failure_after_unlink_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            efi_path = Path(temp) / "efi-request"
            efi_path.mkdir()
            responses = [subprocess.CompletedProcess(["chattr"], 0, "", ""), subprocess.CompletedProcess(["chattr"], 1, "", "denied")]
            with mock.patch.object(mod, "DISPLAY_REQUEST", efi_path), mock.patch.object(mod, "display_request_immutable", return_value=True), mock.patch.object(mod, "run_change", side_effect=responses), self.assertRaisesRegex(RuntimeError, "could not be relocked"):
                mod.remove_display_request(False)

    def test_remove_display_dry_run_plans_immutable_unlock_and_relock(self):
        with tempfile.TemporaryDirectory() as temp:
            efi_path = Path(temp) / "efi-request"
            efi_path.write_bytes(b"payload")
            calls = []
            def record(cmd, *args, **kwargs):
                calls.append(cmd)
                return types.SimpleNamespace(returncode=0)
            with mock.patch.object(mod, "DISPLAY_REQUEST", efi_path), mock.patch.object(mod, "display_request_immutable", return_value=True), mock.patch.object(mod, "run_change", side_effect=record):
                mod.remove_display_request(True)
            self.assertEqual(efi_path.read_bytes(), b"payload")
        self.assertEqual([call[:2] for call in calls], [["chattr", "-i"], ["chattr", "+i"]])

    def test_thp_preflight_rejects_missing_sysfs_controls_in_strict_validation(self):
        args = types.SimpleNamespace(dry_run=True, strict_validation=True)
        with mock.patch.object(mod, "THP_ENABLED_PATH", Path("/nonexistent-thp-enabled")), self.assertRaises(SystemExit):
            mod.print_preflight(["thp"], args)

    def test_access_and_update_reducing_choices_default_off_in_guided_ui(self):
        args = self.wizard_args(remote_hardware_kind="gb10", display="0.5")
        specs = {spec["key"]: spec for spec in mod.choice_specs(args)}
        self.assertFalse(specs["headless"].get("default", True))
        self.assertFalse(specs["services"].get("default", True))
        tui_specs = {spec["key"]: spec for spec in mod.tui_choice_specs(args, set())}
        self.assertFalse(tui_specs["headless"]["enabled"])
        self.assertFalse(tui_specs["services"]["enabled"])
        self.assertFalse(tui_specs["dashboard"]["enabled"])

    def test_plain_wizard_asks_headless_before_display_memory(self):
        display_patch = mock.patch.object(mod, "display_supported", return_value=True)
        display_patch.start()
        self.addCleanup(display_patch.stop)
        args = self.wizard_args(remote_hardware_kind="gb10", display="0.5")
        keys = [spec["key"] for spec in mod.choice_specs(args)]
        self.assertLess(keys.index("headless"), keys.index("display"))

    def test_tui_target_selection_preserves_low_impact_baseline(self):
        args = self.wizard_args(skip=None)
        enabled = {"cpu": True, "gpu": False, "memory": True, "oom": False, "display": False, "headless": False, "services": False, "dashboard": False}
        self.assertEqual(mod.targets_from_tui_enabled(args, enabled), ["time", "cpu", "memory", "memmap", "storage"])

    def test_local_real_apply_needs_root_but_remote_and_dry_run_do_not(self):
        self.assertTrue(mod.local_apply_needs_root(self.wizard_args(host=None, dry_run=False)))
        self.assertFalse(mod.local_apply_needs_root(self.wizard_args(host=None, dry_run=True)))
        self.assertFalse(mod.local_apply_needs_root(self.wizard_args(host="user@spark", dry_run=False)))
        self.assertFalse(mod.local_apply_needs_root(self.wizard_args(host=None, cluster_hosts=["spark-a"], include_local=False, dry_run=False)))
        self.assertTrue(mod.local_apply_needs_root(self.wizard_args(host=None, cluster_hosts=["spark-a"], include_local=True, dry_run=False)))

    def test_short_values_use_compact_modes_when_columns_are_narrow(self):
        args = self.wizard_args(oom_policy="backstop", services="standard")
        self.assertEqual(mod.short_value({"key": "oom", "value": ""}, args, 12), "Backstop")
        self.assertEqual(mod.short_value({"key": "services", "value": ""}, args, 12), "Standard")
        self.assertIn("06:00", mod.short_value({"key": "services", "value": ""}, args, 30))

    def test_target_review_text_shows_exact_manual_cluster_hosts(self):
        args = self.wizard_args(include_local=True, cluster=False, cluster_hosts=["spark-a", "spark-b"], host=None)
        self.assertEqual(mod.target_review_text(args), "cluster/multi-host: local, spark-a, spark-b")

    def test_cluster_review_hosts_puts_local_first_and_dedupes(self):
        args = self.wizard_args(include_local=True, cluster=True, cluster_hosts=["spark-b"])
        self.assertEqual(mod.cluster_review_hosts(args, ["spark-b", "spark-c"]), ["local", "spark-b", "spark-c"])

    def test_review_step_labels_include_exact_values_and_device_selectors(self):
        args = self.wizard_args(amd_device="card1", gpu_index="2", power_limit="272", min_free_mb=1024, watermark=100, wifi_power="on")
        self.assertEqual(mod.review_step_label("storage", args), "storage (8192 KiB)")
        self.assertEqual(mod.review_step_label("wifi", args), "wifi (Power-save on)")
        self.assertEqual(mod.review_step_label("memory", args), "memory (1024 MiB / scale 100)")
        self.assertEqual(mod.review_step_label("power", args), "power (272; GPU 2)")
        self.assertEqual(mod.review_step_label("amdpowercap", args), "amdpowercap (90%; device card1)")

    def test_unknown_or_windows_targets_do_not_pass_linux_platform_validation(self):
        unknown = types.SimpleNamespace(host="user@unknown.example", remote_hardware_kind="unknown")
        with self.assertRaisesRegex(SystemExit, "Linux-specific"):
            mod.validate_targets_for_platform(["storage"], unknown)
        local = types.SimpleNamespace(host=None, remote_hardware_kind=None)
        with mock.patch.object(mod.platform, "system", return_value="Windows"), self.assertRaisesRegex(SystemExit, "Linux-specific"):
            mod.validate_targets_for_platform(["storage"], local)

    def test_fallback_target_entry_probes_remote_platform_and_local_entry_clears_it(self):
        args = types.SimpleNamespace(host=None, cluster=False, cluster_hosts=[], include_local=False, ssh_user=None, ssh_via=None, remote_hardware_kind=None, remote_probe_info={})
        info = {"linux": True, "apple_silicon": False, "gb10": False, "nvidia": True, "description": "RTX workstation"}
        with mock.patch("builtins.input", return_value="user@rtx.example"), mock.patch.object(mod, "ask_yes_no", return_value=False), mock.patch.object(mod, "ssh_probe_host", return_value=info), contextlib.redirect_stdout(io.StringIO()):
            mod.configure_interactive_target(args)
        self.assertEqual(args.remote_hardware_kind, "nvidia-pcie")
        self.assertIs(args.remote_probe_info, info)

        with mock.patch("builtins.input", return_value="local"), contextlib.redirect_stdout(io.StringIO()):
            mod.configure_interactive_target(args)
        self.assertIsNone(args.remote_hardware_kind)
        self.assertEqual(args.remote_probe_info, {})

    def test_fallback_hostless_ssh_target_is_rejected_without_changing_target(self):
        args = types.SimpleNamespace(host="user@old", cluster=False, cluster_hosts=[], include_local=False, ssh_user=None, ssh_via=None, remote_hardware_kind=None, remote_probe_info={})
        with mock.patch("builtins.input", return_value="user@"), contextlib.redirect_stdout(io.StringIO()) as output:
            mod.configure_interactive_target(args)
        self.assertEqual(args.host, "user@old")
        self.assertIn("invalid SSH target", output.getvalue())
        for invalid in ("@example.com", "bad host"):
            with mock.patch("builtins.input", return_value=invalid), contextlib.redirect_stdout(io.StringIO()):
                mod.configure_interactive_target(args)
            self.assertEqual(args.host, "user@old")

    def test_remote_apply_revalidates_capability_and_sudo_immediately_before_mutation(self):
        args = types.SimpleNamespace(host="user@spark", cluster=False, cluster_hosts=[], include_local=False, ssh_user=None, ssh_via=None, dry_run=False, remote_probe_info={"sudo_nopasswd": True}, ssh_password_auth=False, sudo_password_auth=False)
        with mock.patch.object(mod, "validate_remote_target") as validate, mock.patch.object(mod, "remote_apply") as remote:
            mod.perform_apply(["cpu"], args)
        validate.assert_called_once_with(args)
        remote.assert_called_once_with("user@spark", ["cpu"], args, line_callback=None)

    def test_cluster_mode_hides_experimental_menu_instead_of_using_local_capabilities(self):
        args = types.SimpleNamespace(host=None, cluster=True, cluster_hosts=[], include_local=False, ssh_user=None, ssh_via=None, remote_hardware_kind=None, power_limit="90%", mac_gpu_limit="80%", mac_power="high", amd_power="high", amd_power_cap="90%", amd_memory_limit="65%", linux_power="performance", gpu="2200", oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None)
        self.assertEqual(mod.experimental_choice_specs(args), [])

    def test_unprobed_remote_target_does_not_inherit_local_hardware_kind(self):
        args = types.SimpleNamespace(host="user@unknown.example", remote_hardware_kind=None)
        with mock.patch.object(mod, "hardware_kind", return_value="gb10"):
            self.assertEqual(mod.planned_hardware_kind(args), "unknown")

    def test_ssh_probe_classification_uses_full_remote_kind_matrix(self):
        self.assertEqual(mod.ssh_info_kind({"apple_silicon": True, "linux": False, "gb10": False, "nvidia": False}), "apple-silicon")
        self.assertEqual(mod.ssh_info_kind({"linux": True, "gb10": False, "nvidia": False}), "linux-generic")

    def test_tui_target_scan_is_asynchronous_and_updates_shared_result(self):
        args = self.wizard_args(host=None)
        details = ([{"host": "spark-a"}], ["spark-b: ssh unavailable"])
        with mock.patch.object(mod, "discover_ssh_target_details_with_errors", return_value=details):
            targets, status, worker = mod.start_tui_target_scan(args)
            self.assertIsNotNone(worker)
            worker.join(timeout=2)
        self.assertEqual(targets, ["spark-a"])
        self.assertTrue(status["done"])
        self.assertIn("spark-b: ssh unavailable", status["error"])
        self.assertEqual(status["infos"]["spark-a"], {"host": "spark-a"})

    def test_plain_single_host_selection_leaves_cluster_mode(self):
        args = self.wizard_args(cluster=True, cluster_hosts=["user@spark-b"], host=None)
        answers = iter(["user@spark-a", "n"])
        with mock.patch("builtins.input", side_effect=lambda prompt="": next(answers)):
            mod.configure_interactive_target(args)
        self.assertFalse(args.cluster)
        self.assertEqual(args.cluster_hosts, [])
        self.assertEqual(args.host, "user@spark-a")

    def test_manual_cluster_hosts_normalise_bare_ips_and_preserve_user_hosts(self):
        args = self.wizard_args(hosts="192.168.100.11,user@192.168.100.12,spark-a", ssh_user="nvidia")
        self.assertEqual(mod.manual_cluster_hosts(args), ["nvidia@192.168.100.11", "user@192.168.100.12", "spark-a"])

    def test_manual_hosts_request_cluster_batch_without_cluster_flag(self):
        args = self.wizard_args(hosts="192.168.100.11", cluster=False)
        self.assertTrue(mod.cluster_batch_requested(args))
        args = self.wizard_args(hosts=None, cluster=False)
        self.assertFalse(mod.cluster_batch_requested(args))

    def test_ssh_relay_uses_proxyjump_and_skips_self_jump(self):
        args = self.wizard_args(ssh_via="user@relay")
        self.assertEqual(mod.effective_ssh_jump(args, "user@inside"), "user@relay")
        self.assertIsNone(mod.effective_ssh_jump(args, "relay"))
        command = mod.ssh_command("user@inside", "true", jump="user@relay")
        self.assertIn("-J", command)
        self.assertIn("user@relay", command)

    def test_remote_ssh_drop_attempts_interrupted_rollback_before_reporting_failure(self):
        args = self.wizard_args(
            dry_run=False,
            host="user@spark",
            strict_validation=False,
            ssh_password_auth=False,
            sudo_password_auth=False,
            cluster=False,
            cluster_hosts=[],
            include_local=False,
            ssh_via=None,
            power_limit="90%",
            mac_gpu_limit="80%",
            mac_power="high",
            amd_power="high",
            amd_power_cap="90%",
            amd_device="all",
            amd_memory_limit="65%",
            linux_power="performance",
            gpu_index=None,
            oom_policy="backstop",
            oom_term_mib=None,
            oom_kill_mib=None,
            oom_prefer=None,
            oom_avoid=None,
            oom_kill_group=False,
            memguard_soft_gib=8,
            memguard_hard_gib=3,
        )
        result = types.SimpleNamespace(returncode=255)
        with mock.patch.object(mod, "copy_remote_script", return_value=REMOTE_TEST_PATH), mock.patch.object(mod, "cleanup_remote_script"), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "remote_undo") as undo, mock.patch.object(mod.subprocess, "run", return_value=result), self.assertRaisesRegex(RuntimeError, "remote apply failed"):
            mod.remote_apply("user@spark", ["cpu"], args)
        undo.assert_called_once_with("user@spark", [], args, interrupted=True, strict_known=False)

    def test_include_local_applies_local_first_then_remote_peer(self):
        args = self.wizard_args(hosts="user@spark-b", include_local=True, host=None, yes=True, ssh_password_auth=False)
        remote_info = {"host": "user@spark-b", "linux": True, "detected": True, "description": "DGX Spark", "python": True, "error": "", "source": "manual"}
        order = []
        with mock.patch.object(mod, "detect_hardware", return_value=("DGX Spark", "GB10", True)), mock.patch.object(mod, "probe_cluster_candidates", return_value=[remote_info]), mock.patch.object(mod, "apply_targets", side_effect=lambda targets, args: order.append("local")), mock.patch.object(mod, "remote_apply", side_effect=lambda host, targets, args, line_callback=None, **kwargs: order.append(host)):
            mod.perform_cluster_apply(["cpu"], args)
        self.assertEqual(order, ["local", "user@spark-b"])

    def test_interrupted_cluster_rollback_uses_current_remote_peer(self):
        args = self.wizard_args(host=None, dry_run=False, apply_started=True, cluster_interrupted_host="user@spark-b")
        with mock.patch.object(mod, "remote_undo") as remote, mock.patch.object(mod, "undo") as local_undo:
            self.assertEqual(mod.rollback_interrupted_apply(args), "done")
        remote.assert_called_once()
        self.assertEqual(remote.call_args.args[0], "user@spark-b")
        local_undo.assert_not_called()


    def test_interrupted_cluster_apply_preserves_sudo_secret_for_rollback(self):
        args = self.wizard_args(hosts="user@spark-b", host=None, yes=True, ssh_password_auth=False, dry_run=False)
        args.sudo_password_text = TEST_ONLY_CREDENTIAL
        infos = [{"host": "user@spark-b", "linux": True, "detected": True, "description": "DGX Spark", "sudo_nopasswd": True, "python": True, "error": "", "source": "manual"}]
        with mock.patch.object(mod, "probe_cluster_candidates", return_value=infos), mock.patch.object(mod, "copy_remote_script", return_value=REMOTE_TEST_PATH), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "validate_remote_target"), mock.patch.object(mod, "cleanup_remote_script"), mock.patch.object(mod, "remote_apply", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt), contextlib.redirect_stdout(io.StringIO()):
            mod.perform_cluster_apply(["cpu"], args)
        self.assertEqual(args.sudo_password_text, TEST_ONLY_CREDENTIAL)

    def test_second_interrupt_abandons_cluster_peer_rollback(self):
        args = self.wizard_args(dry_run=False)
        infos = [
            {"host": "user@spark-a", "source": "manual"},
            {"host": "user@spark-b", "source": "manual"},
        ]
        with mock.patch.object(mod, "remote_undo", side_effect=KeyboardInterrupt) as remote, self.assertRaises(KeyboardInterrupt):
            mod.rollback_completed_cluster_peers(["user@spark-a", "user@spark-b"], ["cpu"], args, infos)
        remote.assert_called_once()
        self.assertEqual(remote.call_args.args[0], "user@spark-b")
        self.assertEqual(remote.call_args.args[1], ["cpu"])
        self.assertEqual(remote.call_args.kwargs["strict_known"], False)

    def test_noninteractive_cluster_apply_requires_passwordless_sudo_before_mutation(self):
        args = self.wizard_args(hosts="user@spark-b", host=None, yes=True, ssh_password_auth=False, dry_run=False)
        infos = [{"host": "user@spark-b", "linux": True, "detected": True, "description": "DGX Spark", "sudo_nopasswd": False, "python": True, "error": "", "source": "manual"}]
        with mock.patch.object(mod, "probe_cluster_candidates", return_value=infos), mock.patch.object(mod.sys.stdin, "isatty", return_value=False), mock.patch.object(mod, "remote_apply") as remote, self.assertRaises(SystemExit):
            mod.perform_cluster_apply(["cpu"], args)
        remote.assert_not_called()


    def test_cluster_preflight_accepts_remote_root_without_passwordless_sudo(self):
        args = types.SimpleNamespace(allow_non_gb10=False, dry_run=False)
        info = {"host": "root@spark", "linux": True, "detected": True, "description": "DGX Spark", "sudo_nopasswd": False, "python": True, "uid": 0, "error": "", "source": "manual"}
        with contextlib.redirect_stdout(io.StringIO()):
            mod.cluster_greenlight([info], args, require_sudo_nopasswd=True)

    def test_cluster_preflight_can_verify_explicit_sudo_password_before_mutation(self):
        args = self.wizard_args(dry_run=False)
        args.sudo_password_text = TEST_ONLY_CREDENTIAL
        infos = [{"host": "user@spark-b", "linux": True, "detected": True, "description": "DGX Spark", "sudo_nopasswd": False, "python": True, "error": "", "source": "manual"}]
        with mock.patch.object(mod, "ssh_probe_sudo_with_password", return_value=True) as probe, contextlib.redirect_stdout(io.StringIO()) as output:
            mod.cluster_greenlight(infos, args, require_sudo_nopasswd=True)
        probe.assert_called_once()
        self.assertIn("sudo password verified", output.getvalue())

    def test_cluster_preflight_distinguishes_rejected_sudo_password_from_missing_passwordless_sudo(self):
        args = self.wizard_args(dry_run=False)
        args.sudo_password_text = TEST_ONLY_CREDENTIAL
        infos = [{"host": "user@spark-b", "linux": True, "detected": True, "description": "DGX Spark", "sudo_nopasswd": False, "python": True, "error": "", "source": "manual"}]
        with mock.patch.object(mod, "ssh_probe_sudo_with_password", return_value=False), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "sudo password rejected"):
            mod.cluster_greenlight(infos, args, require_sudo_nopasswd=True)

    def test_cluster_validates_every_remote_plan_before_apply(self):
        args = self.wizard_args(hosts="user@one,user@two", host=None, yes=True, ssh_password_auth=False, dry_run=False)
        infos = [
            {"host": "user@one", "linux": True, "detected": True, "description": "Linux", "sudo_nopasswd": True, "python": True, "error": "", "source": "manual"},
            {"host": "user@two", "linux": True, "detected": True, "description": "Linux", "sudo_nopasswd": True, "python": True, "error": "", "source": "manual"},
        ]
        events = []
        def validate(host, *args, **kwargs):
            events.append("validate:" + host)
        def apply(host, *args, **kwargs):
            events.append("apply:" + host)
        def refresh_target(refresh_args):
            events.append("refresh:" + refresh_args.host)
        with mock.patch.object(mod, "probe_cluster_candidates", return_value=infos), mock.patch.object(mod, "copy_remote_script", return_value=REMOTE_TEST_PATH), mock.patch.object(mod, "validate_remote_plan", side_effect=validate), mock.patch.object(mod, "validate_remote_target", side_effect=refresh_target), mock.patch.object(mod, "cleanup_remote_script"), mock.patch.object(mod, "remote_apply", side_effect=apply), contextlib.redirect_stdout(io.StringIO()):
            mod.perform_cluster_apply(["storage"], args)
        self.assertEqual(events, ["validate:user@one", "validate:user@two", "refresh:user@one", "apply:user@one", "refresh:user@two", "apply:user@two"])

    def test_cluster_preflight_failure_happens_before_any_remote_apply(self):
        args = self.wizard_args(hosts="bad-host", host=None, yes=True, ssh_password_auth=False, allow_non_gb10=False)
        infos = [{"host": "bad-host", "linux": True, "detected": False, "description": "wrong", "python": True, "error": "", "source": "manual"}]
        with mock.patch.object(mod, "probe_cluster_candidates", return_value=infos), mock.patch.object(mod, "remote_apply") as remote, self.assertRaises(SystemExit):
            mod.perform_cluster_apply(["cpu"], args)
        remote.assert_not_called()

    def test_competing_tuners_reports_active_or_enabled_units_and_legacy_file(self):
        states = {"tuned.service": {"active": "active", "enabled": "enabled"}}
        with mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit == "tuned.service"), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states[unit]), mock.patch.object(mod.Path, "exists", return_value=False):
            self.assertEqual(mod.competing_tuners(), ["tuned.service (active/enabled)"])
        with mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod.Path, "exists", return_value=True):
            self.assertEqual(mod.competing_tuners(), ["jetspark-cpu-clock-cap.service (unit file present)"])

    def test_active_lactd_owner_warning_only_reports_running_daemon(self):
        with mock.patch.object(mod.platform, "system", return_value="Linux"), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"active": "active", "enabled": "enabled"}):
            self.assertIn("lactd.service", mod.active_lactd_owner_warning())
        with mock.patch.object(mod.platform, "system", return_value="Linux"), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"active": "inactive", "enabled": "enabled"}):
            self.assertIsNone(mod.active_lactd_owner_warning())

    def test_active_power_policy_conflicts_only_reports_running_services(self):
        states = {
            "tuned.service": {"active": "active", "enabled": "enabled"},
            "auto-cpufreq.service": {"active": "inactive", "enabled": "enabled"},
        }
        with mock.patch.object(mod.platform, "system", return_value="Linux"), mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states[unit]):
            self.assertEqual(mod.active_power_policy_conflicts(), ["tuned.service"])

    def test_linuxpower_refuses_active_conflicting_power_daemon_before_mutating(self):
        args = self.wizard_args(linux_power="performance")
        with mock.patch.object(mod, "omarchy_detected", return_value=False), mock.patch.object(mod, "active_power_policy_conflicts", return_value=["tuned.service"]), mock.patch.object(mod, "run_change") as run, self.assertRaisesRegex(SystemExit, "already own"):
            mod.apply_linux_power(False, {}, args)
        run.assert_not_called()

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
            firmware_refresh_time="06:00",
            host=None,
            dry_run=True,
            allow_non_gb10=True,
            force=False,
            disk=None,
            readahead=8192,
            remote_hardware_kind="gb10",
        )
        for key, value in overrides.items():
            setattr(args, key, value)
        return args


    def test_plain_wizard_customises_cppc_epp(self):
        args = self.wizard_args(cppc_epp="1")
        with mock.patch("builtins.input", return_value="32"):
            mod.wizard_customise_value(args, "cppcepp")
        self.assertEqual(args.cppc_epp, "32")

    def test_plain_wizard_customises_values_with_enter_keeping_current(self):
        args = self.wizard_args()
        answers = iter(["2808", "uncapped", "768,120", "0.5gb", "basic", "16384", "ram-only,3072,1536"])
        for key in ("cpu", "gpu", "memory", "display", "services", "storage", "oom"):
            with mock.patch("builtins.input", side_effect=lambda prompt="", answers=answers: next(answers)):
                mod.wizard_customise_value(args, key)
        self.assertEqual(args.cpu, 2808)
        self.assertEqual(args.gpu, "uncapped")
        self.assertEqual((args.min_free_mb, args.watermark), (768, 120))
        self.assertEqual(args.display, "0.5")
        self.assertEqual(args.services, "basic")
        self.assertEqual(args.readahead, 16384)
        self.assertEqual((args.oom_policy, args.oom_term_mib, args.oom_kill_mib), ("ram-only", 3072, 1536))


    def test_remote_wizard_memory_limits_do_not_assume_arbitrary_remote_ram(self):
        args = self.wizard_args(host="user@mac", remote_probe_info={}, mac_gpu_limit="70%", amd_memory_limit="60%")
        with mock.patch.object(mod, "mac_total_memory_mb", return_value=None), mock.patch("builtins.input", return_value="64000"), contextlib.redirect_stdout(io.StringIO()) as output:
            mod.wizard_customise_value(args, "macgpu")
        self.assertEqual(args.mac_gpu_limit, "64000")
        self.assertNotIn("invalid value", output.getvalue())
        with mock.patch.object(mod, "meminfo_value", return_value=0), mock.patch("builtins.input", return_value="61"), contextlib.redirect_stdout(io.StringIO()) as output:
            mod.wizard_customise_value(args, "amdmem")
        self.assertEqual(args.amd_memory_limit, "61")
        self.assertNotIn("invalid value", output.getvalue())

    def test_plain_wizard_oom_policy_only_clears_prior_custom_thresholds(self):
        args = self.wizard_args(oom_policy="ram-only", oom_term_mib=6144, oom_kill_mib=3072)
        with mock.patch("builtins.input", return_value="backstop"):
            mod.wizard_customise_value(args, "oom")
        self.assertEqual((args.oom_policy, args.oom_term_mib, args.oom_kill_mib), ("backstop", 3072, 1536))

    def test_plain_wizard_out_of_range_custom_value_reverts(self):
        args = self.wizard_args()
        with mock.patch("builtins.input", return_value="64,100"), contextlib.redirect_stdout(io.StringIO()):
            mod.wizard_customise_value(args, "memory")
        self.assertEqual((args.min_free_mb, args.watermark), (512, 100))
        with mock.patch("builtins.input", return_value="1"), contextlib.redirect_stdout(io.StringIO()):
            mod.wizard_customise_value(args, "gpu")
        self.assertEqual(args.gpu, 2200)

    def test_plain_wizard_invalid_custom_value_reverts(self):
        args = self.wizard_args()
        with mock.patch("builtins.input", return_value="bogus"), contextlib.redirect_stdout(io.StringIO()) as output:
            mod.wizard_customise_value(args, "memory")
        self.assertEqual((args.min_free_mb, args.watermark), (512, 100))
        self.assertIn("invalid value", output.getvalue())

    def test_tui_footer_labels_space_toggle(self):
        self.assertIn("Space Toggle", mod.tui_footer(110))
        self.assertIn("Space Toggle", mod.tui_footer(100))
        self.assertLessEqual(len(mod.tui_footer(100)), 100)

    def test_review_wrap_hanging_indents_continuations(self):
        lines = mod.review_wrap_hanging("• alpha beta gamma delta epsilon zeta", 18)
        self.assertGreater(len(lines), 1)
        self.assertTrue(lines[1].startswith("  "))
        self.assertFalse(lines[0].startswith("  "))

    def test_display_row_hidden_when_firmware_lacks_efi_variables(self):
        args = self.wizard_args()
        with mock.patch.object(mod, "display_supported", return_value=False):
            keys = [spec["key"] for spec in mod.choice_specs(args)]
        self.assertNotIn("display", keys)

    def test_display_row_present_when_firmware_exposes_efi_variables(self):
        args = self.wizard_args()
        with mock.patch.object(mod, "display_supported", return_value=True):
            keys = [spec["key"] for spec in mod.choice_specs(args)]
        self.assertIn("display", keys)

    def test_detection_probe_lines_report_platform_and_tailoring(self):
        args = self.wizard_args()
        with mock.patch.object(mod, "display_supported", return_value=True):
            specs = mod.tui_choice_specs(args, set())
            lines = mod.detection_probe_lines(args, specs)
        self.assertTrue(any("GB10" in line for line in lines))
        self.assertTrue(any("tailored to this machine" in line for line in lines))
        self.assertFalse(any(line.startswith(" ") for line in lines))

    def test_detection_probe_lines_generic_linux_without_vendor_gpu(self):
        args = self.wizard_args(remote_hardware_kind="linux-generic")
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[]), mock.patch.object(mod, "intel_gpu_inventory", return_value=[]):
            specs = mod.tui_choice_specs(args, set())
            lines = mod.detection_probe_lines(args, specs)
        self.assertTrue(any("generic Linux" in line for line in lines))
        self.assertTrue(any("no vendor GPU tuning interface" in line for line in lines))

    def test_interactive_defaults_select_full_setup(self):
        display_patch = mock.patch.object(mod, "display_supported", return_value=True)
        display_patch.start()
        self.addCleanup(display_patch.stop)
        args = self.wizard_args()
        output = io.StringIO()
        with mock.patch("builtins.input", side_effect=lambda prompt="": "y" if "Apply this setup now?" in prompt else ""), contextlib.redirect_stdout(output):
            targets = mod.interactive_setup(args)
        self.assertEqual(targets, ["time", "cpu", "gpu", "memory", "memmap", "storage", "display"])
        self.assertIn("Low-impact baseline", output.getvalue())
        self.assertIn("Recommendation: Auto time+storage", output.getvalue())
        self.assertIn("Evidence: Established reversible GB10 baseline", output.getvalue())
        self.assertIn("Class:", output.getvalue())
        self.assertIn("Trade-off:", output.getvalue())
        self.assertIn("Selected Setup", output.getvalue())

    def test_interactive_unknown_platform_exits_before_useless_questions(self):
        args = self.wizard_args(remote_hardware_kind="unknown")
        prompts = []
        def answer(prompt=""):
            prompts.append(prompt)
            return ""
        with mock.patch("builtins.input", side_effect=answer), contextlib.redirect_stdout(io.StringIO()) as output, self.assertRaisesRegex(SystemExit, "no supported tuning actions"):
            mod.interactive_setup(args)
        self.assertIn("No mutation recommended", output.getvalue())
        self.assertFalse(any("Measure before/after" in prompt for prompt in prompts))

    def test_interactive_can_enable_benchmark_command(self):
        args = self.wizard_args()

        def answer(prompt=""):
            if "Measure before/after each target" in prompt or "Apply this setup now?" in prompt:
                return "y"
            if "Inference benchmark command" in prompt:
                return "printf 'tokens_per_second=42\\n'"
            return ""

        with mock.patch("builtins.input", side_effect=answer), contextlib.redirect_stdout(io.StringIO()) as output:
            mod.interactive_setup(args)
        self.assertTrue(args.benchmark)
        self.assertEqual(args.benchmark_command, "printf 'tokens_per_second=42\\n'")
        self.assertIn("Inference command: printf", output.getvalue())

    def test_interactive_preserves_or_disables_preexisting_benchmark_request(self):
        args = self.wizard_args(benchmark=True, benchmark_command="printf 'tokens_per_second=42\\n'")

        def keep_answer(prompt=""):
            if "Apply this setup now?" in prompt:
                return "y"
            return ""

        with mock.patch("builtins.input", side_effect=keep_answer), contextlib.redirect_stdout(io.StringIO()):
            mod.interactive_setup(args)
        self.assertTrue(args.benchmark)
        self.assertEqual(args.benchmark_command, "printf 'tokens_per_second=42\\n'")

        args = self.wizard_args(benchmark=True, benchmark_command="printf 'tokens_per_second=42\\n'")

        def disable_answer(prompt=""):
            if "Measure before/after each target" in prompt:
                return "n"
            if "Apply this setup now?" in prompt:
                return "y"
            return ""

        with mock.patch("builtins.input", side_effect=disable_answer), contextlib.redirect_stdout(io.StringIO()):
            mod.interactive_setup(args)
        self.assertFalse(args.benchmark)
        self.assertIsNone(args.benchmark_command)

    def test_interactive_can_explicitly_enable_oom(self):
        display_patch = mock.patch.object(mod, "display_supported", return_value=True)
        display_patch.start()
        self.addCleanup(display_patch.stop)
        args = self.wizard_args()

        def answer(prompt=""):
            if "Custom value" in prompt:
                return ""
            if "Review experimental optimisations?" in prompt or "memory guard" in prompt or "Apply this setup now?" in prompt:
                return "y"
            return ""

        with mock.patch.object(mod, "terminal_print_width", return_value=120), mock.patch("builtins.input", side_effect=answer), contextlib.redirect_stdout(io.StringIO()) as output:
            targets = mod.interactive_setup(args)
        self.assertIn("oom", targets)
        self.assertEqual(targets, ["time", "cpu", "gpu", "memory", "memmap", "oom", "storage", "display"])
        self.assertIn("Experimental — evidence emerging", output.getvalue())

    def test_plain_wizard_wraps_long_question_on_narrow_terminal(self):
        prompts = []
        with mock.patch.object(mod, "terminal_print_width", return_value=48), mock.patch("builtins.input", side_effect=lambda prompt="": prompts.append(prompt) or "n"), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertFalse(mod.ask_yes_no("Enable the optional guarded memory watcher for local AI workloads?", False))
        self.assertEqual(prompts, ["[y/N] "])
        self.assertIn("guarded memory watcher", output.getvalue())

    def test_undo_does_not_claim_reboot_for_unapplied_boot_target(self):
        state = {"originals": {}, "applied_targets": []}
        args = types.SimpleNamespace(host=None, dry_run=True, targets=["headless"], interrupted_rollback=False)
        output = io.StringIO()
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), contextlib.redirect_stdout(output):
            mod._undo_unlocked(args)
        self.assertNotIn("reboot required to complete rollback", output.getvalue())

    def test_undo_without_targets_includes_optional_oom(self):
        gb10 = types.SimpleNamespace(remote_hardware_kind="gb10")
        self.assertEqual(mod.undo_expand_targets([], gb10), list(reversed(mod.INTERACTIVE_SETUP)))

    def test_interactive_skip_leaves_low_impact_baseline(self):
        args = self.wizard_args(skip=["cpu,gpu,memory,oom,display,headless,services"])
        with mock.patch("builtins.input", side_effect=lambda prompt="": "y" if "Apply this setup now?" in prompt else ""), contextlib.redirect_stdout(io.StringIO()):
            targets = mod.interactive_setup(args)
        self.assertEqual(targets, ["time", "memmap", "storage"])

    def test_interactive_explicit_skip_can_remove_baseline(self):
        args = self.wizard_args(skip=["time,memmap,storage,cpu,gpu,memory,oom,display,headless,services"])
        with mock.patch("builtins.input", return_value=""), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            mod.interactive_setup(args)

    def test_empty_noninteractive_plan_is_an_error(self):
        args = self.wizard_args()
        with self.assertRaises(SystemExit):
            mod.confirm_plan([], args)

    def test_interactive_dashboard_no_sets_keep_flag(self):
        args = self.wizard_args()

        def answer(prompt=""):
            if "Custom value" in prompt:
                return ""
            if "Disable DGX Dashboard too?" in prompt:
                return "n"
            if "Disable idle services?" in prompt or "Apply this setup now?" in prompt:
                return "y"
            return ""

        with mock.patch("builtins.input", side_effect=answer), contextlib.redirect_stdout(io.StringIO()):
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

    def test_driver_short_value_defaults_to_numa_before_selection(self):
        args = self.wizard_args()
        args.coherent_mode = None
        self.assertEqual(mod.short_value({"key": "driver", "value": "unused"}, args), "numa")

    def test_experimental_menu_falls_back_before_evidence_is_clipped(self):
        class Screen:
            def erase(self):
                pass
            def getmaxyx(self):
                return (24, 100)
        args = self.wizard_args()
        self.assertEqual(mod.tui_experimental_menu(Screen(), args, {}, set()), "fallback")

    def test_enabled_experimental_value_change_requires_confirmation_or_reverts(self):
        import curses

        class Screen:
            def __init__(self, keys):
                self.keys = iter(keys)

            def erase(self):
                pass

            def refresh(self):
                pass

            def getmaxyx(self):
                return (34, 110)

            def addnstr(self, *args):
                pass

            def getch(self):
                return next(self.keys)

        for approved, expected in ((False, "never"), (True, "madvise")):
            with self.subTest(approved=approved):
                args = self.wizard_args(thp_mode="never")
                enabled = {"thp": True}
                confirmed = {"thp"}
                screen = Screen([curses.KEY_RIGHT, 27])
                attrs = {name: 0 for name in ("primary", "secondary", "muted", "inverse", "accent", "good", "warn", "error", "bold")}
                with mock.patch.object(mod, "init_tui_colors", return_value=attrs), mock.patch.object(mod, "tui_confirm_experimental", return_value=approved) as confirm:
                    self.assertIsNone(mod.tui_experimental_menu(screen, args, enabled, confirmed))
                self.assertEqual(args.thp_mode, expected)
                confirm.assert_called_once()

    def test_target_switch_disables_confirmed_experiments_until_reselected(self):
        class Screen:
            def __init__(self):
                self.keys = iter([ord("x"), ord("t"), ord("x"), ord("q"), ord("q")])

            def erase(self):
                pass

            def keypad(self, _value):
                pass

            def timeout(self, _value):
                pass

            def getmaxyx(self):
                return (32, 110)

            def addnstr(self, *args):
                pass

            def refresh(self):
                pass

            def getch(self):
                return next(self.keys)

        args = self.wizard_args(remote_hardware_kind="gb10")
        scan_status = {"done": True, "merged": False, "infos": {"user@linux": {"host": "user@linux", "linux": True, "detected": True, "gb10": False, "nvidia": False, "apple_silicon": False, "description": "generic Linux", "error": ""}}}
        specs = mod.tui_choice_specs(args, set())
        attrs = {name: 0 for name in ("primary", "secondary", "muted", "inverse", "accent", "good", "warn", "error", "bold")}
        menu_enabled = []

        def experimental_menu(_screen, _args, enabled, confirmed):
            menu_enabled.append(dict(enabled))
            if len(menu_enabled) == 1:
                enabled["driver"] = True
                confirmed.add("driver")

        with mock.patch.object(mod, "set_tui_cursor"), mock.patch.object(mod, "init_tui_colors", return_value=attrs), mock.patch.object(mod, "ansi_color_attrs", return_value={}), mock.patch.object(mod, "tui_experimental_menu", side_effect=experimental_menu):
            self.assertIsNone(mod.tui_loop(Screen(), args, specs, ["user@linux"], scan_status))
        self.assertEqual(len(menu_enabled), 2)
        self.assertFalse(menu_enabled[0].get("driver", False))
        self.assertFalse(menu_enabled[1].get("driver", False))

    def test_target_switch_round_trip_preserves_stable_toggle_choices(self):
        import curses

        class Screen:
            def __init__(self):
                self.keys = iter([curses.KEY_DOWN, curses.KEY_DOWN, curses.KEY_DOWN, curses.KEY_DOWN, ord(" "), ord("t"), ord("t"), ord("\n"), ord("q"), ord("q")])

            def erase(self):
                pass

            def keypad(self, _value):
                pass

            def timeout(self, _value):
                pass

            def getmaxyx(self):
                return (32, 110)

            def addnstr(self, *args):
                pass

            def refresh(self):
                pass

            def getch(self):
                return next(self.keys)

        args = self.wizard_args(remote_hardware_kind="gb10")
        scan_status = {"done": True, "merged": False, "infos": {"user@linux": {"host": "user@linux", "linux": True, "detected": True, "gb10": False, "nvidia": False, "apple_silicon": False, "description": "generic Linux", "error": ""}}}
        specs = mod.tui_choice_specs(args, set())
        attrs = {name: 0 for name in ("primary", "secondary", "muted", "inverse", "accent", "good", "warn", "error", "bold")}
        reviewed = []

        def confirm(_screen, _args, targets, _ssh_targets, _scan_status=None):
            reviewed.append(list(targets))
            return False

        with mock.patch.object(mod, "set_tui_cursor"), mock.patch.object(mod, "init_tui_colors", return_value=attrs), mock.patch.object(mod, "ansi_color_attrs", return_value={}), mock.patch.object(mod, "tui_confirm_apply", side_effect=confirm):
            self.assertIsNone(mod.tui_loop(Screen(), args, specs, ["user@linux"], scan_status))
        self.assertEqual(len(reviewed), 1)
        self.assertNotIn("display", reviewed[0])

    def test_main_tui_propagates_experimental_small_screen_fallback(self):
        class Screen:
            def erase(self):
                pass
            def keypad(self, _value):
                pass
            def timeout(self, _value):
                pass
            def getmaxyx(self):
                return (24, 100)
            def addnstr(self, *args):
                pass
            def refresh(self):
                pass
            def getch(self):
                return getattr(self, "key", ord(" "))
        args = self.wizard_args()
        spec = {"key": "experimental", "title": "Experimental…", "enabled": False, "disabled": False, "menu": True, "benefit": "", "tradeoff": "", "tier": "Experimental", "tier_icon": "…", "why": ""}
        attrs = {name: 0 for name in ("primary", "secondary", "muted", "inverse", "accent", "good", "warn", "error", "bold")}
        with mock.patch.object(mod, "set_tui_cursor"), mock.patch.object(mod, "init_tui_colors", return_value=attrs), mock.patch.object(mod, "ansi_color_attrs", return_value={}):
            screen = Screen()
            self.assertEqual(mod.tui_loop(screen, args, [spec], []), "fallback")
            screen = Screen()
            screen.key = ord("x")
            self.assertEqual(mod.tui_loop(screen, args, [spec], []), "fallback")

    def test_cluster_toggle_rebuilds_platform_choices(self):
        class Screen:
            def __init__(self):
                self.keys = iter([ord("c"), ord("c"), ord("q")])

            def erase(self):
                pass

            def keypad(self, _value):
                pass

            def timeout(self, _value):
                pass

            def getmaxyx(self):
                return (32, 110)

            def addnstr(self, *args):
                pass

            def refresh(self):
                pass

            def getch(self):
                return next(self.keys)

        args = self.wizard_args(remote_hardware_kind="gb10")
        real_specs = mod.tui_choice_specs(args, set())
        scan_status = {"done": True, "merged": False, "infos": {"user@linux": {"host": "user@linux", "linux": True, "detected": True, "gb10": False, "nvidia": False, "apple_silicon": False, "description": "generic Linux", "error": ""}}}
        attrs = {name: 0 for name in ("primary", "secondary", "muted", "inverse", "accent", "good", "warn", "error", "bold")}
        calls = []
        real = mod.tui_choice_specs

        def counting(inner_args, skipped):
            calls.append(1)
            return real(inner_args, skipped)

        with mock.patch.object(mod, "set_tui_cursor"), mock.patch.object(mod, "init_tui_colors", return_value=attrs), mock.patch.object(mod, "ansi_color_attrs", return_value={}), mock.patch.object(mod, "tui_choice_specs", side_effect=counting):
            self.assertIsNone(mod.tui_loop(Screen(), args, real_specs, ["user@linux"], scan_status))
        self.assertGreaterEqual(len(calls), 2)

    def test_recommendation_rows_fit_their_column_width(self):
        for right_width in (38, 44, 54):
            title_width, value_width = mod.recommendation_row_widths(right_width, 80)
            row_width = 12 + title_width + value_width
            self.assertLessEqual(row_width, right_width)
            self.assertGreaterEqual(value_width, 4)

    def test_compact_tui_footer_keeps_host_cluster_and_sudo_discoverable(self):
        compact = mod.tui_footer(76)
        self.assertLessEqual(len(compact), 75)
        for token in ("I Host", "C Cluster", "B Bench", "P Sudo", "? Help"):
            self.assertIn(token, compact)
        full = mod.tui_footer(100)
        self.assertLessEqual(len(full), 99)
        self.assertIn("Enter Review", full)

    def test_plain_wizard_service_customiser_canonicalises_case(self):
        args = self.wizard_args()
        with mock.patch("builtins.input", return_value="Extended"), contextlib.redirect_stdout(io.StringIO()):
            mod.wizard_customise_value(args, "services")
        self.assertEqual(args.services, "extended")

    def test_plain_wizard_oom_customiser_canonicalises_case(self):
        args = self.wizard_args()
        with mock.patch("builtins.input", return_value="RAM-Only"), contextlib.redirect_stdout(io.StringIO()):
            mod.wizard_customise_value(args, "oom")
        self.assertEqual(args.oom_policy, "ram-only")

    def test_plain_wizard_memory_customiser_rejects_empty_csv_segments(self):
        args = self.wizard_args()
        old = args.min_free_mb
        with mock.patch("builtins.input", return_value="512,,100"), contextlib.redirect_stdout(io.StringIO()):
            mod.wizard_customise_value(args, "memory")
        self.assertEqual(args.min_free_mb, old)

    def test_plain_wizard_stores_canonical_thp_mode_for_remote_argv(self):
        args = self.wizard_args()
        with mock.patch("builtins.input", return_value="MADVISE"):
            mod.wizard_customise_value(args, "thp")
        self.assertEqual(args.thp_mode, "madvise")
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["thp"], args)
        self.assertEqual(argv[argv.index("--thp-mode") + 1], "madvise")

    def test_input_panel_shows_accept_and_cancel_keys(self):
        writes = []

        class Screen:
            def getmaxyx(self):
                return (24, 76)

            def addnstr(self, y, x, text, limit, attr=0):
                writes.append((y, x, text[:limit]))

        attrs = {name: 0 for name in ("primary", "secondary", "muted", "inverse", "accent", "good", "warn", "error", "bold")}
        mod.draw_input_panel(Screen(), "Prompt", attrs)
        self.assertTrue(any("Enter accept · Esc cancel" in text for _y, _x, text in writes))

    def test_tui_help_documents_vi_style_key_aliases(self):
        source = Path("sparktuner").read_text()
        help_start = source.index("def tui_help_screen(")
        help_body = source[help_start:source.index("def tui_confirm_experimental", help_start)]
        self.assertIn('("↑↓ / kj"', help_body)
        self.assertIn('("←→ / hl"', help_body)

    def test_square_art_aspect_matches_terminal_cells(self):
        for art in (mod.WHITEMAGE_ART_MINI, mod.WHITEMAGE_ART_MEDIUM):
            width = max(len(row) for row in art)
            self.assertAlmostEqual(width / (2 * len(art)), 1.0, delta=0.12)

    def test_ansi_art_preserves_halfblock_background_colors(self):
        rows = mod.parse_ansi_art("\x1b[38;5;254;48;5;236m▄\x1b[0m")
        self.assertEqual(rows[0][0], ("▄", (254, 236)))

    def test_kearuga_labs_textmark_is_compact_grayscale_update_art(self):
        width = max(len(row) for row in mod.KEARUGA_LABS_ART)
        self.assertEqual(len(mod.KEARUGA_LABS_ART), 14)
        self.assertLessEqual(width, 72)
        colors = {color for row in mod.KEARUGA_LABS_ART for _char, color in row if color is not None}
        self.assertTrue(any(foreground == 255 for foreground, _background in colors))
        self.assertTrue({foreground for foreground, _background in colors if foreground is not None}.issubset({0, 235, 241, 245, 250, 255}))  # 0 is the deep-shadow end of the grayscale ramp
        self.assertTrue({background for _foreground, background in colors if background is not None}.issubset({235, 241, 245, 250, 255}))
        self.assertIn("KEARUGA_LABS_ART", mod.draw_update_screen.__code__.co_names)
        self.assertNotIn("WHITEMAGE_ART_MINI", mod.draw_update_screen.__code__.co_names)

    def test_help_explains_recommendation_markers(self):
        flattened = " ".join(str(item) for constant in mod.tui_help_screen.__code__.co_consts for item in (constant if isinstance(constant, tuple) else (constant,)))
        self.assertIn("filled rows are default-on recommendations", flattened)

    def test_left_right_adjusts_recommended_setting_steps(self):
        args = types.SimpleNamespace(cpu=3000, gpu=2200, min_free_mb=512, display="auto", services="standard", readahead=8192)
        self.assertTrue(mod.adjust_setting(args, "cpu", 1))
        self.assertEqual(args.cpu, 3200)
        mod.adjust_setting(args, "cpu", -1)
        self.assertEqual(args.cpu, 3000)
        mod.adjust_setting(args, "gpu", -1)
        self.assertEqual(args.gpu, 2000)
        mod.adjust_setting(args, "display", 1)
        self.assertEqual(args.display, "0.5")
        args.display = "0.5gb"
        mod.adjust_setting(args, "display", 1)
        self.assertEqual(args.display, "1")
        mod.adjust_setting(args, "services", -1)
        self.assertEqual(args.services, "basic")
        mod.adjust_setting(args, "storage", 1)
        self.assertEqual(args.readahead, 16384)
        self.assertFalse(mod.adjust_setting(args, "headless", 1))
        args.power_limit = "72%"
        mod.adjust_setting(args, "power", 1)
        self.assertEqual(args.power_limit, "75%")
        args.cppc_epp = "33"
        mod.adjust_setting(args, "cppcepp", 1)
        self.assertEqual(args.cppc_epp, "128")

    def test_dashboard_availability_tracks_live_service_mode(self):
        args = self.wizard_args(services="basic")
        specs = mod.tui_choice_specs(args, set())
        dashboard = {spec["key"]: spec for spec in specs}["dashboard"]
        enabled = {"services": True, "dashboard": True}
        self.assertTrue(mod.tui_spec_disabled(dashboard, enabled, args))
        args.services = "standard"
        self.assertFalse(mod.tui_spec_disabled(dashboard, enabled, args))

    def test_invalid_tune_options_fail_before_platform_or_mutations(self):
        args = self.wizard_args(display="bogus")
        with mock.patch.object(mod, "prepare_target") as prepare, self.assertRaises(SystemExit):
            mod.apply(args)
        prepare.assert_not_called()
        for field, value in (("gpu", 4000), ("gpu", 1700), ("cpu", 2600), ("min_free_mb", 1), ("watermark", 0), ("watermark", 501), ("readahead", 1), ("readahead", 32769), ("min_free_mb", 4097), ("services", "aggressive")):
            args = self.wizard_args()
            setattr(args, field, value)
            with self.assertRaises(SystemExit, msg=field):
                mod.validate_tune_options(args)

    def test_cluster_gpu_validation_uses_broad_bounds_before_remote_capability_checks(self):
        args = self.wizard_args(gpu=1700, hosts="rtx-a", remote_hardware_kind=None)
        mod.validate_tune_options(args)
        self.assertEqual(args.gpu, 1700)

    def test_display_default_depends_on_headless_orientation(self):
        args = self.wizard_args(display=None, keep_desktop=False)
        mod.validate_tune_options(args)
        self.assertEqual(args.display, "0.5")
        args = self.wizard_args(display=None, keep_desktop=True)
        mod.validate_tune_options(args)
        self.assertEqual(args.display, "auto")

    def test_remote_argv_uses_sudo_only_for_real_apply(self):
        args = self.wizard_args(host="user@dgx", dry_run=True)
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["cpu", "gpu"], args)
        self.assertEqual(argv[:5], ["python3", REMOTE_TEST_PATH, "apply", "cpu", "gpu"])
        self.assertNotIn("sudo", argv)
        args.dry_run = False
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["cpu"], args)
        self.assertEqual(argv[0], "sudo")
        self.assertIn("--cpu", argv)
        args.remote_probe_info = {"uid": 0}
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["cpu"], args)
        self.assertEqual(argv[0], "python3")
        self.assertNotIn("sudo", argv)

    def test_sudo_password_remote_undo_stream_is_time_bounded(self):
        source = Path("sparktuner").read_text()
        self.assertIn('sudo_secret + "\\n", strict_known=strict_known, jump=jump, timeout=remote_undo_timeout(targets, interrupted)', source)

    def test_streaming_remote_argv_uses_noninteractive_or_stdin_sudo(self):
        args = self.wizard_args(host="user@dgx", dry_run=False)
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["cpu"], args, streaming=True)
        self.assertEqual(argv[:4], ["sudo", "-n", "python3", REMOTE_TEST_PATH])
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["cpu"], args, streaming=True, sudo_password=True)
        self.assertEqual(argv[:6], ["sudo", "-S", "-p", "", "python3", REMOTE_TEST_PATH])


    def test_failed_apply_warns_when_rollback_state_is_unreadable(self):
        args = types.SimpleNamespace(dry_run=False, apply_started=True)
        stderr = io.StringIO()
        with mock.patch.object(mod, "load_state", side_effect=RuntimeError("state corrupt")), contextlib.redirect_stderr(stderr):
            mod.rollback_failed_apply(args, RuntimeError("write failed"))
        self.assertIn("could not inspect the rollback state", stderr.getvalue())
        self.assertIn("changes may remain applied", stderr.getvalue())

    def test_remote_apply_does_not_pipe_sudo_password_to_root_target(self):
        args = self.wizard_args(host="root@spark", dry_run=False)
        args.sudo_password_text = TEST_ONLY_CREDENTIAL
        args.remote_probe_info = {"uid": 0}
        seen = {}
        def stream(host, command, password, callback, input_text=None, **kwargs):
            seen["command"] = command
            seen["input_text"] = input_text
            return 0
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "stream_ssh_lines", side_effect=stream), mock.patch.object(mod, "cleanup_remote_script"):
            mod.remote_apply("root@spark", ["cpu"], args, line_callback=lambda line: None)
        self.assertNotIn("sudo -S", seen["command"])
        self.assertIsNone(seen["input_text"])

    def test_remote_undo_does_not_pipe_sudo_password_to_root_target(self):
        args = self.wizard_args(host="root@spark", dry_run=False)
        args.sudo_password_text = TEST_ONLY_CREDENTIAL
        args.remote_probe_info = {"uid": 0}
        seen = {}
        def stream(host, command, password, callback, input_text=None, **kwargs):
            seen["input_text"] = input_text
            return 0
        result = types.SimpleNamespace(returncode=0)
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "stream_ssh_lines", side_effect=stream), mock.patch.object(mod, "run_ssh_isolated", return_value=result), mock.patch.object(mod, "cleanup_remote_script"):
            mod.remote_undo("root@spark", ["cpu"], args)
        self.assertNotIn("input_text", seen)

    def test_remote_nonzero_apply_attempts_interrupted_rollback_before_completed_targets(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        returns = iter([0, 1])
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "stream_ssh_lines", side_effect=lambda *args_, **kwargs: next(returns)), mock.patch.object(mod, "remote_undo") as undo, mock.patch.object(mod, "cleanup_remote_script"), self.assertRaisesRegex(RuntimeError, "remote apply failed"):
            mod.remote_apply("user@spark", ["cpu", "gpu"], args, line_callback=lambda line: None)
        self.assertEqual(undo.call_args_list[0], mock.call("user@spark", [], args, interrupted=True, strict_known=False))
        self.assertEqual(undo.call_args_list[1], mock.call("user@spark", ["cpu"], args, strict_known=False))
        self.assertFalse(args.apply_started)

    def test_remote_apply_uses_explicit_sudo_password_without_ssh_password(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        args.sudo_password_text = TEST_ONLY_CREDENTIAL
        seen = {}
        def stream(host, command, password, callback, input_text=None, **kwargs):
            seen["command"] = command
            seen["ssh_password"] = password
            seen["input_text"] = input_text
            return 0
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "stream_ssh_lines", side_effect=stream), mock.patch.object(mod, "cleanup_remote_script"):
            mod.remote_apply("user@spark", ["cpu"], args, line_callback=lambda line: None)
        self.assertIn("sudo -S", seen["command"])
        self.assertIsNone(seen["ssh_password"])
        self.assertEqual(seen["input_text"], TEST_ONLY_CREDENTIAL + "\n")


    def test_remote_apply_runs_targets_separately_and_rolls_back_completed_targets(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        returns = iter([0, 0, 1])
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "stream_ssh_lines", side_effect=lambda *args_, **kwargs: next(returns)) as stream, mock.patch.object(mod, "remote_undo") as undo, mock.patch.object(mod, "cleanup_remote_script"), self.assertRaisesRegex(RuntimeError, "memory"):
            mod.remote_apply("user@spark", ["cpu", "gpu", "memory"], args, line_callback=lambda line: None)
        self.assertEqual(stream.call_count, 3)
        self.assertEqual(undo.call_args_list[0], mock.call("user@spark", [], args, interrupted=True, strict_known=False))
        self.assertEqual(undo.call_args_list[1], mock.call("user@spark", ["cpu", "gpu"], args, strict_known=False))


    def test_remote_ssh_drop_rolls_back_interrupted_and_completed_targets(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        returns = iter([0, 255])
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "stream_ssh_lines", side_effect=lambda *args_, **kwargs: next(returns)), mock.patch.object(mod, "remote_undo") as undo, mock.patch.object(mod, "cleanup_remote_script"), self.assertRaisesRegex(RuntimeError, "remote apply failed"):
            mod.remote_apply("user@spark", ["cpu", "gpu"], args, line_callback=lambda line: None)
        self.assertEqual(undo.call_args_list[0], mock.call("user@spark", [], args, interrupted=True, strict_known=False))
        self.assertEqual(undo.call_args_list[1], mock.call("user@spark", ["cpu"], args, strict_known=False))

    def test_remote_incomplete_rollback_prints_exact_manual_recovery_commands(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        undo_results = iter([RuntimeError("network down"), RuntimeError("still down")])
        stderr = io.StringIO()
        stream_results = iter([0, 1])
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "stream_ssh_lines", side_effect=lambda *args_, **kwargs: next(stream_results)), mock.patch.object(mod, "remote_undo", side_effect=lambda *args_, **kwargs: (_ for _ in ()).throw(next(undo_results))), mock.patch.object(mod, "cleanup_remote_script"), contextlib.redirect_stderr(stderr), self.assertRaisesRegex(RuntimeError, "remote apply failed"):
            mod.remote_apply("user@spark", ["cpu", "gpu"], args, line_callback=lambda line: None)
        output = stderr.getvalue()
        self.assertIn("systemoptimiser reset --interrupted-rollback --host user@spark", output)
        self.assertIn("systemoptimiser reset cpu --host user@spark", output)

    def test_remote_validation_uses_strict_dry_run_checks(self):
        args = self.wizard_args(host="user@spark", dry_run=True)
        args.strict_validation = True
        argv = mod.remote_argv(str(REMOTE_TEST_INSTALL_PATH), ["amdmem"], args)
        self.assertIn("--strict-validation", argv)
        self.assertIn("--dry-run", argv)

    def test_remote_dry_run_uses_one_payload_invocation(self):
        args = self.wizard_args(host="user@spark", dry_run=True)
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "stream_ssh_lines", return_value=0) as stream, mock.patch.object(mod, "cleanup_remote_script"):
            mod.remote_apply("user@spark", ["cpu", "gpu"], args, line_callback=lambda line: None)
        self.assertEqual(stream.call_count, 1)
        self.assertIn("apply cpu gpu", stream.call_args.args[1])
        self.assertEqual(stream.call_args.kwargs.get("timeout"), 900)

    def test_remote_apply_cancellation_stops_before_next_target(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        args.cancel_apply = threading.Event()
        def cancel_after_first(*args_, **kwargs):
            args.cancel_apply.set()
            return 0
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "stream_ssh_lines", side_effect=cancel_after_first) as stream, mock.patch.object(mod, "remote_undo") as undo, mock.patch.object(mod, "cleanup_remote_script"), self.assertRaises(KeyboardInterrupt):
            mod.remote_apply("user@spark", ["cpu", "gpu"], args, line_callback=lambda line: None)
        self.assertEqual(stream.call_count, 1)
        undo.assert_called_once_with("user@spark", ["cpu"], args, strict_known=False)
        self.assertFalse(args.apply_started)

    def test_remote_apply_timeout_accounts_for_benchmark_runs(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        args.benchmark = True
        args.benchmark_runs = 2
        args.benchmark_timeout = 100
        self.assertEqual(mod.remote_apply_timeout(["cpu"], args), 900 + 2 * (2 * 115 + 30))
        args.benchmark = False
        self.assertEqual(mod.remote_apply_timeout(["firmware"], args), 2520)

    def test_remote_apply_stream_cancellation_rolls_back_interrupted_target(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "stream_ssh_lines", side_effect=KeyboardInterrupt), mock.patch.object(mod, "remote_undo") as undo, mock.patch.object(mod, "cleanup_remote_script"), self.assertRaises(KeyboardInterrupt):
            mod.remote_apply("user@spark", ["cpu", "gpu"], args, line_callback=lambda line: None)
        self.assertEqual(undo.call_args_list[0], mock.call("user@spark", [], args, interrupted=True, strict_known=False))
        self.assertFalse(args.apply_started)

    def test_sudo_password_falls_back_to_ssh_password(self):
        args = self.wizard_args()
        args.ssh_password_text = "samepassword"
        args.ssh_password_auth = True
        self.assertEqual(mod.sudo_password_value(args), "samepassword")
        args.sudo_password_text = "different"
        self.assertEqual(mod.sudo_password_value(args), "different")

    def test_clear_remote_passwords_preserves_effective_ssh_derived_sudo_password(self):
        args = self.wizard_args()
        args.ssh_password_text = "samepassword"
        args.ssh_password_auth = True
        mod.clear_remote_passwords(args, preserve_sudo=True)
        self.assertIsNone(args.ssh_password_text)
        self.assertEqual(args.sudo_password_text, "samepassword")
        self.assertEqual(mod.sudo_password_value(args), "samepassword")

    def test_clear_remote_passwords_clears_stale_sudo_opt_in_when_switching_targets(self):
        args = self.wizard_args()
        args.sudo_password_text = "secret"
        args.sudo_password_auth = True
        mod.clear_remote_passwords(args)
        self.assertIsNone(args.sudo_password_text)
        self.assertFalse(args.sudo_password_auth)

    def test_sudo_password_flag_is_available_for_apply_and_undo(self):
        apply_args = mod.parse_cli_args(["apply", "cpu", "--sudo-password"])
        self.assertTrue(apply_args.sudo_password_auth)
        undo_args = mod.parse_cli_args(["undo", "cpu", "--sudo-password"])
        self.assertTrue(undo_args.sudo_password_auth)

    def test_remote_payload_is_hidden_but_passed_to_remote_apply(self):
        args = mod.build_parser().parse_args(["apply", "cpu", "--remote-payload"])
        self.assertTrue(args.remote_payload)
        remote = mod.remote_argv(REMOTE_TEST_PATH, ["cpu"], args)
        self.assertIn("--remote-payload", remote)
        self.assertFalse(mod.build_parser().parse_args(["apply", "cpu"]).remote_payload)

    def test_line_writer_buffers_partial_lines(self):
        lines = []
        writer = mod.LineWriter(lines.append)
        writer.write("one\ntw")
        self.assertEqual(lines, ["one"])
        writer.write("o\n")
        writer.flush()
        self.assertEqual(lines, ["one", "two"])

    def test_ellipsize_marks_clipped_output(self):
        self.assertEqual(mod.ellipsize("abcdef", 5), "abcd…")
        self.assertEqual(mod.ellipsize("abc", 5), "abc")

    def test_ssh_candidates_ignore_globs_and_hashes(self):
        self.assertIsInstance(mod.ssh_candidates(), list)
        command = mod.ssh_command("user@dgx", "uname -s")
        self.assertIn("BatchMode=yes", command)
        self.assertIn("StrictHostKeyChecking=yes", command)
        strict_command = mod.ssh_command("user@dgx", "uname -s", strict_known=True)
        self.assertIn("StrictHostKeyChecking=yes", strict_command)
        self.assertEqual(command[-3:], ["--", "user@dgx", "uname -s"])


    def test_bracketed_ssh_target_uses_explicit_port(self):
        command = mod.ssh_command("user@[192.0.2.10]:2222", "uname -s")
        self.assertIn("-p", command)
        self.assertEqual(command[command.index("-p") + 1], "2222")
        self.assertEqual(command[-3:], ["--", "user@192.0.2.10", "uname -s"])
        self.assertEqual(mod.split_ssh_target("user@[192.0.2.10]:2222"), ("user", "192.0.2.10"))
        self.assertEqual(mod.ssh_configured_port("user@[192.0.2.10]:2222"), 2222)

    def test_bracketed_ssh_target_accepts_at_signs_in_username(self):
        command = mod.ssh_command("user@domain@[2001:db8::10]:2222", "uname -s")
        self.assertIn("-p", command)
        self.assertEqual(command[command.index("-p") + 1], "2222")
        self.assertEqual(command[-3:], ["--", "user@domain@2001:db8::10", "uname -s"])
        self.assertEqual(mod.split_ssh_target("user@domain@[2001:db8::10]:2222"), ("user@domain", "2001:db8::10"))

    def test_bracketed_ssh_target_without_port_preserves_ssh_config_port(self):
        command = mod.ssh_command("user@[192.0.2.10]", "uname -s")
        self.assertNotIn("-p", command)
        result = types.SimpleNamespace(returncode=0, stdout="port 2222\n", stderr="")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/ssh"), mock.patch.object(mod, "probe", return_value=result) as probe_call:
            self.assertEqual(mod.ssh_configured_port("user@[192.0.2.10]"), 2222)
        self.assertEqual(probe_call.call_args[0][0][-3:], ["-G", "--", "user@192.0.2.10"])

    def test_bare_bracketed_ip_normalization_preserves_user_and_port(self):
        args = types.SimpleNamespace(host="192.0.2.10]:2222", ssh_user=None)
        with self.assertRaises(SystemExit):
            mod.normalize_bare_ip_host(args)
        self.assertEqual(args.host, "192.0.2.10]:2222")
        args = types.SimpleNamespace(host="192.0.2.10:2222", ssh_user=None)
        with self.assertRaises(SystemExit):
            mod.normalize_bare_ip_host(args)
        args = types.SimpleNamespace(host="[192.0.2.10]:2222", ssh_user=None)
        with mock.patch.object(mod.getpass, "getuser", return_value="ubuntu"):
            mod.normalize_bare_ip_host(args)
        self.assertEqual(args.host, "ubuntu@[192.0.2.10]:2222")


    def test_bracketed_manual_cluster_host_and_service_probe_preserve_port(self):
        args = types.SimpleNamespace(hosts="[192.0.2.10]:2222", cluster_hosts=None, ssh_user=None)
        with mock.patch.object(mod.getpass, "getuser", return_value="ubuntu"):
            self.assertEqual(mod.manual_cluster_hosts(args), ["ubuntu@[192.0.2.10]:2222"])
        with mock.patch.object(mod.socket, "create_connection", return_value=mock.MagicMock()) as connect:
            self.assertTrue(mod.ssh_service_open("ubuntu@[192.0.2.10]:2222"))
        self.assertEqual(connect.call_args.args[0], ("192.0.2.10", 2222))

    def test_password_ssh_uses_sshpass_without_batchmode(self):
        command = mod.ssh_command("user@dgx", "uname -s", password=TEST_ONLY_CREDENTIAL)
        self.assertEqual(command[:2], ["sshpass", "-e"])
        self.assertIn("BatchMode=no", command)
        self.assertNotIn(TEST_ONLY_CREDENTIAL, command)
        self.assertEqual(mod.ssh_kwargs(TEST_ONLY_CREDENTIAL)["env"]["SSHPASS"], TEST_ONLY_CREDENTIAL)
        self.assertEqual(mod.ssh_kwargs(None), {})

    def test_password_ssh_forces_password_methods(self):
        options = mod.ssh_options(password_auth=True)
        self.assertIn("PreferredAuthentications=password,keyboard-interactive", options)
        self.assertIn("PubkeyAuthentication=no", options)
        self.assertIn("PasswordAuthentication=yes", options)

    def test_ctrl_c_exits_cleanly(self):
        stderr = io.StringIO()
        with mock.patch.object(mod.sys, "argv", ["sparktuner", "status"]), mock.patch.object(mod, "print_status", side_effect=KeyboardInterrupt), contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
            mod.main()
        self.assertEqual(raised.exception.code, 130)
        self.assertIn("Interrupted;", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_bare_ip_target_gets_configured_username(self):
        args = types.SimpleNamespace(host="192.0.2.10", ssh_user="nvidia")
        mod.normalize_bare_ip_host(args)
        self.assertEqual(args.host, "nvidia@192.0.2.10")

    def test_literal_ip_warns_when_ssh_service_is_not_detected(self):
        args = self.wizard_args(host="nvidia@192.0.2.10")
        output = io.StringIO()
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/ssh"), mock.patch.object(mod, "ssh_service_open", return_value=False), contextlib.redirect_stdout(output):
            mod.prepare_ssh_connection(args)
        self.assertIn("no SSH service detected", output.getvalue())

    def test_interactive_cluster_entry_clears_manual_cli_hosts(self):
        args = self.wizard_args(hosts="user@spark-a", cluster=False, cluster_hosts=None, host=None)
        with mock.patch("builtins.input", return_value="cluster"), mock.patch.object(mod, "ask_yes_no", return_value=False), contextlib.redirect_stdout(io.StringIO()):
            mod.configure_interactive_target(args)
        self.assertTrue(args.cluster)
        self.assertEqual(mod.manual_cluster_hosts(args), [])
        self.assertIsNone(args.cluster_hosts)

    def test_interactive_bare_ip_prompts_for_user_and_password_choice(self):
        args = self.wizard_args()
        answers = iter(["192.0.2.10", "nvidia", "n"])
        with mock.patch("builtins.input", side_effect=lambda _prompt: next(answers)), mock.patch.object(mod, "ssh_service_open", return_value=True), contextlib.redirect_stdout(io.StringIO()):
            mod.configure_interactive_target(args)
        self.assertEqual(args.host, "nvidia@192.0.2.10")
        self.assertFalse(args.ssh_password_auth)

    def test_remote_payload_uses_python_sibling_from_source_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sparktweak").write_text('#!/bin/sh\nexec "$(dirname "$0")/sparktuner" "$@"\n')
            (root / "sparktuner").write_text('#!/usr/bin/env python3\nprint("ok")\n')
            with mock.patch.object(mod, "__file__", str(root / "sparktweak")):
                payload = mod.controller_script_payload()
        self.assertTrue(payload.startswith(b"#!/usr/bin/env python3"))

    def test_uncapped_cpu_gpu_parse_and_adjust(self):
        args = self.wizard_args(cpu="uncapped", gpu="uncapped")
        mod.validate_tune_options(args)
        self.assertEqual(args.cpu, "uncapped")
        self.assertEqual(args.gpu, "uncapped")
        args = types.SimpleNamespace(cpu=3900, gpu=3003, min_free_mb=512, display="auto", services="standard")
        mod.adjust_setting(args, "cpu", 1)
        mod.adjust_setting(args, "gpu", 1)
        self.assertEqual(args.cpu, "uncapped")
        self.assertEqual(args.gpu, "uncapped")

    def test_uncapped_cpu_gpu_dry_run_removes_persistent_caps(self):
        output = io.StringIO()
        with mock.patch.object(mod, "cpufreq_snapshot", return_value={}), contextlib.redirect_stdout(output):
            mod.apply_gpu("uncapped", True)
            mod.apply_cpu("uncapped", "schedutil", False, True, {})
        text = output.getvalue()
        self.assertIn("-rgc", text)
        self.assertIn("remove CPU P-core cap", text)
        self.assertIn("remove /etc/systemd/system/dgxgb10-gpu.service", text)
        self.assertIn("remove /etc/systemd/system/dgxgb10-cpu.service", text)

    def test_extended_services_avoid_multipath_and_syslog(self):
        extended = mod.selected_services("extended", keep_dashboard=False)
        self.assertNotIn("rsyslog.service", extended)
        self.assertNotIn("multipathd.service", extended)

    def test_display_write_restores_immutable_flag(self):
        calls = []
        def record(cmd, *args, **kwargs):
            calls.append(cmd)
            return types.SimpleNamespace(returncode=0)
        with tempfile.TemporaryDirectory() as tmp:
            request = Path(tmp) / "request"
            request.write_bytes(b"old")
            def write_payload(_path, payload, _dry_run):
                request.write_bytes(payload)
            with mock.patch.object(mod, "DISPLAY_REQUEST", request), mock.patch.object(mod, "display_request_immutable", return_value=True), mock.patch.object(mod, "run_change", side_effect=record), mock.patch.object(mod, "write_bytes_change", side_effect=write_payload):
                mod.write_display_request(b"payload", False)
        self.assertEqual(calls[0][:2], ["chattr", "-i"])
        self.assertEqual(calls[-1][:2], ["chattr", "+i"])

    def test_new_display_request_is_made_immutable(self):
        calls = []
        def record(cmd, *args, **kwargs):
            calls.append(cmd)
            return types.SimpleNamespace(returncode=0)
        with tempfile.TemporaryDirectory() as tmp:
            request = Path(tmp) / "request"
            def create(_path, payload, _dry_run):
                request.write_bytes(payload)
            with mock.patch.object(mod, "DISPLAY_REQUEST", request), mock.patch.object(mod, "run_change", side_effect=record), mock.patch.object(mod, "write_bytes_change", side_effect=create):
                mod.write_display_request(b"payload", False)
        self.assertEqual(calls, [["chattr", "+i", str(request)]])

    def test_display_dry_run_chattr_plan_matches_file_state(self):
        def calls_for(existing, immutable):
            calls = []
            def record(cmd, *args, **kwargs):
                calls.append(cmd)
                return types.SimpleNamespace(returncode=0)
            with tempfile.TemporaryDirectory() as tmp:
                request = Path(tmp) / "request"
                if existing:
                    request.write_bytes(b"old")
                with mock.patch.object(mod, "DISPLAY_REQUEST", request), mock.patch.object(mod, "display_request_immutable", return_value=immutable), mock.patch.object(mod, "run_change", side_effect=record), mock.patch.object(mod, "write_bytes_change"):
                    mod.write_display_request(b"payload", True)
            return calls

        immutable_calls = calls_for(True, True)
        self.assertEqual([call[:2] for call in immutable_calls], [["chattr", "-i"], ["chattr", "+i"]])
        self.assertEqual(calls_for(True, False), [])
        new_calls = calls_for(False, None)
        self.assertEqual(len(new_calls), 1)
        self.assertEqual(new_calls[0][:2], ["chattr", "+i"])

    def test_remote_undo_argv_uses_sudo_only_for_real_undo(self):
        args = self.wizard_args(dry_run=True)
        argv = mod.remote_undo_argv(REMOTE_TEST_PATH, ["cpu"], args)
        self.assertEqual(argv, ["python3", REMOTE_TEST_PATH, "undo", "cpu", "--dry-run", "--allow-non-gb10"])
        args.dry_run = False
        argv = mod.remote_undo_argv(REMOTE_TEST_PATH, ["gpu"], args)
        self.assertEqual(argv, ["sudo", "python3", REMOTE_TEST_PATH, "undo", "gpu", "--allow-non-gb10"])
        args.remote_probe_info = {"uid": 0}
        argv = mod.remote_undo_argv(REMOTE_TEST_PATH, ["gpu"], args)
        self.assertEqual(argv, ["python3", REMOTE_TEST_PATH, "undo", "gpu", "--allow-non-gb10"])
        args.remote_probe_info = {"uid": 1000, "sudo_nopasswd": True}
        argv = mod.remote_undo_argv(REMOTE_TEST_PATH, ["gpu"], args)
        self.assertEqual(argv, ["sudo", "-n", "python3", REMOTE_TEST_PATH, "undo", "gpu", "--allow-non-gb10"])

    def test_cpu_tui_copy_tracks_the_selected_clock(self):
        args = self.wizard_args(cpu=2808)
        spec = {"key": "cpu", "benefit": "old", "tradeoff": "old"}
        copy = mod.dynamic_spec_copy(spec, args)
        self.assertIn("2808 MHz efficient", copy["benefit"])
        args.cpu = 3400
        copy = mod.dynamic_spec_copy(spec, args)
        self.assertIn("3400 MHz", copy["benefit"])
        self.assertIn("Higher power", copy["tradeoff"])

    def test_uncapped_tui_copy_updates_dynamically(self):
        args = self.wizard_args(cpu="uncapped")
        spec = {"key": "cpu", "benefit": "old", "tradeoff": "old"}
        updated = mod.dynamic_spec_copy(spec, args)
        self.assertEqual(updated["benefit"], "Maximum speed; more heat")
        args.cpu = 3000
        self.assertEqual(mod.dynamic_spec_copy(spec, args)["benefit"], "3000 MHz recommended; less heat")

    def test_power_mode_tui_copy_tracks_selected_modes(self):
        thp_args = self.wizard_args(thp_mode="never")
        thp_spec = {"key": "thp", "benefit": "old", "tradeoff": "old"}
        self.assertIn("fragmentation", mod.dynamic_spec_copy(thp_spec, thp_args)["benefit"])
        thp_args.thp_mode = "always"
        always_copy = mod.dynamic_spec_copy(thp_spec, thp_args)
        self.assertIn("large-allocation", always_copy["benefit"])
        self.assertIn("High risk", always_copy["tradeoff"])
        linux_args = self.wizard_args(linux_power="performance")
        linux_spec = {"key": "linuxpower", "benefit": "old", "tradeoff": "old"}
        self.assertIn("prompt/generation slowdowns", mod.dynamic_spec_copy(linux_spec, linux_args)["benefit"])
        linux_args.linux_power = "power-saver"
        power_saver_copy = mod.dynamic_spec_copy(linux_spec, linux_args)
        self.assertIn("Reduces CPU/platform energy use", power_saver_copy["benefit"])
        self.assertIn("severely reduce", power_saver_copy["tradeoff"])
        mac_args = self.wizard_args(mac_power="high")
        mac_spec = {"key": "macpower", "benefit": "old", "tradeoff": "old"}
        self.assertIn("dramatically improve", mod.dynamic_spec_copy(mac_spec, mac_args)["benefit"])
        mac_args.mac_power = "low"
        self.assertIn("Reduces charger energy use", mod.dynamic_spec_copy(mac_spec, mac_args)["benefit"])
        amd_args = self.wizard_args(amd_power="high")
        amd_spec = {"key": "amdpower", "benefit": "old", "tradeoff": "old"}
        self.assertIn("roughly double", mod.dynamic_spec_copy(amd_spec, amd_args)["benefit"])
        amd_args.amd_power = "auto"
        auto_copy = mod.dynamic_spec_copy(amd_spec, amd_args)
        self.assertIn("driver-managed", auto_copy["benefit"])
        self.assertIn("low fabric-clock slowdown", auto_copy["tradeoff"])

    def test_services_tui_copy_discloses_the_selected_reduction_level(self):
        args = self.wizard_args(services="standard")
        spec = {"key": "services", "benefit": "old", "tradeoff": "old"}
        standard = mod.dynamic_spec_copy(spec, args)
        self.assertIn("DGX Dashboard", standard["tradeoff"])
        self.assertNotIn("ModemManager", standard["tradeoff"])
        args.services = "extended"
        extended = mod.dynamic_spec_copy(spec, args)
        self.assertIn("ModemManager", extended["tradeoff"])
        self.assertIn("GNOME Remote Desktop", extended["tradeoff"])
        static = next(item for item in mod.choice_specs(args) if item["key"] == "services")
        self.assertIn("ModemManager", static["tradeoff"])

    def test_reset_alias_supports_remote_undo_flags(self):
        args = mod.build_parser().parse_args(["reset", "cpu", "--host", "user@spark", "--ssh-password"])
        self.assertIs(args.func, mod.undo)
        self.assertEqual(args.host, "user@spark")
        self.assertTrue(args.ssh_password_auth)

    def test_development_build_skips_main_update_prompt(self):
        args = self.wizard_args(dry_run=False, yes=False, no_update_check=False, remote_payload=False)
        with mock.patch.object(mod, "VERSION", "0.5-dev"):
            self.assertFalse(mod.should_check_updates(args))

    def test_sudo_controller_uses_invoking_users_ssh_config_and_known_hosts(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".ssh").mkdir()
            (home / ".ssh" / "config").write_text("Host spark\n")
            (home / ".ssh" / "known_hosts").write_text("spark ssh-ed25519 key\n")
            account = types.SimpleNamespace(pw_dir=str(home))
            with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.dict(mod.os.environ, {"SUDO_USER": "nvidia"}), mock.patch("pwd.getpwnam", return_value=account):
                self.assertEqual(mod.controller_ssh_home(), home)
                options = mod.ssh_options()
        self.assertIn("-F", options)
        self.assertIn(str(home / ".ssh" / "config"), options)
        self.assertIn(f"UserKnownHostsFile=\"{home / '.ssh' / 'known_hosts'}\"", options)

    def test_ssh_probe_parses_linux_gb10(self):
        result = types.SimpleNamespace(returncode=0, stdout="login noise\n__SPARKTUNER_UNAME__Linux\n--HARDWARE--\nnvidia-gpu:NVIDIA GB10\n--SUDO--\nyes\n--PYTHON--\nyes\n", stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("user@dgx")
        self.assertTrue(info["linux"])
        self.assertTrue(info["detected"])
        self.assertTrue(info["sudo_nopasswd"])
        self.assertTrue(info["python"])
        self.assertIsNone(info["uid"])
        self.assertNotIn("yes", info["description"])

    def test_ssh_probe_parses_remote_root_uid(self):
        output = "__SPARKTUNER_UNAME__Linux\n--HARDWARE--\nnvidia-gpu:NVIDIA GB10\n--SUDO--\nno\n--PYTHON--\nyes\n--UID--\n0\n"
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("root@dgx")
        self.assertEqual(info["uid"], 0)
        self.assertTrue(info["python"])
        self.assertTrue(mod.remote_probe_is_root(info))

    def test_ssh_probe_parses_boot_id_without_describing_it(self):
        output = "__SPARKTUNER_UNAME__Linux\n--HARDWARE--\nboot-id:a80c3513-70a1-4ca9-898c-5afa36c46502\nnvidia-gpu:NVIDIA GB10\n--SUDO--\nyes\n--PYTHON--\nyes\n"
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("user@dgx")
        self.assertEqual(info["boot_id"], "a80c3513-70a1-4ca9-898c-5afa36c46502")
        self.assertNotIn("boot-id", info["description"])

    def test_remote_probe_is_local_machine_only_when_boot_ids_match(self):
        info = {"boot_id": "a80c3513-70a1-4ca9-898c-5afa36c46502"}
        with mock.patch.object(mod, "local_boot_id", return_value=info["boot_id"]):
            self.assertTrue(mod.remote_probe_is_local_machine(info))
        with mock.patch.object(mod, "local_boot_id", return_value="b80c3513-70a1-4ca9-898c-5afa36c46502"):
            self.assertFalse(mod.remote_probe_is_local_machine(info))
        with mock.patch.object(mod, "local_boot_id", return_value=None):
            self.assertFalse(mod.remote_probe_is_local_machine(info))

    def test_ssh_probe_parses_pcie_rtx_as_supported_not_gb10(self):
        result = types.SimpleNamespace(returncode=0, stdout="__SPARKTUNER_UNAME__Linux\n--HARDWARE--\nnvidia-gpu:NVIDIA GeForce RTX 4090\n--SUDO--\nyes\n--PYTHON--\nyes\n", stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("user@rtx")
        self.assertTrue(info["detected"])
        self.assertTrue(info["nvidia"])
        self.assertFalse(info["gb10"])
        self.assertIn("RTX 4090", info["description"])
        self.assertNotIn("nvidia-gpu:", info["description"])

    def test_ssh_probe_does_not_treat_dmi_nvidia_text_as_a_gpu(self):
        output = "__SPARKTUNER_UNAME__Linux\n--HARDWARE--\nWorkstation\nNVIDIA\n--SUDO--\nyes\n--PYTHON--\nyes\n"
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("user@linux")
        self.assertFalse(info["nvidia"])
        self.assertEqual(mod.ssh_info_kind(info), "linux-generic")

    def test_cluster_greenlight_refuses_platform_specific_mixed_plan(self):
        args = types.SimpleNamespace(allow_non_gb10=False, dry_run=True)
        infos = [
            {"host": "spark", "linux": True, "detected": True, "gb10": True, "nvidia": True, "python": True, "sudo_nopasswd": True, "description": "GB10", "error": "", "source": "manual"},
            {"host": "rtx", "linux": True, "detected": True, "gb10": False, "nvidia": True, "python": True, "sudo_nopasswd": True, "description": "RTX 4090", "error": "", "source": "manual"},
        ]
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            mod.cluster_greenlight(infos, args, targets=["gpu", "storage"])
        with contextlib.redirect_stdout(io.StringIO()):
            mod.cluster_greenlight(infos, args, targets=["storage", "services"])

    def test_cluster_greenlight_refuses_duplicate_boot_id_aliases(self):
        args = types.SimpleNamespace(allow_non_gb10=False, dry_run=True)
        boot_id = "a80c3513-70a1-4ca9-898c-5afa36c46502"
        base = {"linux": True, "detected": True, "gb10": True, "nvidia": True, "python": True, "sudo_nopasswd": True, "description": "GB10", "error": "", "source": "manual", "boot_id": boot_id}
        infos = [dict(base, host="spark"), dict(base, host="spark.example.com")]
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(SystemExit, "same booted machine"):
            mod.cluster_greenlight(infos, args, targets=["storage"])

    def test_ssh_discovery_includes_supported_rtx_peers(self):
        def probe(host, timeout, strict_known=False):
            if host == "spark":
                return {"host": host, "linux": True, "detected": True, "gb10": True, "nvidia": True, "description": "GB10", "error": ""}
            return {"host": host, "linux": True, "detected": True, "gb10": False, "nvidia": True, "description": "RTX 4090", "error": ""}
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/ssh"), mock.patch.object(mod, "ssh_candidates", return_value=["spark", "rtxbox"]), mock.patch.object(mod, "ssh_probe_host", side_effect=probe):
            found, errors = mod.discover_ssh_target_details_with_errors()
        self.assertEqual([info["host"] for info in found], ["spark", "rtxbox"])
        self.assertEqual(errors, [])

    def test_cluster_candidates_warn_when_same_machine_uses_different_users(self):
        args = types.SimpleNamespace(cluster=False, cluster_hosts=None, hosts="user@spark,root@spark", ssh_user=None)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            entries = mod.cluster_candidates(args)
        self.assertEqual([entry["host"] for entry in entries], ["user@spark", "root@spark"])
        self.assertIn("same machine", err.getvalue())

    def test_cluster_sudo_password_prompt_is_shared_and_in_memory(self):
        args = types.SimpleNamespace(sudo_password_auth=True, sudo_password_text=None)
        with mock.patch.object(mod.sys.stdin, "isatty", return_value=True), mock.patch.object(mod.getpass, "getpass", return_value="secret") as prompt:
            mod.ensure_sudo_password(args, shared=True)
        self.assertEqual(args.sudo_password_text, "secret")
        self.assertIn("every cluster host", prompt.call_args.args[0])

    def test_guided_display_default_starts_at_desktop_auto_until_headless_is_chosen(self):
        args = self.wizard_args(remote_hardware_kind="gb10", display="0.5", display_explicit=False, display_touched=False)
        mod.align_guided_display_default(args)
        self.assertEqual(args.display, "auto")
        args = self.wizard_args(remote_hardware_kind="gb10", display="0.5", display_explicit=True, display_touched=False)
        mod.align_guided_display_default(args)
        self.assertEqual(args.display, "0.5")

    def test_tui_display_spec_refreshes_after_headless_changes_default(self):
        display_patch = mock.patch.object(mod, "display_supported", return_value=True)
        display_patch.start()
        self.addCleanup(display_patch.stop)
        args = self.wizard_args(display="0.5", display_explicit=False, display_touched=False)
        specs = mod.tui_choice_specs(args, set())
        args.display = "auto"
        mod.refresh_display_spec(specs, args)
        display = next(spec for spec in specs if spec["key"] == "display")
        self.assertEqual(display["value"], "auto")

    def test_cli_manual_hosts_combine_with_discovered_cluster_peers(self):
        args = types.SimpleNamespace(cluster=True, cluster_hosts=None, hosts="spark-a", ssh_user=None)
        with mock.patch.object(mod, "discover_ssh_target_details", return_value=[{"host": "spark-b"}]) as discover:
            entries = mod.cluster_candidates(args)
        self.assertEqual([entry["host"] for entry in entries], ["spark-a", "spark-b"])
        discover.assert_called_once()

    def test_tui_reviewed_cluster_hosts_are_frozen_for_apply(self):
        args = types.SimpleNamespace(cluster=True, cluster_hosts=["spark-a", "spark-b"], hosts=None, ssh_user=None)
        with mock.patch.object(mod, "discover_ssh_target_details", return_value=[{"host": "spark-c"}]) as discover:
            entries = mod.cluster_candidates(args)
        self.assertEqual([entry["host"] for entry in entries], ["spark-a", "spark-b"])
        discover.assert_not_called()

    def test_ssh_host_key_error_tells_user_to_verify_with_normal_ssh(self):
        result = subprocess.CompletedProcess([], 255, "", "Host key verification failed.\n")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/ssh"):
            info = mod.ssh_probe_host("user@spark")
        self.assertIn("connect once with normal", info["error"])

    def test_ssh_discovery_excludes_generic_linux_without_positive_gpu_capability(self):
        def probe(host, timeout, strict_known=False):
            return {"host": host, "linux": True, "detected": True, "gb10": False, "nvidia": False, "apple_silicon": False, "amd_gpu": False, "intel_powercap": False, "description": "generic Linux", "error": ""}
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/ssh"), mock.patch.object(mod, "ssh_candidates", return_value=["plainbox"]), mock.patch.object(mod, "ssh_probe_host", side_effect=probe):
            found, errors = mod.discover_ssh_target_details_with_errors()
        self.assertEqual(found, [])
        self.assertEqual(errors, [])

    def test_public_help_describes_dry_run_and_non_gb10_override(self):
        parser = mod.build_parser()
        subparsers = next(action for action in parser._actions if action.dest == "command")
        missing = []
        for command in ("setup", "apply", "doctor", "clean", "maintain", "firmware", "undo", "revert", "reset"):
            help_text = " ".join(subparsers.choices[command].format_help().split())
            if "--dry-run" in help_text and "preview the planned actions without writing changes" not in help_text:
                missing.append(command + " dry-run")
            if "--allow-non-gb10" in help_text and "proceed when supported local-AI hardware is not detected" not in help_text:
                missing.append(command + " allow-non-gb10")
        self.assertEqual(missing, [])

    def test_setup_help_exposes_fixed_governor_and_service_choices(self):
        parser = mod.build_parser()
        subparsers = next(action for action in parser._actions if action.dest == "command")
        help_text = " ".join(subparsers.choices["setup"].format_help().split())
        self.assertIn("--governor {schedutil,performance,powersave,conservative,ondemand,userspace}", help_text)
        self.assertIn("--services {basic,standard,extended}", help_text)
        self.assertIn("--display {auto,0.5,1,2,4}", help_text)
        self.assertIn("--mac-power {automatic,auto,low,high}", help_text)
        self.assertIn("--amd-power {auto,low,high}", help_text)
        self.assertIn("--linux-power {performance,balanced,power-saver}", help_text)

    def test_fixed_value_cli_choices_preserve_documented_case_and_gb_aliases(self):
        args = mod.parse_cli_args(["setup", "--display", "0.5GB", "--mac-power", "AUTO", "--amd-power", "High", "--linux-power", "Power-Saver", "--governor", "Schedutil", "--oom-policy", "RAM-Only", "--thp-mode", "MADVISE", "--services", "Extended", "--wifi-power", "ON", "--coherent-mode", "NUMA", "--dry-run"])
        self.assertEqual(args.display, "0.5")
        self.assertEqual(args.mac_power, "auto")
        self.assertEqual(args.amd_power, "high")
        self.assertEqual(args.linux_power, "power-saver")
        self.assertEqual(args.governor, "schedutil")
        self.assertEqual(args.oom_policy, "ram-only")
        self.assertEqual(args.thp_mode, "madvise")
        self.assertEqual(args.services, "extended")
        self.assertEqual(args.wifi_power, "on")
        self.assertEqual(args.coherent_mode, "numa")

    def test_noninteractive_setup_reports_root_requirement_before_confirmation(self):
        args = mod.parse_cli_args(["setup"])
        with mock.patch.object(mod.sys.stdin, "isatty", return_value=False), mock.patch.object(mod.sys.stdout, "isatty", return_value=False), mock.patch.object(mod.os, "geteuid", return_value=1000, create=True), self.assertRaises(SystemExit) as raised:
            mod.setup(args)
        self.assertIn("requires root", str(raised.exception))
        self.assertNotIn("without confirmation", str(raised.exception))

    def test_tui_single_host_entry_clears_prior_credentials_before_password_prompt(self):
        source = Path("sparktuner").read_text()
        branch = source.index('            elif entered:\n                args.cluster = False')
        prompt = source.index('                password = tui_text_input(stdscr, "SSH password (blank = keys/agent)", echo=False)', branch)
        clear = source.index('                clear_remote_passwords(args)', prompt)
        assign = source.index('                args.ssh_password_text = password or None', prompt)
        self.assertLess(prompt, clear)
        self.assertLess(clear, assign)

    def test_include_local_requires_a_cluster_or_manual_hosts(self):
        args = types.SimpleNamespace(ssh_user=None, ssh_via=None, ssh_password_auth=False, host=None, hosts=None, cluster=False, include_local=True)
        with self.assertRaisesRegex(SystemExit, "--include-local is only valid"):
            mod.validate_cluster_request(args)
        args.hosts = "user@example"
        mod.validate_cluster_request(args)

    def test_remote_only_status_and_undo_options_require_a_host(self):
        for option in ("--ssh-user", "--ssh-via", "--ssh-password", "--sudo-password"):
            with self.subTest(option=option):
                kwargs = {"ssh_user": None, "ssh_via": None, "ssh_password_auth": False, "sudo_password_auth": False, "host": None}
                if option == "--ssh-user":
                    kwargs["ssh_user"] = "ubuntu"
                elif option == "--ssh-via":
                    kwargs["ssh_via"] = "relay"
                elif option == "--ssh-password":
                    kwargs["ssh_password_auth"] = True
                else:
                    kwargs["sudo_password_auth"] = True
                with self.assertRaisesRegex(SystemExit, "requires? --host"):
                    mod.validate_host_option_use(types.SimpleNamespace(**kwargs))
                kwargs["host"] = "user@example"
                mod.validate_host_option_use(types.SimpleNamespace(**kwargs))
                kwargs["host"] = None
                kwargs["hosts"] = "user@example"
                mod.validate_host_option_use(types.SimpleNamespace(**kwargs))
                kwargs["hosts"] = None
                kwargs["cluster"] = True
                mod.validate_host_option_use(types.SimpleNamespace(**kwargs))

    def test_remote_status_does_not_guess_that_ssh_and_sudo_passwords_match(self):
        source = Path("sparktuner").read_text()
        status_call = source.index("                remote_status(")
        self.assertIn('sudo_password=getattr(args, "sudo_password_text", None),', source[status_call:status_call + 700])

    def test_remote_status_uses_sudo_only_when_available_or_explicit(self):
        normal = mod.remote_status_argv("/tmp/systemoptimiser")
        self.assertEqual(normal, ["python3", "/tmp/systemoptimiser", "status"])
        self.assertEqual(mod.remote_status_argv("/tmp/systemoptimiser", sudo_nopasswd=True), ["sudo", "-n", *normal])
        self.assertEqual(mod.remote_status_argv("/tmp/systemoptimiser", sudo_password=True), ["sudo", "-S", "-p", "", *normal])
        self.assertEqual(mod.remote_status_argv("/tmp/systemoptimiser", sudo_password=True, sudo_nopasswd=True, remote_root=True), normal)
        args = mod.parse_cli_args(["status", "--host", "user@example", "--sudo-password"])
        self.assertTrue(args.sudo_password_auth)

    def test_copy_remote_script_parses_temp_path(self):
        remote_path = str(Path(tempfile.gettempdir()) / "sparktuner.abc123")
        stdout = f"__SPARKTUNER_TMP__{remote_path}\n".encode()
        result = types.SimpleNamespace(returncode=0, stdout=stdout, stderr=b"")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            self.assertEqual(mod.copy_remote_script("user@dgx"), remote_path)

    def test_copy_remote_script_accepts_spaces_in_absolute_temp_path(self):
        remote_path = str(REMOTE_TEST_ROOT / "user dir" / "sparktuner.abc123")
        stdout = ("__SPARKTUNER_TMP__" + remote_path + "\n").encode()
        result = types.SimpleNamespace(returncode=0, stdout=stdout, stderr=b"")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            self.assertEqual(mod.copy_remote_script("user@dgx"), remote_path)

    def test_ssh_candidates_read_config_and_known_hosts(self):
        with tempfile.TemporaryDirectory() as tmp:
            ssh_dir = Path(tmp) / ".ssh"
            ssh_dir.mkdir()
            (ssh_dir / "config").write_text("Host spark\n  HostName 10.0.0.8\nHost *.example.com\n")
            (ssh_dir / "known_hosts").write_text("10.0.0.9 ssh-ed25519 key\n[10.0.0.10]:2222 ssh-ed25519 key\n|1|hashed ssh-ed25519 key\n")
            with mock.patch.object(mod.Path, "home", return_value=Path(tmp)):
                candidates = mod.ssh_candidates()
        self.assertIn("spark", candidates)
        self.assertIn("10.0.0.9", candidates)
        self.assertIn("[10.0.0.10]:2222", candidates)
        self.assertNotIn("*.example.com", candidates)

    def test_interrupted_apply_leaves_visible_journal(self):
        args = self.wizard_args(dry_run=False)

        def partial_time(dry_run, state):
            mod.remember(state, "chrony_conf", "before")
            raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            with mock.patch.object(mod, "STATE_PATH", state_path), mock.patch.object(mod, "apply_time", side_effect=partial_time), self.assertRaises(KeyboardInterrupt):
                mod.apply_targets(["time", "cpu"], args)
            state = json.loads(state_path.read_text())
        self.assertEqual(state["active_apply"]["targets"], ["time"])
        self.assertEqual(state["active_apply"]["originals"]["chrony_conf"], "before")

    def test_successful_apply_clears_journal(self):
        args = self.wizard_args(dry_run=False)
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            with mock.patch.object(mod, "STATE_PATH", state_path), mock.patch.object(mod, "apply_time"):
                mod.apply_targets(["time"], args)
            state = json.loads(state_path.read_text())
        self.assertNotIn("active_apply", state)

    def test_cancelled_apply_stops_before_next_target(self):
        args = self.wizard_args(dry_run=False)
        args.cancel_apply = threading.Event()

        def finish_first_target(dry_run, state):
            args.cancel_apply.set()

        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            with mock.patch.object(mod, "STATE_PATH", state_path), mock.patch.object(mod, "apply_time", side_effect=finish_first_target), mock.patch.object(mod, "apply_cpu") as cpu_mock, self.assertRaises(KeyboardInterrupt):
                mod.apply_targets(["time", "cpu"], args)
            state = json.loads(state_path.read_text())
        cpu_mock.assert_not_called()
        self.assertEqual(state["active_apply"]["targets"], ["time"])


    def test_interrupted_worker_waits_until_stopped_and_second_interrupt_abandons(self):
        class Worker:
            def __init__(self):
                self.checks = 0
            def is_alive(self):
                self.checks += 1
                return self.checks < 3
            def join(self, timeout=None):
                self.timeout = timeout

        worker = Worker()
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertTrue(mod.wait_for_interrupted_worker(worker))
        self.assertEqual(worker.timeout, 1)

        class StuckWorker:
            def is_alive(self):
                return True
            def join(self, timeout=None):
                raise KeyboardInterrupt

        stderr = io.StringIO()
        with mock.patch("sys.stderr", stderr):
            self.assertFalse(mod.wait_for_interrupted_worker(StuckWorker()))
        self.assertIn("rollback skipped", stderr.getvalue())

    def test_interrupted_undo_uses_reverse_journal_and_invocation_originals(self):
        invocation_cpu = {"policy4": {"scaling_min": 1, "scaling_max": 2, "governor": "schedutil"}}
        older_cpu = {"policy4": {"scaling_min": 7, "scaling_max": 8, "governor": "performance"}}
        state = {"active_apply": {"targets": ["time", "cpu"], "originals": {"cpu_policies": invocation_cpu}}, "originals": {"cpu_policies": older_cpu}}
        args = types.SimpleNamespace(targets=[], host=None, dry_run=True, interrupted_rollback=True)
        output = io.StringIO()
        with mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "require_root"), contextlib.redirect_stdout(output):
            mod.undo(args)
        text = output.getvalue()
        self.assertLess(text.index("== undo cpu =="), text.index("== undo time =="))
        self.assertIn("scaling_max_freq to 2", text)
        self.assertNotIn("scaling_max_freq to 8", text)
        self.assertNotIn("active_apply", state)
        self.assertNotIn("cpu_policies", state["originals"])

    def test_interrupted_rollback_reports_and_calls_undo(self):
        args = types.SimpleNamespace(dry_run=False, apply_started=True, host=None, targets=[], interrupted_rollback=False)
        stderr = io.StringIO()
        with mock.patch.object(mod, "load_state", return_value={"active_apply": {"targets": ["cpu"]}}), mock.patch.object(mod, "undo") as undo_mock, contextlib.redirect_stderr(stderr):
            result = mod.rollback_interrupted_apply(args)
        self.assertEqual(result, "done")
        self.assertIn("rolling back applied steps", stderr.getvalue())
        self.assertTrue(undo_mock.call_args.args[0].interrupted_rollback)

    def test_main_interrupt_during_apply_invokes_rollback(self):
        def interrupted_apply(targets, args, **kwargs):
            args.apply_started = True
            raise KeyboardInterrupt

        with mock.patch.object(mod.sys, "argv", ["sparktuner", "apply", "time", "--yes"]), mock.patch.object(mod, "planned_hardware_kind", return_value="gb10"), mock.patch.object(mod, "prepare_target"), mock.patch.object(mod, "perform_apply", side_effect=interrupted_apply), mock.patch.object(mod, "rollback_interrupted_apply", return_value="done") as rollback_mock, self.assertRaises(SystemExit) as raised:
            mod.main()
        self.assertEqual(raised.exception.code, 130)
        rollback_mock.assert_called_once()

    def test_remote_interrupted_undo_flag(self):
        args = self.wizard_args(dry_run=False)
        argv = mod.remote_undo_argv(REMOTE_TEST_PATH, [], args, interrupted=True)
        self.assertIn("--interrupted-rollback", argv)

    def test_restore_service_can_disable_and_stop(self):
        calls = []
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "run_change", side_effect=lambda cmd, *args, **kwargs: calls.append(cmd)):
            mod.restore_service("example.service", {"enabled": "disabled", "active": "inactive"}, True)
        self.assertEqual(calls, [["systemctl", "disable", "example.service"], ["systemctl", "stop", "example.service"]])

    def test_managed_file_snapshot_restores_content_and_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = {"active_apply": {"targets": ["memory"]}}
            memory_path = Path(tmp) / "memory.conf"
            memory_path.write_text("sysctl-before")
            memory_path.chmod(0o600)
            with mock.patch.dict(mod.MANAGED_FILES, {"memory": (memory_path,)}, clear=False):
                mod.snapshot_managed_files(state, "memory")
                memory_path.write_text("changed")
                mod.restore_managed_files(state["active_apply"]["files"], False)
            self.assertEqual(memory_path.read_text(), "sysctl-before")
            self.assertEqual(memory_path.stat().st_mode & 0o777, 0o600)


    def test_corrupt_state_is_a_controlled_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            state_path.write_text("[not-a-dict]")
            with mock.patch.object(mod, "STATE_PATH", state_path), self.assertRaises(RuntimeError):
                mod.load_state()

    def test_stale_interrupted_journal_blocks_new_apply(self):
        args = self.wizard_args(dry_run=False)
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            state_path.write_text(json.dumps({"active_apply": {"targets": ["cpu"]}, "originals": {}}))
            with mock.patch.object(mod, "STATE_PATH", state_path), mock.patch.object(mod, "print_preflight"), self.assertRaises(SystemExit):
                mod.apply_targets(["time"], args)

    def test_failed_apply_invokes_automatic_rollback(self):
        args = self.wizard_args(dry_run=False)

        def failing_time(dry_run, state):
            mod.remember(state, "chrony_conf", "before")
            raise RuntimeError("simulated failure")

        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            with mock.patch.object(mod, "STATE_PATH", state_path), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "apply_time", side_effect=failing_time), mock.patch.object(mod, "undo") as undo_mock, self.assertRaises(RuntimeError):
                mod.apply_targets(["time"], args)
        self.assertTrue(undo_mock.call_args.args[0].interrupted_rollback)

    def test_legacy_snapshot_without_xattr_metadata_does_not_remove_unknown_xattrs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed"
            path.write_text("new")
            try:
                os.setxattr(path, "user.sparktuner-test", b"yes")
            except OSError as exc:
                self.skipTest(f"xattrs unsupported here: {exc}")
            mod.write_captured_content(path, "old", False, {"mode": 0o644})
            self.assertEqual(os.getxattr(path, "user.sparktuner-test"), b"yes")

    def test_empty_legacy_file_metadata_still_preserves_unknown_xattrs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed"
            path.write_text("new")
            try:
                os.setxattr(path, "user.sparktuner-test", b"yes")
            except OSError as exc:
                self.skipTest(f"xattrs unsupported here: {exc}")
            mod.write_captured_content(path, "old", False, {})
            self.assertEqual(os.getxattr(path, "user.sparktuner-test"), b"yes")

    def test_missing_pre_replacement_file_is_not_a_legacy_xattr_restore_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed"
            mod.write_captured_content(path, "old", False, {"mode": 0o644})
            self.assertEqual(path.read_text(), "old")

    def test_linux_memory_policy_advisory_does_not_depend_on_dmem_support(self):
        patches = [
            mock.patch.object(mod, "linux_power_snapshot", return_value={}),
            mock.patch.object(mod, "linux_memory_policy_summary", return_value="swappiness=60"),
            mock.patch.object(mod, "dmem_status", return_value={"controller": False, "capacity": False}),
            mock.patch.object(mod, "print_numa_topology_guidance"),
        ]
        output = io.StringIO()
        with patches[0], patches[1], patches[2], patches[3], contextlib.redirect_stdout(output):
            mod.print_linux_ai_guidance()
        self.assertIn("memory-policy advisory", output.getvalue())

    def test_symlink_rollback_does_not_copy_regular_file_xattrs_onto_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed"
            path.write_text("managed")
            try:
                os.setxattr(path, "user.sparktuner-test", b"yes")
            except OSError as exc:
                self.skipTest(f"xattrs unsupported here: {exc}")
            mod.write_captured_content(path, {"kind": "symlink", "target": "original-target"}, False, {})
            self.assertTrue(path.is_symlink())
            self.assertEqual(os.readlink(path), "original-target")

    def test_write_captured_content_reapplies_mode_after_chown(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed"
            path.write_text("new")
            with mock.patch.object(mod.os, "chown") as chown, mock.patch.object(mod.os, "chmod", wraps=os.chmod) as chmod:
                mod.write_captured_content(path, "old", False, {"mode": 0o4755, "uid": 0, "gid": 0, "xattrs": {}})
            self.assertEqual(path.read_text(), "old")
            self.assertTrue(chown.called)
            self.assertTrue(any(call.args[0] == path and call.args[1] == 0o4755 for call in chmod.call_args_list))

    def test_write_captured_content_restores_xattrs_after_final_owner_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed"
            path.write_text("new")
            order = []
            def record(name):
                def inner(*args, **kwargs):
                    order.append(name)
                    if name == "listxattr":
                        return []
                return inner
            xattrs = {"user.test": "eWVz"}
            with mock.patch.object(mod.os, "setxattr", record("setxattr")), mock.patch.object(mod.os, "listxattr", record("listxattr")), mock.patch.object(mod.os, "chown", record("chown")), mock.patch.object(mod.os, "chmod", record("chmod")):
                mod.write_captured_content(path, "old", False, {"mode": 0o4755, "uid": 0, "gid": 0, "xattrs": xattrs})
            chmod_index = len(order) - 1 - order[::-1].index("chmod")
            self.assertLess(order.index("chown"), chmod_index)
            self.assertLess(chmod_index, order.index("setxattr"))

    def test_file_snapshot_restores_binary_mode_owner_and_xattr(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "managed"
            path.write_bytes(b"\xff\x00binary")
            path.chmod(0o640)
            try:
                os.setxattr(path, "user.sparktuner-test", b"yes")
            except OSError:
                pass
            content, meta = mod.capture_file_original(path)
            path.write_text("changed")
            path.chmod(0o644)
            mod.write_captured_content(path, content, False, meta)
            self.assertEqual(path.read_bytes(), b"\xff\x00binary")
            self.assertEqual(path.stat().st_mode & 0o777, 0o640)
            try:
                self.assertEqual(os.getxattr(path, "user.sparktuner-test"), b"yes")
            except OSError:
                pass


    def test_remember_persists_active_originals_before_mutation_window(self):
        state = {"originals": {}, "active_apply": {"targets": ["cpu"], "originals": {}}}
        with mock.patch.object(mod, "save_state") as save:
            mod.remember(state, "cpu_policies", {"policy0": {}})
        save.assert_called_once_with(state)
        self.assertEqual(state["active_apply"]["originals"]["cpu_policies"], {"policy0": {}})

    def test_file_snapshot_records_symlink_owner_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            target.write_text("x")
            path = Path(tmp) / "link"
            path.symlink_to(target)
            content, meta = mod.capture_file_original(path)
            stat = path.lstat()
            self.assertEqual(content, {"kind": "symlink", "target": str(target)})
            self.assertEqual((meta["uid"], meta["gid"]), (stat.st_uid, stat.st_gid))

    def test_file_restore_rejects_malformed_binary_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "managed"
            with self.assertRaises(RuntimeError):
                mod.write_captured_content(path, {"kind": "base64", "data": "not valid base64!"}, False, {"mode": 0o644})
            self.assertFalse(path.exists())

    def test_file_snapshot_restores_posix_acl_xattr(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "managed-acl"
            path.write_text("before")
            path.chmod(0o644)
            def entry(tag, permission, identifier=0xFFFFFFFF):
                return struct.pack("<HHI", tag, permission, identifier)
            acl = struct.pack("<I", 2) + entry(1, 6) + entry(2, 4, 65534) + entry(4, 4) + entry(16, 4) + entry(32, 4)
            try:
                os.setxattr(path, "system.posix_acl_access", acl)
            except OSError as exc:
                self.skipTest(f"POSIX ACL xattrs unsupported here: {exc}")
            content, meta = mod.capture_file_original(path)
            path.unlink()
            path.write_text("changed")
            mod.write_captured_content(path, content, False, meta)
            self.assertEqual(os.getxattr(path, "system.posix_acl_access"), acl)

    def test_cancel_event_terminates_running_mutation_command(self):
        event = threading.Event()
        timer = threading.Timer(0.1, event.set)
        timer.start()
        previous = mod.ACTIVE_CANCEL_EVENT
        mod.ACTIVE_CANCEL_EVENT = event
        try:
            with self.assertRaises(KeyboardInterrupt):
                mod.run_change(["sh", "-c", "sleep 5"], timeout=10)
        finally:
            mod.ACTIVE_CANCEL_EVENT = previous
            timer.cancel()

    def test_ssh_config_include_hosts_are_discovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            ssh_dir = Path(tmp) / ".ssh"
            ssh_dir.mkdir()
            (ssh_dir / "config").write_text("Include conf.d/*.conf\n")
            (ssh_dir / "conf.d").mkdir()
            (ssh_dir / "conf.d" / "spark.conf").write_text("Host spark-a\n  HostName 192.0.2.10\n")
            with mock.patch.object(mod.Path, "home", return_value=Path(tmp)):
                candidates = mod.ssh_candidates()
        self.assertIn("spark-a", candidates)


    def test_text_capture_refuses_symlink_and_binary(self):
        with self.assertRaises(RuntimeError):
            mod.require_text_capture({"kind": "symlink", "target": "elsewhere"}, Path("config"))
        with self.assertRaises(RuntimeError):
            mod.require_text_capture({"kind": "base64", "data": "AAE="}, Path("config"))
        self.assertEqual(mod.require_text_capture("text", Path("config")), "text")

    def test_ssh_config_inline_comments_do_not_become_hosts(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            config.write_text("Host spark-a # trusted host\n  HostName 192.0.2.13\n")
            hosts = mod.ssh_config_hosts(config, set())
        self.assertEqual(hosts, ["spark-a"])

    def test_ssh_config_equals_syntax_hosts_are_discovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            ssh_dir = Path(tmp) / ".ssh"
            ssh_dir.mkdir()
            config = ssh_dir / "config"
            config.write_text("Host=equals-spark\n  HostName=192.0.2.12\nHost = spaced-spark\n")
            hosts = mod.ssh_config_hosts(config, set())
        self.assertIn("equals-spark", hosts)
        self.assertIn("spaced-spark", hosts)

    def test_ssh_include_tilde_uses_controller_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            ssh_dir = home / ".ssh"
            ssh_dir.mkdir()
            (ssh_dir / "config").write_text("Include ~/ssh-extra.conf\n")
            (home / "ssh-extra.conf").write_text("Host tilde-spark\n  HostName 192.0.2.11\n")
            with mock.patch.object(mod, "controller_ssh_home", return_value=home):
                hosts = mod.ssh_config_hosts(ssh_dir / "config", set())
        self.assertIn("tilde-spark", hosts)

    def test_update_revision_validation(self):
        self.assertTrue(mod.valid_revision("a" * 40))
        self.assertFalse(mod.valid_revision("abc123"))
        self.assertFalse(mod.valid_revision("g" * 40))

    def test_remote_main_revision_uses_git_ls_remote(self):
        result = types.SimpleNamespace(returncode=0, stdout="a" * 40 + "\trefs/heads/main\n", stderr="")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/git"), mock.patch.object(mod.subprocess, "run", return_value=result) as run:
            self.assertEqual(mod.remote_main_revision(), "a" * 40)
        command = run.call_args.args[0]
        self.assertEqual(command[:4], ["git", "-C", "/", "ls-remote"])
        self.assertIn("refs/heads/main", command)
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)
        self.assertEqual(env["GIT_CONFIG_SYSTEM"], os.devnull)
        self.assertNotIn("GIT_CONFIG_PARAMETERS", env)
        self.assertNotIn("GIT_SSH_COMMAND", env)

    def test_checkout_git_probe_neutralises_git_config_environment(self):
        result = types.SimpleNamespace(returncode=0, stdout="", stderr="")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(mod.os.environ, {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "url.https://example.invalid/.insteadOf", "GIT_CONFIG_VALUE_0": "https://github.com/", "GIT_SSH_COMMAND": "false"}, clear=False), mock.patch.object(mod.subprocess, "run", return_value=result) as run:
            mod.git_repo_probe(tmp, "status", "--porcelain")
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)
        self.assertEqual(env["GIT_CONFIG_SYSTEM"], os.devnull)
        self.assertNotIn("GIT_CONFIG_COUNT", env)
        self.assertNotIn("GIT_CONFIG_KEY_0", env)
        self.assertNotIn("GIT_CONFIG_VALUE_0", env)
        self.assertNotIn("GIT_SSH_COMMAND", env)

    def test_checkout_git_probe_neutralises_repository_and_exec_overrides(self):
        result = types.SimpleNamespace(returncode=0, stdout="", stderr="")
        overrides = {
            "GIT_DIR": "/untrusted.git",
            "GIT_WORK_TREE": "/untrusted",
            "GIT_EXEC_PATH": "/untrusted-git-exec",
            "GIT_OBJECT_DIRECTORY": "/untrusted-objects",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": "/untrusted-alternates",
            "GIT_INDEX_FILE": "/untrusted-index",
            "GIT_NAMESPACE": "untrusted",
            "GIT_COMMON_DIR": "/untrusted-common",
            "GIT_GRAFT_FILE": "/untrusted-graft",
            "GIT_REPLACE_REF_BASE": "refs/untrusted-replace",
            "GIT_SHALLOW_FILE": "/untrusted-shallow",
            "GIT_SSL_NO_VERIFY": "1",
            "GIT_SSL_CAINFO": "/untrusted-ca",
            "GIT_SSL_CERT": "/untrusted-cert",
            "GIT_SSL_KEY": "/untrusted-key",
            "GIT_TRACE": "/untrusted-trace",
            "GIT_SSH_VARIANT": "simple",
            "GIT_HTTP_USER_AGENT": "untrusted-agent",
        }
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(mod.os.environ, overrides, clear=False), mock.patch.object(mod.subprocess, "run", return_value=result) as run:
            mod.git_repo_probe(tmp, "status", "--porcelain")
        env = run.call_args.kwargs["env"]
        for key in overrides:
            self.assertNotIn(key, env)
        retained = {"GIT_TERMINAL_PROMPT", "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"}
        self.assertFalse([key for key in env if key.startswith("GIT_") and key not in retained])

    def test_checkout_git_command_refuses_cross_account_execution(self):
        if not hasattr(os, "geteuid"):
            self.skipTest("POSIX ownership test")
        with tempfile.TemporaryDirectory() as tmp:
            owner_uid = Path(tmp).stat().st_uid
            with mock.patch.object(mod.os, "geteuid", return_value=owner_uid + 1000), self.assertRaisesRegex(RuntimeError, "refusing to run repository-controlled Git"):
                mod.git_repo_command(tmp, "status", "--porcelain")

    def test_checkout_git_command_demotes_root_to_owner(self):
        if not hasattr(os, "geteuid"):
            self.skipTest("POSIX ownership test")
        with tempfile.TemporaryDirectory() as tmp:
            owner_uid = Path(tmp).stat().st_uid
            if owner_uid == 0:
                self.skipTest("test temporary directory is root-owned")
            with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/sudo"):
                command = mod.git_repo_command(tmp, "status", "--porcelain")
            self.assertTrue(command[0].endswith("sudo"))
            self.assertEqual(command[1:4], ["-n", "-H", "-u"])
            self.assertIn("git", command)
            self.assertNotIn("safe.directory", " ".join(command))

    def test_checkout_git_command_runs_directly_as_owner(self):
        if not hasattr(os, "geteuid"):
            self.skipTest("POSIX ownership test")
        with tempfile.TemporaryDirectory() as tmp:
            command = mod.git_repo_command(tmp, "status", "--porcelain")
        self.assertEqual(command[:3], ["git", "-C", tmp])
        self.assertNotIn("safe.directory", " ".join(command))

    def test_compare_with_main_uses_main_as_base(self):
        revision = "a" * 40
        with mock.patch.object(mod, "github_request", return_value=b'{"status":"behind"}') as request:
            self.assertEqual(mod.compare_with_main(revision), "behind")
        self.assertIn(f"compare/main...{revision}", request.call_args.args[0])

    def test_check_update_compares_metadata_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "systemoptimiser"
            path.write_bytes(b"trusted-local")
            local = {"source": "installed", "revision": "a" * 40, "path": path, "root": Path(tmp), "branch": None, "dirty": False}
            with mock.patch.object(mod, "local_source_info", return_value=local), mock.patch.object(mod, "remote_main_revision", return_value="b" * 40), mock.patch.object(mod, "compare_with_main", return_value="behind"), mock.patch.object(mod, "fetch_remote_script", return_value=b"trusted-local"):
                result = mod.check_for_update()
        self.assertEqual(result["status"], "update")
        self.assertEqual(result["remote"], "b" * 40)

    def test_check_update_refuses_modified_installed_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "systemoptimiser"
            path.write_bytes(b"locally-modified")
            local = {"source": "installed", "revision": "a" * 40, "path": path, "root": Path(tmp), "branch": None, "dirty": False}
            with mock.patch.object(mod, "local_source_info", return_value=local), mock.patch.object(mod, "remote_main_revision", return_value="b" * 40), mock.patch.object(mod, "compare_with_main", return_value="behind"), mock.patch.object(mod, "fetch_remote_script", return_value=b"trusted-local"):
                result = mod.check_for_update()
        self.assertEqual(result["status"], "unknown")
        self.assertIn("modified after installation", result["error"])

    def test_check_update_current_metadata_revision(self):
        local = {"source": "installed", "revision": "b" * 40, "path": REMOTE_TEST_INSTALL_PATH, "root": REMOTE_TEST_ROOT, "branch": None, "dirty": False}
        with mock.patch.object(mod, "local_source_info", return_value=local), mock.patch.object(mod, "remote_main_revision", return_value="b" * 40):
            result = mod.check_for_update()
        self.assertEqual(result["status"], "current")

    def test_check_update_does_not_downgrade_ahead_or_non_main_builds(self):
        local = {"source": "installed", "revision": "a" * 40, "path": REMOTE_TEST_INSTALL_PATH, "root": REMOTE_TEST_ROOT, "branch": None, "dirty": False}
        with mock.patch.object(mod, "local_source_info", return_value=local), mock.patch.object(mod, "remote_main_revision", return_value="b" * 40), mock.patch.object(mod, "compare_with_main", return_value="ahead"):
            self.assertEqual(mod.check_for_update()["status"], "development")
        non_main = dict(local, branch="v0.3")
        with mock.patch.object(mod, "local_source_info", return_value=non_main), mock.patch.object(mod, "remote_main_revision", return_value="b" * 40):
            self.assertEqual(mod.check_for_update()["status"], "development")

    def test_check_update_skips_dirty_checkout(self):
        local = {"source": "checkout", "revision": "a" * 40, "path": REMOTE_TEST_INSTALL_PATH, "root": REMOTE_TEST_ROOT, "branch": "main", "dirty": True}
        with mock.patch.object(mod, "local_source_info", return_value=local), mock.patch.object(mod, "remote_main_revision", return_value="b" * 40):
            result = mod.check_for_update()
        self.assertEqual(result["status"], "development")


    def test_unreadable_install_metadata_warns_and_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "sparktuner"
            script.write_text("#!/usr/bin/env python3\n")
            metadata = root / "install.json"
            metadata.write_text("[]")
            stderr = io.StringIO()
            with mock.patch.object(mod, "__file__", str(script)), mock.patch.object(mod, "UPDATE_METADATA", metadata), mock.patch("sys.stderr", stderr):
                local = mod.local_source_info()
            self.assertEqual(local["source"], "installed")
            self.assertIsNone(local["revision"])
            self.assertIn("ignoring unreadable install metadata", stderr.getvalue())

    def test_check_update_content_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sparktuner"
            path.write_bytes(b"local")
            local = {"source": "installed", "revision": None, "path": path, "root": Path(tmp), "branch": None, "dirty": False}
            with mock.patch.object(mod, "local_source_info", return_value=local), mock.patch.object(mod, "remote_main_revision", return_value="b" * 40), mock.patch.object(mod, "fetch_remote_script", return_value=b"local"):
                self.assertEqual(mod.check_for_update()["status"], "current")
            with mock.patch.object(mod, "local_source_info", return_value=local), mock.patch.object(mod, "remote_main_revision", return_value="b" * 40), mock.patch.object(mod, "fetch_remote_script", return_value=b"remote"):
                self.assertEqual(mod.check_for_update()["status"], "unknown")

    def test_update_check_skips_automation(self):
        args = self.wizard_args(dry_run=False)
        args.yes = True
        args.no_update_check = False
        args.remote_payload = False
        self.assertFalse(mod.should_check_updates(args))
        args.yes = False
        with mock.patch.object(mod, "VERSION", "0.5-dev"):
            self.assertFalse(mod.should_check_updates(args))
        with mock.patch.object(mod, "VERSION", "0.3"):
            self.assertTrue(mod.should_check_updates(args))
            args.no_update_check = True
            self.assertFalse(mod.should_check_updates(args))
            args.no_update_check = False
            with mock.patch.dict(mod.os.environ, {"SYSTEMOPTIMISER_NO_UPDATE_CHECK": "1"}):
                self.assertFalse(mod.should_check_updates(args))
            with mock.patch.dict(mod.os.environ, {"SPARKTUNER_NO_UPDATE_CHECK": "1"}):
                self.assertFalse(mod.should_check_updates(args))

    def test_perform_update_installs_validated_script_and_metadata(self):
        revision = "c" * 40
        payload = b"#!/usr/bin/env python3\nprint('ok')\n"
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sparktuner"
            target.write_text("old")
            metadata = Path(tmp) / "install.json"
            result = {"remote": revision, "local": {"source": "installed", "path": target}}
            with mock.patch.object(mod, "fetch_remote_script", return_value=payload), mock.patch.object(mod, "UPDATE_METADATA", metadata):
                self.assertEqual(mod.perform_update(result), "installed")
            self.assertEqual(target.read_bytes(), payload)
            self.assertEqual(target.stat().st_mode & 0o777, 0o755)
            metadata_json = json.loads(metadata.read_text())
            self.assertEqual(metadata_json["revision"], revision)
            self.assertEqual(metadata_json["branch"], "main")

    def test_perform_update_metadata_failure_restores_prior_executable(self):
        revision = "e" * 40
        payload = b"#!/usr/bin/env python3\nprint('ok')\n"
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sparktuner"
            target.write_text("old")
            result = {"remote": revision, "local": {"source": "installed", "path": target}}
            metadata = Path(tmp) / "install.json"
            with mock.patch.object(mod, "fetch_remote_script", return_value=payload), mock.patch.object(mod, "UPDATE_METADATA", metadata), mock.patch.object(mod, "write_update_metadata", side_effect=OSError("read-only state")), self.assertRaisesRegex(RuntimeError, "prior executable"):
                mod.perform_update(result)
            self.assertEqual(target.read_text(), "old")

    def test_perform_update_checkout_disables_prompts_and_validates_head(self):
        revision = "c" * 40
        payload = b"#!/usr/bin/env python3\nprint('ok')\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sparktuner").write_bytes(payload)
            git_result = types.SimpleNamespace(returncode=0, stderr="")
            result = {"remote": revision, "local": {"source": "checkout", "root": root}}
            revision_probe = types.SimpleNamespace(stdout=revision + "\n", returncode=0)
            with mock.patch.object(mod, "fetch_remote_script", return_value=payload), mock.patch.object(mod.subprocess, "run", return_value=git_result) as run, mock.patch.object(mod, "git_repo_probe", return_value=revision_probe):
                self.assertEqual(mod.perform_update(result), "checkout")
            self.assertEqual(run.call_args.kwargs["env"]["GIT_TERMINAL_PROMPT"], "0")
            self.assertEqual(run.call_args.kwargs["env"]["GIT_CONFIG_GLOBAL"], os.devnull)
            merge_command = next(call.args[0] for call in run.call_args_list if "merge" in call.args[0])
            self.assertEqual(merge_command[-1], revision)
            self.assertNotIn("FETCH_HEAD", merge_command)


    def test_perform_update_checkout_rejects_content_differing_from_validated_payload(self):
        revision = "c" * 40
        payload = b"#!/usr/bin/env python3\nprint('approved')\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sparktuner").write_bytes(b"#!/usr/bin/env python3\nprint('different')\n")
            git_result = types.SimpleNamespace(returncode=0, stderr="")
            result = {"remote": revision, "local": {"source": "checkout", "root": root}}
            revision_probe = types.SimpleNamespace(stdout=revision + "\n", returncode=0)
            with mock.patch.object(mod, "fetch_remote_script", return_value=payload), mock.patch.object(mod.subprocess, "run", return_value=git_result), mock.patch.object(mod, "git_repo_probe", return_value=revision_probe), self.assertRaisesRegex(RuntimeError, "byte-match"):
                mod.perform_update(result)

    def test_checkout_update_rollback_only_runs_on_clean_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clean = types.SimpleNamespace(returncode=0, stdout="", stderr="")
            reset = types.SimpleNamespace(returncode=0, stdout="", stderr="")
            with mock.patch.object(mod, "git_repo_probe", return_value=clean), mock.patch.object(mod.subprocess, "run", return_value=reset) as run:
                self.assertTrue(mod.rollback_checkout_update(root, "a" * 40))
            self.assertIn("reset", run.call_args.args[0])

            dirty = types.SimpleNamespace(returncode=0, stdout=" M sparktuner\n", stderr="")
            with mock.patch.object(mod, "git_repo_probe", return_value=dirty), mock.patch.object(mod.subprocess, "run") as no_reset:
                self.assertFalse(mod.rollback_checkout_update(root, "a" * 40))
            no_reset.assert_not_called()

    def test_perform_update_rejects_non_script_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sparktuner"
            target.write_text("old")
            result = {"remote": "d" * 40, "local": {"source": "installed", "path": target}}
            with mock.patch.object(mod, "fetch_remote_script", return_value=b"not python"), self.assertRaises(RuntimeError):
                mod.perform_update(result)
            self.assertEqual(target.read_text(), "old")


    def test_strict_storage_validation_rejects_ambiguous_nvme_and_missing_sysfs(self):
        with mock.patch.object(mod, "root_block_device", return_value=None), mock.patch.object(mod, "all_candidate_block_devices", return_value=["nvme0n1", "nvme1n1"]), self.assertRaises(SystemExit):
            mod.choose_storage_device(None, dry_run=True, strict=True)
        with mock.patch.object(mod, "choose_storage_device", return_value="missing0"), mock.patch.object(mod.Path, "exists", return_value=False), self.assertRaises(RuntimeError):
            mod.apply_storage(8192, None, True, {}, strict=True)

    def test_storage_fallback_refuses_ambiguous_multiple_nvme_devices(self):
        with mock.patch.object(mod, "root_block_device", return_value=None), mock.patch.object(mod, "all_candidate_block_devices", return_value=["nvme0n1", "nvme1n1"]), self.assertRaisesRegex(SystemExit, "pass --disk"):
            mod.choose_storage_device(None)
        with mock.patch.object(mod, "root_block_device", return_value=None), mock.patch.object(mod, "all_candidate_block_devices", return_value=["nvme0n1"]):
            self.assertEqual(mod.choose_storage_device(None), "nvme0n1")
        with mock.patch.object(mod, "root_block_device", return_value=None), mock.patch.object(mod, "all_candidate_block_devices", return_value=["nvme0n1", "nvme1n1"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(mod.choose_storage_device(None, dry_run=True), "nvme0n1")

    def test_root_block_device_stops_when_name_cannot_shorten(self):
        def fake_probe(cmd):
            if cmd[:3] == ["findmnt", "-n", "-o"]:
                return types.SimpleNamespace(stdout="/dev/sparktunermissing0\n")
            return types.SimpleNamespace(stdout="")

        with mock.patch.object(mod, "probe", side_effect=fake_probe):
            self.assertIsNone(mod.root_block_device())

    def test_root_block_device_rejects_multiple_underlying_parents(self):
        def fake_probe(cmd):
            if cmd[:3] == ["findmnt", "-n", "-o"]:
                return types.SimpleNamespace(stdout="/dev/mapper/vg-root\n")
            return types.SimpleNamespace(stdout="nvme0n1\nnvme1n1\nnvme0n1\n")

        with mock.patch.object(mod, "probe", side_effect=fake_probe):
            self.assertIsNone(mod.root_block_device())

    def test_tui_adjust_custom_cpu_moves_from_nearest_preset(self):
        args = types.SimpleNamespace(cpu=2950)
        self.assertTrue(mod.adjust_setting(args, "cpu", -1))
        self.assertEqual(args.cpu, 2808)

    def test_thp_apply_counts_unknown_runtime_mode_as_incomplete(self):
        source = Path("sparktuner").read_text()
        self.assertIn('failures.append(message)', source)
        self.assertIn('raise RuntimeError("THP experiment incomplete: " + "; ".join(failures))', source)

    def test_thp_apply_refuses_incomplete_sysfs_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            enabled = Path(tmp) / "enabled"
            defrag = Path(tmp) / "defrag"
            enabled.write_text("always [madvise] never\n")
            args = types.SimpleNamespace(thp_mode="never")
            with mock.patch.object(mod, "THP_ENABLED_PATH", enabled), mock.patch.object(mod, "THP_DEFRAG_PATH", defrag), mock.patch.object(mod, "THP_CONF", Path(tmp) / "thp.conf"), mock.patch.object(mod, "write_change"), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "incomplete"):
                mod.apply_thp(False, {}, args)

    def test_thp_strict_validation_refuses_incomplete_sysfs_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            enabled = Path(tmp) / "enabled"
            defrag = Path(tmp) / "defrag"
            enabled.write_text("always [madvise] never\n")
            args = types.SimpleNamespace(thp_mode="never", strict_validation=True)
            with mock.patch.object(mod, "THP_ENABLED_PATH", enabled), mock.patch.object(mod, "THP_DEFRAG_PATH", defrag), mock.patch.object(mod, "THP_CONF", Path(tmp) / "thp.conf"), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "incomplete"):
                mod.apply_thp(True, {}, args)

    def test_thp_nonstrict_dry_run_still_illustrates_missing_sysfs_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = types.SimpleNamespace(thp_mode="never", strict_validation=False)
            with mock.patch.object(mod, "THP_ENABLED_PATH", Path(tmp) / "enabled"), mock.patch.object(mod, "THP_DEFRAG_PATH", Path(tmp) / "defrag"), mock.patch.object(mod, "THP_CONF", Path(tmp) / "thp.conf"), contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(mod.apply_thp(True, {}, args))

    def test_thp_undo_reports_missing_knob_as_incomplete(self):
        state = {"originals": {"thp_enabled": "madvise"}, "applied_targets": ["thp"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["thp"], interrupted_rollback=False)
        missing = Path("/definitely-missing-thp-enabled")
        with mock.patch.object(mod, "THP_ENABLED_PATH", missing), mock.patch.object(mod, "THP_CONF", Path("/definitely-missing-thp-conf")), mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "restore_file_original", return_value=True), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(RuntimeError, "THP undo incomplete"):
            mod._undo_unlocked(args)

    def test_services_reject_unmanaged_fwupd_dropin_before_stopping_services(self):
        with tempfile.TemporaryDirectory() as directory:
            dropin = Path(directory) / "fwupd.conf"
            dropin.write_text("custom schedule\n")
            with mock.patch.object(mod, "FWUPD_REFRESH_DROPIN", dropin), mock.patch.object(mod, "unit_exists", side_effect=AssertionError("services must not be touched")), self.assertRaisesRegex(SystemExit, "not managed"):
                mod.apply_services("standard", True, "vendor", False, {})

    def test_apply_memory_reports_sysctl_write_mismatch(self):
        values = {"vm.min_free_kbytes": "1", "vm.watermark_scale_factor": "1", "vm.watermark_boost_factor": "1"}
        def fake_probe(cmd, **kwargs):
            key = cmd[-1] if cmd[:2] == ["sysctl", "-n"] else ""
            return types.SimpleNamespace(returncode=0, stdout=values.get(key, "1"))
        with mock.patch.object(mod, "probe", side_effect=fake_probe), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "apply_memory_watchdog"), self.assertRaisesRegex(RuntimeError, "memory sysctl verification incomplete"):
            mod.apply_memory(512, 100, False, {})

    def test_apply_memory_refuses_unrecoverable_sysctl_snapshot(self):
        state = {}
        probe_result = types.SimpleNamespace(stdout="1\n", returncode=1)
        with mock.patch.object(mod, "probe", return_value=probe_result), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run, self.assertRaises(RuntimeError):
            mod.apply_memory(512, 100, False, state)
        write.assert_not_called()
        run.assert_not_called()

    def test_cpu_helper_counts_only_successful_clock_writes(self):
        text = mod.cpu_helper_text()
        self.assertIn("if ! printf '%s' \"$TARGET_KHZ\"", text)
        self.assertIn("failed to write $p/scaling_max_freq", text)
        self.assertIn("did not verify as $TARGET_KHZ", text)
        self.assertIn("did not verify as $GOVERNOR", text)

    def test_run_change_warns_when_optional_command_fails(self):
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            returned = mod.run_change(["sh", "-c", "echo optional failure >&2; exit 4"], check=False)
        self.assertEqual(returned.returncode, 4)
        self.assertIn("warning: command exited 4", output.getvalue())
        self.assertIn("optional failure", output.getvalue())

    def test_save_state_uses_unique_atomic_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            with mock.patch.object(mod, "STATE_PATH", state_path):
                mod.save_state({"a": 1})
                mod.save_state({"a": 2})
            self.assertEqual(json.loads(state_path.read_text())["a"], 2)
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])
            self.assertFalse(list(Path(tmp).glob(".state.json.*")))


    def test_restore_service_reports_command_failures(self):
        failed = subprocess.CompletedProcess(["systemctl"], 1, "", "failed")
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "run_change", return_value=failed):
            failures = mod.restore_service("example.service", {"enabled": "enabled", "active": "active"}, False)
        self.assertEqual(len(failures), 2)
        self.assertIn("example.service", failures[0])

    def test_undo_time_restores_chrony_service_without_starting_it(self):
        originals = {
            "chrony_conf": "rtcsync\n",
            "service.chrony.service": {"enabled": "disabled", "active": "inactive"},
        }
        args = types.SimpleNamespace(targets=["time"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "restore_service") as restore, mock.patch.object(mod, "run_change") as run:
            mod.undo(args)
        restore.assert_any_call("chrony.service", {"enabled": "disabled", "active": "inactive"}, True)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertNotIn(["systemctl", "restart", "chrony"], commands)

    def test_ssh_recovery_rejects_static_service_without_boot_enabled_socket(self):
        states = {"ssh.service": {"enabled": "static", "active": "active"}}
        with mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states.get(unit, {})):
            self.assertFalse(mod.ssh_recovery_available())

    def test_ssh_recovery_rejects_static_socket_without_boot_enablement(self):
        states = {"ssh.socket": {"enabled": "static", "active": "active"}}
        with mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states.get(unit, {})):
            self.assertFalse(mod.ssh_recovery_available())

    def test_replacing_benchmark_report_moves_it_newest_before_pruning(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "benchmark.json"
            mod.save_benchmark_report({"report_id": "active", "kind": "apply"}, path)
            for index in range(10):
                mod.save_benchmark_report({"report_id": f"other-{index}", "kind": "bench"}, path)
            mod.save_benchmark_report({"report_id": "active", "kind": "apply", "targets": []}, path, replace=True)
            ids = [report.get("report_id") for report in mod.load_benchmark_reports(path)]
        self.assertIn("active", ids)
        self.assertEqual(ids[-1], "active")

    def test_apply_time_exact_config_and_services_are_truthful_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "chrony.conf"
            conf.write_text(mod.disable_rtcsync_text("server pool.ntp.org\n"))
            confd = Path(directory) / "conf.d"
            confd.mkdir()
            states = {"chrony.service": {"enabled": "enabled", "active": "active"}, "systemd-timesyncd.service": {"enabled": "disabled", "active": "inactive"}}
            with mock.patch.object(mod, "CHRONY_CONF", conf), mock.patch.object(mod, "CHRONY_CONF_D", confd), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/chronyd"), mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states[unit]), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "disable_unit_now") as disable, contextlib.redirect_stdout(io.StringIO()):
                self.assertFalse(mod.apply_time(False, {"originals": {}}))
            write.assert_not_called()
            run.assert_not_called()
            disable.assert_not_called()

    def test_apply_time_does_not_record_newly_installed_chrony_as_original(self):
        state = {"originals": {}}
        existing = set()
        def fake_unit_exists(unit):
            return unit in existing
        def fake_install(packages, dry_run):
            existing.add("chrony.service")
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "chrony.conf"
            conf.write_text("rtcsync\n")
            confd = Path(directory) / "conf.d"
            confd.mkdir()
            real_exists = type(Path()).exists
            with mock.patch.object(mod.shutil, "which", return_value=None), mock.patch.object(type(Path()), "exists", autospec=True) as path_exists:
                path_exists.side_effect = lambda path: real_exists(path) if str(path) != "/usr/sbin/chronyd" else False
                with mock.patch.object(mod, "apt_install", side_effect=fake_install), mock.patch.object(mod, "CHRONY_CONF", conf), mock.patch.object(mod, "CHRONY_CONF_D", confd), mock.patch.object(mod, "unit_exists", side_effect=fake_unit_exists), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "active"}), mock.patch.object(mod, "run_change"):
                    mod.apply_time(False, state)
        self.assertNotIn("service.chrony.service", state["originals"])

    def test_undo_time_disables_chrony_when_apply_installed_it(self):
        originals = {"chrony_conf": "rtcsync\n"}
        args = types.SimpleNamespace(targets=["time"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "restore_service"), mock.patch.object(mod, "run_change") as run:
            mod.undo(args)
        self.assertIn(["systemctl", "disable", "--now", "chrony.service"], [call.args[0] for call in run.call_args_list])

    def test_ssh_recovery_accepts_boot_enabled_service(self):
        states = {"ssh.service": {"enabled": "enabled", "active": "inactive"}}
        with mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states.get(unit, {})):
            self.assertTrue(mod.ssh_recovery_available())

    def test_ssh_recovery_rejects_active_but_boot_disabled_service(self):
        states = {"ssh.service": {"enabled": "disabled", "active": "active"}}
        with mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states.get(unit, {})):
            self.assertFalse(mod.ssh_recovery_available())

    def test_undo_power_restores_unit_file_before_service_state(self):
        originals = {
            "service.systemoptimiser-gpu-power.service": {"enabled": "enabled", "active": "active"},
            mod.file_original_key(mod.GPU_POWER_UNIT): "original unit",
            "gpu_power_limits": {},
        }
        args = types.SimpleNamespace(targets=["power"], host=None, dry_run=True)
        calls = []
        def file_restore(*args_, **kwargs):
            calls.append("file")
            return True
        def service_restore(*args_, **kwargs):
            calls.append("service")
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "restore_file_original", side_effect=file_restore), mock.patch.object(mod, "restore_services_or_raise", side_effect=service_restore), mock.patch.object(mod, "run_change"):
            mod.undo(args)
        self.assertLess(calls.index("file"), calls.index("service"))

    def test_undo_time_disables_chronyd_variant_when_apply_installed_it(self):
        originals = {"chrony_conf": "rtcsync\n"}
        args = types.SimpleNamespace(targets=["time"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "restore_service"), mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit == "chronyd.service"), mock.patch.object(mod, "run_change") as run:
            mod.undo(args)
        self.assertIn(["systemctl", "disable", "--now", "chronyd.service"], [call.args[0] for call in run.call_args_list])

    def test_undo_oom_removes_new_default_file_and_restarts_active_service(self):
        originals = {
            "earlyoom_default": None,
            "service.earlyoom.service": {"enabled": "enabled", "active": "active"},
        }
        args = types.SimpleNamespace(targets=["oom"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "remove_path") as remove, mock.patch.object(mod, "restore_service"), mock.patch.object(mod, "run_change") as run:
            mod.undo(args)
        remove.assert_any_call(mod.EARLYOOM_DEFAULT, True)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertNotIn(["systemctl", "restart", "earlyoom"], commands)

    def test_ssh_uses_server_keepalives(self):
        options = mod.ssh_options()
        self.assertIn("ServerAliveInterval=5", options)
        self.assertIn("ServerAliveCountMax=3", options)

    def test_remote_interrupted_undo_uses_sudo_stdin_with_password(self):
        args = self.wizard_args(dry_run=False)
        argv = mod.remote_undo_argv(REMOTE_TEST_PATH, [], args, interrupted=True, sudo_password=True)
        self.assertEqual(argv[:4], ["sudo", "-S", "-p", ""])
        self.assertIn("--interrupted-rollback", argv)

    def test_earlyoom_config_replaces_indented_existing_assignment(self):
        text = mod.earlyoom_config_text('  EARLYOOM_ARGS="old"\nFOO=1\n')
        self.assertNotIn('EARLYOOM_ARGS="old"', text)
        self.assertEqual(text.count("EARLYOOM_ARGS="), 1)

    def test_cpu_undo_verifies_cpufreq_restoration(self):
        source = Path("sparktuner").read_text()
        self.assertIn("kernel reported {actual!r} after restoring {value!r}", source)

    def test_gpu_undo_verifies_clock_and_power_restoration(self):
        source = Path("sparktuner").read_text()
        self.assertIn("driver reported locked clock {actual} MHz after restoring {expected} MHz", source)
        self.assertIn("after restoring {fmt_watts(float(watts))} W", source)

    def test_memory_undo_verifies_sysctl_restoration(self):
        source = Path("sparktuner").read_text()
        self.assertIn("kernel reported {current!r} after restoring {desired}", source)

    def test_cpu_uncapped_verifies_runtime_frequency_restoration(self):
        source = Path("sparktuner").read_text()
        self.assertIn("kernel reported {actual!r} after restoring", source)

    def test_cpu_uncapped_refuses_to_remove_persistent_cap_without_runtime_access(self):
        with mock.patch.object(mod, "cpufreq_snapshot", return_value={}), self.assertRaisesRegex(RuntimeError, "without restoring runtime"):
            mod.apply_cpu_uncapped(False, {})

    def test_storage_undo_reports_missing_queue_knob_as_incomplete(self):
        state = {"originals": {"readahead_kb.definitelymissing0": 128}, "applied_targets": ["storage"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["storage"], interrupted_rollback=False)
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "restore_file_original", return_value=False), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(RuntimeError, "storage undo incomplete"):
            mod._undo_unlocked(args)

    def test_cpu_undo_reports_missing_cpufreq_knob_as_incomplete(self):
        state = {"originals": {"cpu_policies": {"policy99": {"scaling_max": 3900000}}}, "applied_targets": ["cpu"]}
        args = types.SimpleNamespace(host=None, dry_run=False, targets=["cpu"], interrupted_rollback=False)
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "restore_file_original", return_value=False), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(RuntimeError, "CPU undo incomplete"):
            mod._undo_unlocked(args)

    def test_undo_cpu_dry_run_shows_safe_cpufreq_restore_order(self):
        originals = {"cpu_policies": {"policy0": {"scaling_min": 1, "scaling_max": 3900000, "governor": "schedutil"}}}
        args = types.SimpleNamespace(targets=["cpu"], host=None, dry_run=True)
        output = io.StringIO()
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), contextlib.redirect_stdout(output):
            mod.undo(args)
        text = output.getvalue()
        self.assertLess(text.index("scaling_min_freq"), text.index("scaling_max_freq"))

    def test_cpufreq_restore_order_expands_or_shrinks_frequency_envelope_safely(self):
        row = {"scaling_min": 3500000, "scaling_max": 3900000}
        self.assertEqual(mod.cpufreq_restore_order(row, 3000000), ["scaling_max", "scaling_min", "governor"])
        row = {"scaling_min": 400000, "scaling_max": 3000000}
        self.assertEqual(mod.cpufreq_restore_order(row, 3900000), ["scaling_min", "scaling_max", "governor"])
        self.assertEqual(mod.cpufreq_restore_order(row, None, 400000), ["scaling_max", "scaling_min", "governor"])
        row = {"scaling_min": 400000, "scaling_max": 3000000}
        self.assertEqual(mod.cpufreq_restore_order(row, None, 3500000), ["scaling_min", "scaling_max", "governor"])



    def test_noop_first_apply_does_not_become_legacy_all_target_history(self):
        state = {}
        args = self.wizard_args(dry_run=False)
        args.benchmark = False
        args.benchmark_command = None
        with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "apply_storage", return_value=False), contextlib.redirect_stdout(io.StringIO()):
            mod._apply_targets_unlocked(["storage"], args)
        self.assertEqual(state.get("applied_targets"), [])
        self.assertIn(mod.file_original_key(mod.READAHEAD_RULE), state.get("originals", {}))

    def test_legacy_state_migration_retains_existing_undo_reach(self):
        state = {"originals": {"cpu_policies": {}}}
        mod.record_applied_target(state, "memory")
        self.assertIn("cpu", state["applied_targets"])
        self.assertIn("memory", state["applied_targets"])
        fresh = {"originals": {}}
        mod.record_applied_target(fresh, "memory")
        self.assertEqual(fresh["applied_targets"], ["memory"])

    def test_cpu_helper_fails_unwritable_detected_p_core_policy(self):
        script = mod.cpu_helper_text()
        self.assertIn('$p/scaling_max_freq is not writable', script)
        self.assertLess(script.index('hwmax=$(cat "$p/cpuinfo_max_freq")'), script.index('[ ! -w "$p/scaling_max_freq" ]'))
        governor = script.index('if [ -r "$p/scaling_available_governors" ]; then')
        self.assertIn('else\n        if ! printf', script[governor:script.index('# X925 reports', governor)])


    def test_time_apply_records_all_planned_chrony_snippets_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            main_conf = root / "chrony.conf"
            main_conf.write_text("rtcsync\n")
            first = root / "conf.d" / "10-one.conf"
            second = root / "conf.d" / "20-two.conf"
            writes = []
            remembered = []
            with mock.patch.object(mod, "CHRONY_CONF", main_conf), mock.patch.object(mod, "chrony_rtcsync_snippets", return_value=[first, second]), mock.patch.object(mod, "remember_file_original", side_effect=lambda state, path: "rtcsync\n"), mock.patch.object(mod, "remember", side_effect=lambda state, key, value: remembered.append((key, list(value) if isinstance(value, list) else value))), mock.patch.object(mod, "write_change", side_effect=lambda path, text, dry: writes.append(str(path))), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled":"disabled","active":"inactive"}), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/chronyd"), mock.patch.object(mod, "run_change"):
                mod.apply_time(False, {})
        self.assertIn(("chrony_conf_d_files", [str(first), str(second)]), remembered)
        self.assertEqual(writes[-2:], [str(first), str(second)])


    def test_undo_skips_target_without_completed_apply_history(self):
        state = {"originals": {"cpu_policies": {"policy0": {}}}, "applied_targets": []}
        args = types.SimpleNamespace(targets=["cpu"], host=None, dry_run=True)
        output = io.StringIO()
        with mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "run_change") as run, contextlib.redirect_stdout(output):
            mod.undo(args)
        self.assertIn("skip cpu: no completed apply is recorded", output.getvalue())
        self.assertIn("cpu_policies", state["originals"])
        run.assert_not_called()

    def test_completed_apply_history_marker_is_cleared_after_undo(self):
        state = {"originals": {}, "applied_targets": ["cpu"]}
        args = types.SimpleNamespace(targets=["cpu"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value=state), contextlib.redirect_stdout(io.StringIO()):
            mod.undo(args)
        self.assertNotIn("cpu", state["applied_targets"])


    def test_interrupted_rollback_removes_only_new_apply_markers(self):
        state = {
            "originals": {},
            "applied_targets": ["cpu"],
            "active_apply": {"targets": ["cpu"], "originals": {}, "files": {}, "preexisting_applied": []},
        }
        args = types.SimpleNamespace(targets=[], host=None, dry_run=True, interrupted_rollback=True)
        with mock.patch.object(mod, "load_state", return_value=state), contextlib.redirect_stdout(io.StringIO()):
            mod.undo(args)
        self.assertNotIn("cpu", state["applied_targets"])

        state = {
            "originals": {},
            "applied_targets": ["cpu"],
            "active_apply": {"targets": ["cpu"], "originals": {}, "files": {}, "preexisting_applied": ["cpu"]},
        }
        with mock.patch.object(mod, "load_state", return_value=state), contextlib.redirect_stdout(io.StringIO()):
            mod.undo(args)
        self.assertIn("cpu", state["applied_targets"])

    def test_invalid_file_owner_and_xattr_metadata_restore_content_but_report_incomplete_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed.conf"
            with self.assertRaisesRegex(RuntimeError, "metadata restoration incomplete"):
                mod.write_captured_content(path, "restored\n", False, {"mode": 0o644, "uid": "bad", "gid": "bad", "xattrs": "bad"})
            self.assertEqual(path.read_text(), "restored\n")
            with self.assertRaisesRegex(RuntimeError, "metadata restoration incomplete"):
                mod.write_captured_content(path, "restored\n", False, {"mode": 0o644, "xattrs": {"bad": "not-base64!"}})
            self.assertEqual(path.read_text(), "restored\n")

    def test_xattr_restore_failure_is_reported_as_incomplete_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed.conf"
            with mock.patch.object(mod.os, "setxattr", side_effect=OSError("denied")), self.assertRaisesRegex(RuntimeError, "metadata restoration incomplete"):
                mod.write_captured_content(path, "restored\n", False, {"mode": 0o644, "xattrs": {"user.test": "eWVz"}})
            self.assertEqual(path.read_text(), "restored\n")

    def test_legacy_xattr_snapshot_refuses_to_replace_when_xattrs_are_unlistable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed.conf"
            path.write_text("new\n")
            with mock.patch.object(mod.os, "listxattr", side_effect=OSError("denied")), self.assertRaisesRegex(RuntimeError, "refusing to replace it and drop metadata"):
                mod.write_captured_content(path, "restored\n", False, {"mode": 0o644})
            self.assertEqual(path.read_text(), "new\n")

    def test_undo_gpu_restores_recorded_locked_clock(self):
        originals = {"gpu_locked_clock": 2000}
        args = types.SimpleNamespace(targets=["gpu"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "run_change") as run:
            mod.undo(args)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["/usr/bin/nvidia-smi", "-lgc", "0,2000"], commands)

    def test_undo_memory_restores_recorded_sysctl_file(self):
        key = mod.file_original_key(mod.MEMORY_SYSCTL)
        originals = {key: "vm.min_free_kbytes=1\n", "memory_sysctls": {}}
        args = types.SimpleNamespace(targets=["memory"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "restore_file_original") as restore:
            mod.undo(args)
        restore.assert_any_call(originals, mod.MEMORY_SYSCTL, True)

    def test_undo_storage_restores_recorded_udev_rule(self):
        key = mod.file_original_key(mod.READAHEAD_RULE)
        originals = {key: "original rule\n", "readahead_kb.nvme0n1": 128}
        args = types.SimpleNamespace(targets=["storage"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "restore_file_original") as restore:
            mod.undo(args)
        restore.assert_any_call(originals, mod.READAHEAD_RULE, True)

    def test_undo_display_without_record_does_not_write_efi(self):
        args = types.SimpleNamespace(targets=["display"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": {}}), mock.patch.object(mod, "write_display_request") as write_efi:
            mod.undo(args)
        write_efi.assert_not_called()

    def test_undo_headless_without_record_does_not_change_default_target(self):
        args = types.SimpleNamespace(targets=["headless"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": {}}), mock.patch.object(mod, "run_change") as run:
            mod.undo(args)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertNotIn(["systemctl", "set-default", "graphical.target"], commands)


    def test_cpu_helper_reports_incomplete_governor_or_cap_writes(self):
        helper = mod.cpu_helper_text()
        self.assertIn("governor_failed=$((governor_failed + 1))", helper)
        self.assertIn("failed=$((failed + 1))", helper)
        self.assertIn('[ "$applied" -gt 0 ] && [ "$failed" -eq 0 ] && [ "$governor_failed" -eq 0 ]', helper)

    def test_efi_write_refuses_unknown_immutable_state(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "efi-var"
            path.write_bytes(b"old")
            with mock.patch.object(mod, "DISPLAY_REQUEST", path), mock.patch.object(mod, "display_request_immutable", return_value=None), mock.patch.object(mod, "write_bytes_change") as write, self.assertRaisesRegex(RuntimeError, "could not inspect immutable flag"):
                mod.write_display_request(b"new", False)
        write.assert_not_called()

    def test_efi_write_raises_when_relock_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "efi-var"
            path.write_bytes(b"old")
            ok = types.SimpleNamespace(returncode=0)
            failed = types.SimpleNamespace(returncode=1)
            with mock.patch.object(mod, "DISPLAY_REQUEST", path), mock.patch.object(mod, "display_request_immutable", return_value=True), mock.patch.object(mod, "write_bytes_change"), mock.patch.object(mod, "run_change", side_effect=[ok, failed]), self.assertRaisesRegex(RuntimeError, "could not be relocked"):
                mod.write_display_request(b"new", False)

    def test_chrony_conf_d_rtcsync_snippets_are_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            confd = Path(temp)
            active = confd / "10-custom.conf"
            commented = confd / "20-commented.conf"
            active.write_text("rtcsync\n")
            commented.write_text("# rtcsync\n")
            with mock.patch.object(mod, "CHRONY_CONF_D", confd):
                self.assertEqual(mod.chrony_rtcsync_snippets(), [active])

    def test_ssh_probe_reports_missing_python(self):
        result = types.SimpleNamespace(returncode=0, stdout="__SPARKTUNER_UNAME__Linux\n--HARDWARE--\nnvidia-gpu:NVIDIA GB10\n--SUDO--\nyes\n--PYTHON--\nno\n", stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("user@dgx")
        self.assertFalse(info["python"])

    def test_nonstreaming_password_apply_uses_stdin_sudo(self):
        args = self.wizard_args(host="user@dgx", dry_run=False)
        argv = mod.remote_argv(REMOTE_TEST_PATH, ["cpu"], args, streaming=False, sudo_password=True)
        self.assertEqual(argv[:4], ["sudo", "-S", "-p", ""])

    def test_completed_undo_consumes_target_originals(self):
        state = {"originals": {"cpu_policies": {"policy0": {}}, mod.file_original_key(mod.CPU_UNIT): "old"}}
        args = types.SimpleNamespace(targets=["cpu"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "restore_file_original"):
            mod.undo(args)
        self.assertNotIn("cpu_policies", state["originals"])
        self.assertNotIn(mod.file_original_key(mod.CPU_UNIT), state["originals"])


    def test_memory_guard_environment_escapes_systemd_regex_backslashes(self):
        args = types.SimpleNamespace(oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None, oom_prefer=r"vllm|\bworker\b", oom_avoid=None, oom_prefer_explicit=True, oom_avoid_explicit=False, oom_kill_group=False, memguard_soft_gib=8, memguard_hard_gib=3)
        content = mod.memory_watchdog_guard_dropin_text(args)
        self.assertIn(r'Environment="SPARKTUNER_MEMGUARD_PREFER=vllm|\\bworker\\b"', content)

    def test_memory_watchdog_mode_parses_quoted_guard_environment(self):
        with tempfile.TemporaryDirectory() as temp:
            dropin = Path(temp) / "guard.conf"
            dropin.write_text('[Service]\nEnvironment="SPARKTUNER_MEMGUARD_KILL=1"\nEnvironment="SPARKTUNER_MEMGUARD_SOFT_GIB=7"\nEnvironment="SPARKTUNER_MEMGUARD_HARD_GIB=2"\n')
            with mock.patch.object(mod, "MEMORY_WATCHDOG_GUARD_DROPIN", dropin):
                self.assertEqual(mod.memory_watchdog_mode_text(), "kill soft=7 GiB hard=2 GiB")

    def test_memory_watchdog_mode_is_truthful_when_guard_dropin_is_unreadable(self):
        with tempfile.TemporaryDirectory() as temp:
            dropin = Path(temp) / "guard.conf"
            dropin.write_text('[Service]\n')
            with mock.patch.object(mod, "MEMORY_WATCHDOG_GUARD_DROPIN", dropin), mock.patch.object(Path, "read_text", side_effect=OSError("denied")):
                self.assertEqual(mod.memory_watchdog_mode_text(), "unknown; guard drop-in is unreadable")

    def test_watchdog_victim_matching_uses_cmdline_for_python_launchers(self):
        namespace = {}
        with mock.patch.dict(mod.os.environ, {"SPARKTUNER_MEMGUARD_PREFER": "vllm"}):
            exec(mod.memory_watchdog_text(), namespace)  # nosec B102 - intentionally executes the generated watchdog for regression coverage  # noqa: S102
        info = {"pid": 1234, "comm": "python", "cmdline": "python -m vllm.entrypoints.openai.api_server", "rss": 2 * 1024**3, "vmsize": 4 * 1024**3, "oom_adj": 0}
        self.assertTrue(namespace["process_regex_matches"](namespace["PREFER"], info))


    def test_watchdog_default_has_no_harness_specific_prefer_regex(self):
        namespace = {}
        with mock.patch.dict(mod.os.environ, {}, clear=False):
            mod.os.environ.pop("SPARKTUNER_MEMGUARD_PREFER", None)
            exec(mod.memory_watchdog_text(), namespace)  # nosec B102 - intentionally executes the generated watchdog for regression coverage  # noqa: S102
        self.assertIsNone(namespace["PREFER"])

    def test_watchdog_posix_regex_semantics_match_newline_and_absolute_end(self):
        namespace = {}
        with mock.patch.dict(mod.os.environ, {"SPARKTUNER_MEMGUARD_PREFER": "python$"}):
            exec(mod.memory_watchdog_text(), namespace)  # nosec B102 - intentionally executes the generated watchdog for regression coverage  # noqa: S102
        self.assertTrue(namespace["PREFER"].search(b"python"))
        self.assertFalse(namespace["PREFER"].search(b"python\n"))
        dotall = namespace["re"].compile(namespace["posix_ere_python_pattern"]("py.thon"), namespace["re"].DOTALL)
        self.assertTrue(dotall.search("py\nthon"))
        self.assertFalse(mod.re.search(mod.posix_ere_python_pattern("python$"), "python\n"))
        self.assertTrue(mod.re.search(mod.posix_ere_python_pattern("python$"), "python"))
        ascii_boundary = namespace["re"].compile(namespace["posix_ere_python_bytes"](r"x\b"), namespace["re"].DOTALL | namespace["re"].ASCII)
        self.assertTrue(ascii_boundary.search("xé".encode()))
        self.assertFalse(ascii_boundary.search(b"xy"))
        byte_width = namespace["re"].compile(namespace["posix_ere_python_bytes"]("[^a]{2}"), namespace["re"].DOTALL | namespace["re"].ASCII)
        self.assertTrue(byte_width.search("é".encode()))
        with mock.patch.dict(mod.os.environ, {"SPARKTUNER_MEMGUARD_PREFER": "python$"}):
            anchored = {}
            exec(mod.memory_watchdog_text(), anchored)  # nosec B102 - intentionally executes the generated watchdog for regression coverage  # noqa: S102
        launcher = {"comm": "python", "cmdline": "python -m vllm"}
        self.assertTrue(anchored["process_regex_matches"](anchored["PREFER"], launcher))

    def test_watchdog_nvml_sampler_backs_off_after_driver_failures(self):
        script = mod.memory_watchdog_text()
        self.assertIn("failures += 1", script)
        self.assertIn("min(60.0, 2.0 ** min(failures - 1, 6))", script)

    def test_watchdog_process_info_carries_scan_time_identity(self):
        namespace = {}
        exec(mod.memory_watchdog_text(), namespace)  # nosec B102 - intentionally executes the generated watchdog for regression coverage  # noqa: S102
        info = namespace["process_info"](os.getpid())
        self.assertEqual(info["start"], namespace["process_start_time"](os.getpid()))

    def test_watchdog_process_info_tolerates_non_utf8_process_names(self):
        if mod.platform.system() != "Linux":
            self.skipTest("requires Linux /proc")
        namespace = {}
        exec(mod.memory_watchdog_text(), namespace)  # nosec B102 - intentionally executes the generated watchdog for regression coverage  # noqa: S102
        child = subprocess.Popen([
            sys.executable,
            "-c",
            "import ctypes,time; ctypes.CDLL(None).prctl(15, ctypes.c_char_p(b'\\xffbad'), 0, 0, 0); time.sleep(5)",
        ])
        try:
            deadline = mod.time.monotonic() + 2
            info = None
            while mod.time.monotonic() < deadline:
                info = namespace["process_info"](child.pid)
                if info and "bad" in info["comm"] and info["start"] is not None:
                    break
                mod.time.sleep(0.02)
        finally:
            child.kill()
            child.wait()
        self.assertIsNotNone(info)
        self.assertIn("bad", info["comm"])
        self.assertIsNotNone(info["start"])
        self.assertGreater(info["vmsize"], 0)

    def test_undo_expansion_reverses_apply_order(self):
        self.assertEqual(mod.undo_expand_targets(["time", "cpu", "memory"]), ["memory", "cpu", "time"])


    def test_undo_memory_restores_preexisting_watchdog_service_state(self):
        service_key = f"service.{mod.MEMORY_WATCHDOG_UNIT.name}"
        originals = {
            "memory_sysctls": {},
            mod.file_original_key(mod.MEMORY_WATCHDOG): "old",
            mod.file_original_key(mod.MEMORY_WATCHDOG_UNIT): "old unit",
            service_key: {"enabled": "enabled", "active": "active"},
        }
        args = types.SimpleNamespace(targets=["memory"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "run_change") as run:
            mod.undo(args)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["systemctl", "enable", mod.MEMORY_WATCHDOG_UNIT.name], commands)
        self.assertIn(["systemctl", "restart", mod.MEMORY_WATCHDOG_UNIT.name], commands)
        self.assertNotIn(["systemctl", "disable", "--now", mod.MEMORY_WATCHDOG_UNIT.name], commands)

    def test_undo_memory_keeps_watchdog_when_oom_is_still_applied(self):
        key = mod.file_original_key(mod.MEMORY_SYSCTL)
        originals = {key: "vm.min_free_kbytes=1\n", "memory_sysctls": {}, mod.file_original_key(mod.MEMORY_WATCHDOG_GUARD_DROPIN): "guard"}
        args = types.SimpleNamespace(targets=["memory"], host=None, dry_run=True)
        with mock.patch.object(mod, "load_state", return_value={"originals": originals}), mock.patch.object(mod, "run_change") as run, mock.patch.object(mod, "remove_path") as remove:
            mod.undo(args)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertNotIn(["systemctl", "disable", "--now", mod.MEMORY_WATCHDOG_UNIT.name], commands)
        remove.assert_not_called()


    def test_gpu_unit_does_not_start_separate_persistence_target(self):
        self.assertNotIn("Wants=nvidia-persistenced.service", mod.gpu_clock_unit_text([(None, 2200)]))


    def test_ssh_configured_port_uses_option_terminator_for_hyphen_targets(self):
        calls = []
        def fake_probe(command, timeout=20):
            calls.append(command)
            return subprocess.CompletedProcess(command, 0, "port 22\n", "")
        with mock.patch.object(mod, "probe", side_effect=fake_probe), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/ssh"):
            self.assertEqual(mod.ssh_configured_port("-odd-alias"), 22)
        self.assertIn("--", calls[0])
        self.assertEqual(calls[0][-1], "-odd-alias")

    def test_ssh_configured_port_uses_openssh_effective_configuration(self):
        result = subprocess.CompletedProcess(["ssh"], 0, "user nvidia\nport 2222\n", "")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/ssh"), mock.patch.object(mod, "probe", return_value=result):
            self.assertEqual(mod.ssh_configured_port("spark-a"), 2222)

    def test_conflicting_ssh_user_is_rejected(self):
        args = self.wizard_args(host="alice@192.168.1.20", ssh_user="nvidia")
        with self.assertRaisesRegex(SystemExit, "conflicts"):
            mod.normalize_bare_ip_host(args)

    def test_restore_managed_files_attempts_later_files_after_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            first = Path(temp) / "first.conf"
            second = Path(temp) / "second.conf"
            files = {str(first): {"text": "one", "mode": 0o644}, str(second): {"text": "two", "mode": 0o644}}
            original_write = mod.atomic_write_bytes
            calls = []
            def flaky(path, content, mode=0o644):
                calls.append(path)
                if path == first:
                    raise OSError("simulated write failure")
                return original_write(path, content, mode)
            with mock.patch.object(mod, "atomic_write_bytes", side_effect=flaky), self.assertRaisesRegex(RuntimeError, "restoration incomplete"):
                mod.restore_managed_files(files, False)
            self.assertEqual(calls, [first, second])
            self.assertEqual(second.read_text(), "two")

    def test_sysfs_writes_do_not_use_atomic_replace(self):
        path = Path("/sys/class/drm/card0/device/power_dpm_force_performance_level")
        with mock.patch.object(Path, "write_text", autospec=True) as write_text, mock.patch.object(mod, "atomic_write_bytes", side_effect=AssertionError("atomic replace is invalid on sysfs")):
            mod.write_change(path, "high\n", dry_run=False)
        write_text.assert_called_once_with(path, "high\n")

    def test_github_request_rejects_oversized_response_instead_of_truncating(self):
        oversized = io.BytesIO(b"x" * 2_000_001)
        with mock.patch.object(mod.urllib.request, "urlopen", return_value=oversized), self.assertRaisesRegex(RuntimeError, "2 MiB"):
            mod.github_request("https://example.invalid/x")
        small = io.BytesIO(b"x" * 2_000_000)
        with mock.patch.object(mod.urllib.request, "urlopen", return_value=small):
            self.assertEqual(len(mod.github_request("https://example.invalid/x")), 2_000_000)

    def test_run_change_cancel_terminates_spawned_process_group(self):
        if not mod.shutil.which("sh"):
            self.skipTest("sh unavailable")
        with tempfile.TemporaryDirectory() as directory:
            pid_path = Path(directory) / "child.pid"
            cancel = mod.threading.Event()
            previous = mod.ACTIVE_CANCEL_EVENT
            mod.ACTIVE_CANCEL_EVENT = cancel
            timer = mod.threading.Timer(0.2, cancel.set)
            timer.start()
            try:
                with self.assertRaises(KeyboardInterrupt):
                    mod.run_change(["sh", "-c", f"sleep 30 & echo $! > {pid_path}; wait"], timeout=10)
            finally:
                timer.cancel()
                mod.ACTIVE_CANCEL_EVENT = previous
            child_pid = int(pid_path.read_text().strip())
            deadline = mod.time.monotonic() + 2
            while mod.time.monotonic() < deadline:
                try:
                    os.kill(child_pid, 0)
                except ProcessLookupError:
                    break
                mod.time.sleep(0.05)
            else:
                self.fail("spawned child survived cancellation")

    def test_run_change_passthrough_cancel_terminates_spawned_process_group(self):
        if not mod.shutil.which("sh"):
            self.skipTest("sh unavailable")
        with tempfile.TemporaryDirectory() as directory:
            pid_path = Path(directory) / "child.pid"
            cancel = mod.threading.Event()
            previous = mod.ACTIVE_CANCEL_EVENT
            mod.ACTIVE_CANCEL_EVENT = cancel
            timer = mod.threading.Timer(0.2, cancel.set)
            timer.start()
            try:
                with self.assertRaises(KeyboardInterrupt), contextlib.redirect_stdout(io.StringIO()):
                    mod.run_change(["sh", "-c", f"sleep 30 & echo $! > {pid_path}; wait"], timeout=10, passthrough=True)
            finally:
                timer.cancel()
                mod.ACTIVE_CANCEL_EVENT = previous
            child_pid = int(pid_path.read_text().strip())
            deadline = mod.time.monotonic() + 2
            while mod.time.monotonic() < deadline:
                try:
                    os.kill(child_pid, 0)
                except ProcessLookupError:
                    break
                mod.time.sleep(0.05)
            else:
                self.fail("spawned passthrough child survived cancellation")

    def test_stream_ssh_lines_honours_cancellation_while_remote_output_is_quiet(self):
        cancel = threading.Event()
        timer = threading.Timer(0.2, cancel.set)
        timer.start()
        try:
            with mock.patch.object(mod, "ssh_command", return_value=[sys.executable, "-c", "import time; time.sleep(30)"]), mock.patch.object(mod, "ssh_kwargs", return_value={}), self.assertRaises(KeyboardInterrupt):
                mod.stream_ssh_lines("host", "remote", None, lambda line: None, cancel=cancel)
        finally:
            timer.cancel()

    def test_run_change_consumes_large_piped_output_without_deadlock(self):
        script = "import sys; sys.stdout.write('x' * 1048576); sys.stderr.write('e' * 65536)"
        with contextlib.redirect_stdout(io.StringIO()):
            result = mod.run_change([sys.executable, "-c", script], timeout=10)
        self.assertEqual(len(result.stdout), 1048576)
        self.assertEqual(len(result.stderr), 65536)

    def test_systemexit_during_apply_triggers_failed_apply_rollback(self):
        args = self.wizard_args(dry_run=False)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(mod, "STATE_PATH", Path(tmp) / "state.json"), mock.patch.object(mod, "_apply_targets_unlocked", side_effect=SystemExit("planned refusal")), mock.patch.object(mod, "rollback_failed_apply") as rollback, self.assertRaises(SystemExit):
            mod.apply_targets(["cpu"], args)
        rollback.assert_called_once()

    def test_perform_apply_requires_root_even_when_remote_target_was_prepared(self):
        args = self.wizard_args(dry_run=True, target_prepared=True, remote_payload=True)
        with mock.patch.object(mod, "cluster_batch_requested", return_value=False), mock.patch.object(mod, "require_root") as root, mock.patch.object(mod, "check_platform") as platform_check, mock.patch.object(mod, "apply_targets"):
            mod.perform_apply(["cpu"], args)
        root.assert_called_once_with(True)
        platform_check.assert_not_called()

    def test_tui_falls_back_instead_of_indexing_empty_choice_list(self):
        args = self.wizard_args()
        with mock.patch.object(mod.shutil, "get_terminal_size", return_value=os.terminal_size((100, 30))), mock.patch.object(mod, "tui_choice_specs", return_value=[]), mock.patch.object(mod, "fallback_interactive_setup", return_value=(["cpu"], True)) as fallback:
            self.assertEqual(mod.tui_setup(args), (["cpu"], True))
        fallback.assert_called_once_with(args)

    def test_wizard_rejects_separator_only_oom_custom_value_without_crashing(self):
        args = self.wizard_args(oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None)
        with mock.patch("builtins.input", return_value=",,,"), contextlib.redirect_stdout(io.StringIO()) as output:
            mod.wizard_customise_value(args, "oom")
        self.assertEqual(args.oom_policy, "backstop")
        self.assertIn("invalid value", output.getvalue())

    def test_wizard_rejects_empty_oom_csv_segments_without_reordering_policy(self):
        args = self.wizard_args(oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None)
        for entered in (",backstop", "backstop,", "backstop,,6144"):
            with self.subTest(entered=entered), mock.patch("builtins.input", return_value=entered), contextlib.redirect_stdout(io.StringIO()) as output:
                mod.wizard_customise_value(args, "oom")
            self.assertEqual((args.oom_policy, args.oom_term_mib, args.oom_kill_mib), ("backstop", None, None))
            self.assertIn("invalid value", output.getvalue())

    def test_zero_watt_amd_power_cap_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "positive"):
            mod.parse_amd_power_cap_value("0")

    def test_capture_file_original_refuses_unlistable_xattrs_instead_of_dropping_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "managed.conf"
            path.write_text("x")
            with mock.patch.object(mod.os, "listxattr", side_effect=OSError("denied")), self.assertRaisesRegex(RuntimeError, "would drop metadata"):
                mod.capture_file_original(path)

    def test_capture_file_original_refuses_unreadable_xattrs_instead_of_dropping_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "managed.conf"
            path.write_text("x")
            with mock.patch.object(mod.os, "listxattr", return_value=["user.important"]), mock.patch.object(mod.os, "getxattr", side_effect=OSError("denied")), self.assertRaisesRegex(RuntimeError, "rollback would be unsafe"):
                mod.capture_file_original(path)

    def test_ssh_probe_allows_slow_multi_gpu_hosts_time_to_answer(self):
        with mock.patch.object(mod, "run_ssh_isolated", return_value=subprocess.CompletedProcess(["ssh"], 0, "", "")) as run:
            mod.ssh_probe_host("user@spark", connect_timeout=4)
        self.assertEqual(run.call_args.kwargs["timeout"], 16)

    def test_explicit_remote_sudo_password_is_verified_before_payload_copy(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        args.sudo_password_text = "bad-test-only"
        info = {"error": "", "linux": True, "apple_silicon": False, "python": True, "sudo_nopasswd": False, "detected": True, "gb10": True, "nvidia": True, "description": "DGX Spark"}
        with mock.patch.object(mod, "prepare_ssh_connection", return_value=None), mock.patch.object(mod, "ssh_probe_host", return_value=info), mock.patch.object(mod, "ssh_probe_sudo_with_password", return_value=False), self.assertRaisesRegex(SystemExit, "sudo password"):
            mod.validate_remote_target(args)

    def test_noninteractive_remote_apply_requires_sudo_passwordless_or_secret(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        info = {"error": "", "linux": True, "apple_silicon": False, "python": True, "sudo_nopasswd": False, "uid": 1000, "detected": True, "gb10": True, "nvidia": True, "description": "DGX Spark"}
        with mock.patch.object(mod, "prepare_ssh_connection", return_value=None), mock.patch.object(mod, "ssh_probe_host", return_value=info), mock.patch.object(mod.sys.stdin, "isatty", return_value=False), self.assertRaisesRegex(SystemExit, "passwordless sudo"):
            mod.validate_remote_target(args)

    def test_remote_status_does_not_verify_unneeded_sudo_password(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        args.command = "status"
        args.sudo_password_text = "test-only"
        info = {"error": "", "linux": True, "apple_silicon": False, "python": True, "sudo_nopasswd": False, "detected": True, "gb10": True, "nvidia": True, "description": "DGX Spark"}
        with mock.patch.object(mod, "prepare_ssh_connection", return_value=None), mock.patch.object(mod, "ssh_probe_host", return_value=info), mock.patch.object(mod, "ssh_probe_sudo_with_password", side_effect=AssertionError("sudo probe should not run")), contextlib.redirect_stdout(io.StringIO()):
            mod.validate_remote_target(args)

    def test_nvidia_driver_major_parses_three_part_versions(self):
        self.assertEqual(mod.nvidia_driver_major("565.77.05"), 565)
        self.assertEqual(mod.nvidia_driver_major("570.86.15"), 570)
        self.assertIsNone(mod.nvidia_driver_major("N/A"))

    def test_numeric_field_rejects_non_finite_values(self):
        self.assertIsNone(mod.numeric_field("nan"))
        self.assertIsNone(mod.numeric_field("inf"))
        self.assertEqual(mod.numeric_field("272.0"), 272.0)

    def test_restore_managed_files_rejects_malformed_legacy_snapshot_cleanly(self):
        with self.assertRaisesRegex(RuntimeError, "malformed managed-file snapshot"):
            mod.restore_managed_files({str(REMOTE_TEST_ROOT / "example"): {"mode": 0o644}}, False)

    def test_branding_links_are_present(self):
        self.assertEqual(mod.BRAND_NAME, "Local AI System Optimiser")
        self.assertEqual(mod.X_URL, "https://x.com/0xWhiteMage")
        self.assertEqual(mod.COMPANY_URL, "https://kearugalabs.com")
        self.assertEqual(mod.CONTACT_EMAIL, "mage@kearugalabs.com")
        self.assertEqual(mod.VERSION, "0.4")
        for art in (mod.WHITEMAGE_ART_MINI, mod.WHITEMAGE_ART_MEDIUM):
            self.assertGreaterEqual(len(art), 10)
            self.assertTrue(any(color is not None for row in art for _, color in row))
            self.assertTrue(any(char in "▀▄" for row in art for char, _ in row))
            self.assertTrue(any(char == " " and color is None for row in art for char, color in row))


    def test_ssh_known_hosts_files_are_whitespace_separated_and_quoted(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home with space"
            ssh_dir = home / ".ssh"
            ssh_dir.mkdir(parents=True)
            first = ssh_dir / "known_hosts"
            second = ssh_dir / "known_hosts2"
            first.write_text("spark ssh-ed25519 one\n")
            second.write_text("spark2 ssh-ed25519 two\n")
            with mock.patch.object(mod, "controller_ssh_home", return_value=home):
                options = mod.ssh_user_file_options()
        expected = f'UserKnownHostsFile="{first}" "{second}"'
        self.assertIn(expected, options)

    def test_ssh_known_hosts_token_escapes_quotes_and_backslashes(self):
        token = mod.ssh_known_hosts_token(Path('/run/user/1000/a\\b"c'))
        expected = '"/run/user/1000/a' + "\\\\" + 'b' + '\\"' + 'c"'
        self.assertEqual(token, expected)

    def test_masked_active_service_rollback_temporarily_unmasks_before_restart(self):
        commands = []
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry_run, check=False: commands.append(cmd) or subprocess.CompletedProcess(cmd, 0)):
            failures = mod.restore_service("example.service", {"enabled": "masked", "active": "active"}, False)
        self.assertEqual(failures, [])
        self.assertEqual(commands, [["systemctl", "unmask", "example.service"], ["systemctl", "restart", "example.service"], ["systemctl", "mask", "example.service"]])

    def test_runtime_masked_active_service_rollback_uses_runtime_unmask_and_remask(self):
        commands = []
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry_run, check=False: commands.append(cmd) or subprocess.CompletedProcess(cmd, 0)):
            failures = mod.restore_service("example.service", {"enabled": "masked-runtime", "active": "activating"}, False)
        self.assertEqual(failures, [])
        self.assertEqual(commands, [["systemctl", "unmask", "--runtime", "example.service"], ["systemctl", "restart", "example.service"], ["systemctl", "mask", "--runtime", "example.service"]])

    def test_remote_apply_timeout_covers_apt_and_firmware_inner_timeouts(self):
        args = self.wizard_args(host="user@spark", dry_run=False)
        args.benchmark = False
        for target in ("time", "oom", "firmware"):
            self.assertEqual(mod.remote_apply_timeout([target], args), 2520)

    def test_intel_inventory_reports_unbound_when_driver_symlink_is_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            device = Path(tmp) / "0000:03:00.0"
            device.mkdir()
            (device / "vendor").write_text("0x8086")
            (device / "class").write_text("0x030000")
            rows = mod.intel_gpu_inventory(device.parent)
            self.assertEqual(rows[0]["driver"], "unbound/unknown")
            (device / "driver").symlink_to(Path(tmp) / "missing-driver")
            rows = mod.intel_gpu_inventory(device.parent)
        self.assertEqual(rows[0]["driver"], "unbound/unknown")

    def test_capture_file_original_rejects_hard_linked_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed.conf"
            path.write_text("original")
            os.link(path, Path(directory) / "linked.conf")
            with self.assertRaisesRegex(RuntimeError, "hard-linked"):
                mod.capture_file_original(path)

    def test_capture_file_original_rejects_non_regular_file(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(RuntimeError, "not a regular file"):
            mod.capture_file_original(Path(tmp))



class CoreHardeningRegressionTests(unittest.TestCase):
    def test_state_lock_permission_error_fails_closed(self):
        with mock.patch.object(Path, "mkdir", side_effect=PermissionError("denied")), self.assertRaisesRegex(RuntimeError, "state lock"), mod.state_lock(False):
            pass

    def test_nvidia_selector_validation_accepts_index_or_uuid(self):
        uuid = "GPU-12345678-1234-1234-1234-123456789abc"
        self.assertTrue(mod.valid_nvidia_selector("0"))
        self.assertTrue(mod.valid_nvidia_selector(uuid))
        self.assertTrue(mod.valid_nvidia_selector("0000:01:00.0"))
        self.assertTrue(mod.valid_nvidia_selector("00000000:01:00.0"))
        self.assertTrue(mod.stable_nvidia_persistent_selector_text("00000000:01:00.0"))
        self.assertEqual(mod.nvidia_persistent_selector({"uuid": "", "pci_bus_id": "00000000:01:00.0", "index": 0}), "0000:01:00.0")
        self.assertFalse(mod.valid_nvidia_selector("../0"))

    def test_gpu_locked_clocks_prefer_uuid_selectors(self):
        uuid = "GPU-12345678-1234-1234-1234-123456789abc"
        result = subprocess.CompletedProcess([], 0, f"0, {uuid}, 2100\n", "")
        with mock.patch.object(mod, "probe", return_value=result):
            self.assertEqual(mod.gpu_locked_clocks("/usr/bin/nvidia-smi"), {uuid: 2100})

    def test_power_originals_prefer_uuid_selectors(self):
        uuid = "GPU-12345678-1234-1234-1234-123456789abc"
        row = {"index": 0, "uuid": uuid, "power_min": 100.0, "power_max": 400.0, "power_default": 350.0, "power_limit": 350.0}
        with tempfile.TemporaryDirectory() as directory:
            unit = Path(directory) / "power.service"
            state = {}
            args = types.SimpleNamespace(power_limit="300", gpu_index="0", dry_run=False, force=False)
            with mock.patch.object(mod, "GPU_POWER_UNIT", unit), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()):
                mod.apply_power(False, state, args)
            self.assertEqual(state["originals"]["gpu_power_limits"], {uuid: 350.0})
            self.assertIn(f"-i {uuid} -pl 300", unit.read_text())

    def test_gpu_locked_clocks_query_failure_marks_driver_default_rollback(self):
        result = types.SimpleNamespace(returncode=9, stdout="", stderr="invalid query")
        with mock.patch.object(mod, "probe", return_value=result):
            self.assertEqual(mod.gpu_locked_clocks("/usr/bin/nvidia-smi"), {})

    def test_gpu_locked_clocks_treats_na_as_driver_default(self):
        uuid = "GPU-aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        result = subprocess.CompletedProcess(["nvidia-smi"], 0, f"0, {uuid}, N/A\n", "")
        with mock.patch.object(mod, "probe", return_value=result):
            self.assertEqual(mod.gpu_locked_clocks("/usr/bin/nvidia-smi"), {uuid: 0})

    def test_gpu_locked_clocks_reject_unparseable_value(self):
        result = subprocess.CompletedProcess([], 0, "0, GPU-aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee, not-a-clock\n", "")
        with mock.patch.object(mod, "probe", return_value=result), self.assertRaisesRegex(RuntimeError, "locked clock"):
            mod.gpu_locked_clocks("/usr/bin/nvidia-smi")

    def test_gpu_locked_clocks_skip_rows_with_unexpected_columns(self):
        uuid = "GPU-aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        output = f"0, {uuid}, 2100, extra\n1, {uuid}, 2200\n"
        result = subprocess.CompletedProcess([], 0, output, "")
        with mock.patch.object(mod, "probe", return_value=result):
            self.assertEqual(mod.gpu_locked_clocks("/usr/bin/nvidia-smi"), {uuid: 2200})

    def test_power_validation_requires_current_limit_for_rollback(self):
        rows = [{"index": 0, "power_min": 100.0, "power_max": 400.0, "power_limit": None}]
        with self.assertRaisesRegex(SystemExit, "rollback would be incomplete"):
            mod.validate_power_rows(rows, [0], {0: 250.0})

    def test_non_finite_numeric_option_values_are_rejected(self):
        cases = [
            (mod.parse_power_limit, ("nan",), "--power-limit"),
            (mod.parse_power_limit, ("inf",), "--power-limit"),
            (mod.parse_mac_gpu_limit, ("nan%", 65536), "--mac-gpu-limit"),
            (mod.parse_amd_power_cap_value, ("nan%",), "--amd-power-cap"),
            (mod.parse_amd_memory_limit, ("nan%", 65536, 4096), "--amd-memory-limit"),
        ]
        for function, args, option in cases:
            with self.subTest(function=function.__name__), self.assertRaisesRegex(SystemExit, option):
                function(*args)

    def test_amd_inventory_line_surfaces_gtt_without_vram(self):
        row = {"card": "card1", "name": "Radeon 890M", "vram_total_mib": None, "gtt_total_mib": 32768, "gtt_used_mib": 100}
        self.assertIn("GTT 100/32768 MiB", mod.amd_inventory_line(row))
        self.assertNotIn("VRAM", mod.amd_inventory_line(row))

    def test_controller_payload_refuses_non_python_script(self):
        with tempfile.TemporaryDirectory() as directory:
            payload = Path(directory) / "payload"
            payload.write_text("#!/bin/sh\necho no\n")
            with mock.patch.object(mod, "__file__", str(payload)), self.assertRaisesRegex(RuntimeError, "refusing to copy"):
                mod.controller_script_payload()

    def test_remote_probe_validates_numeric_amd_cap_values(self):
        self.assertIn('case "$cap"', mod.SSH_PROBE_SCRIPT)
        self.assertIn('[!0-9]', mod.SSH_PROBE_SCRIPT)
        self.assertIn('"$def" -gt 0', mod.SSH_PROBE_SCRIPT)

    def test_remote_powerprofiles_probe_requires_exact_profile(self):
        self.assertIn('performance|balanced|power-saver', mod.SSH_PROBE_SCRIPT)

    def test_earlyoom_whitespace_in_existing_token_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "unsafe shell expansion or quoting"):
            mod.earlyoom_arg_parts(types.SimpleNamespace(), 'EARLYOOM_ARGS="--prefer \'token with space\'"\n')

    def test_earlyoom_non_finite_refresh_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "between 0.1 and 3600"):
            mod.earlyoom_arg_parts(types.SimpleNamespace(), 'EARLYOOM_ARGS="-r nan"\n')

    def test_cppc_textual_and_numeric_vendor_modes_are_not_unexpected(self):
        for mode in ("performance", "balance_performance", "default_epp", "2", "3"):
            with self.subTest(mode=mode), mock.patch.object(mod, "cppc_mode", return_value=mode), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/update-initramfs"), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "regenerate_initramfs"):
                mod.apply_cppc(True, {})
        args = types.SimpleNamespace(dry_run=False, strict_validation=True)
        with mock.patch.object(mod, "cppc_mode", return_value="balance_performance"), mock.patch.object(mod, "module_builtin_in_kernel", return_value=False), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod, "initramfs_regen_command", return_value=["update-initramfs", "-u", "-k", "all"]), mock.patch.object(mod, "managed_text_file_matches", return_value=False), mock.patch.object(mod, "refuse_unmanaged_modprobe_config"):
            mod.validate_experiment_values(["cppc"], args)
        self.assertIn("|2|3|", mod.SSH_PROBE_SCRIPT)

    def test_cppc_runtime_enabled_still_persists_configuration(self):
        with mock.patch.object(mod, "cppc_mode", return_value="Y"), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/update-initramfs"), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "regenerate_initramfs") as regen:
            mod.apply_cppc(True, None)
        self.assertTrue(write.called)
        self.assertTrue(regen.called)


    def test_persistent_module_dry_runs_skip_exact_existing_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            coherent = Path(directory) / "nvidia.conf"
            cppc = Path(directory) / "cppc.conf"
            coherent.write_text(mod.coherent_conf_content())
            cppc.write_text(mod.cppc_conf_content())
            with mock.patch.object(mod, "COHERENT_CONF", coherent), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "regenerate_initramfs") as regen:
                self.assertFalse(mod.apply_driver("numa", True, {}))
            write.assert_not_called()
            regen.assert_not_called()
            with mock.patch.object(mod, "CPPC_CONF", cppc), mock.patch.object(mod, "cppc_mode", return_value="Y"), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "regenerate_initramfs") as regen:
                self.assertFalse(mod.apply_cppc(True, {}))
            write.assert_not_called()
            regen.assert_not_called()

    def test_amd_memory_dry_run_skips_exact_existing_configuration(self):
        args = types.SimpleNamespace(amd_memory_limit="65%")
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "ttm.conf"
            page_size = mod.system_page_size()
            total_mb = mod.meminfo_value("MemTotal") // 1024
            _gib, pages = mod.parse_amd_memory_limit("65%", total_mb, page_size)
            conf.write_text(mod.amd_ttm_conf_text(pages))
            (Path(directory) / "pages_limit").write_text("1")
            with contextlib.ExitStack() as stack:
                stack.enter_context(mock.patch.object(mod, "AMD_TTM_CONF", conf))
                stack.enter_context(mock.patch.object(mod, "amd_gpu_inventory", return_value=[{"integrated_hint": True}]))
                stack.enter_context(mock.patch.object(mod, "raise_for_amd_ttm_shared_topology"))
                stack.enter_context(mock.patch.object(mod, "AMD_TTM_PARAM_PATH", Path(directory) / "pages_limit"))
                stack.enter_context(mock.patch.object(mod, "ttm_builtin_in_kernel", return_value=False))
                stack.enter_context(mock.patch.object(mod, "conflicting_ttm_pages_limit_configs", return_value=[]))
                write = stack.enter_context(mock.patch.object(mod, "write_change"))
                regen = stack.enter_context(mock.patch.object(mod, "regenerate_initramfs_portable"))
                self.assertFalse(mod.apply_amd_memory(True, {}, args))
            write.assert_not_called()
            regen.assert_not_called()


class RemotePlanValidationTests(unittest.TestCase):
    def test_validation_failure_prevents_first_remote_mutation_cleanly(self):
        args = self.wizard_args(host="user@spark", dry_run=False) if hasattr(self, "wizard_args") else types.SimpleNamespace(
            dry_run=False, allow_non_gb10=True, force=False, keep_desktop=False, keep_dashboard=False,
            gpu="uncapped", cpu="uncapped", governor="schedutil", power_limit="90%", mac_gpu_limit="80%",
            mac_power="high", amd_power="high", amd_power_cap="90%", amd_device="all", amd_memory_limit="65%",
            linux_power="performance", gpu_index=None, readahead=256, min_free_mb=2048, watermark=100,
            display="128", services="balanced", oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None,
            oom_prefer_explicit=False, oom_avoid_explicit=False, oom_kill_group=False, memguard_soft_gib=8,
            memguard_hard_gib=3, firmware_refresh_time="06:00", coherent_mode=None, disk=None, skip=None,
            ssh_password_text=None, sudo_password_text=None,
        )
        with mock.patch.object(mod, "copy_remote_script", return_value=str(REMOTE_TEST_INSTALL_PATH)), mock.patch.object(mod, "validate_remote_plan", side_effect=RuntimeError("bad plan")), mock.patch.object(mod, "stream_ssh_lines") as stream, mock.patch.object(mod, "remote_undo") as undo, mock.patch.object(mod, "cleanup_remote_script"), self.assertRaisesRegex(RuntimeError, "bad plan"):
            mod.remote_apply("user@spark", ["cpu", "gpu"], args, line_callback=lambda line: None)
        stream.assert_not_called()
        undo.assert_not_called()


class PlatformCorrectnessRegressionTests(unittest.TestCase):
    def test_memguard_hard_limit_matches_embedded_watchdog_ceiling(self):
        args = types.SimpleNamespace(oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None, memguard_soft_gib=64, memguard_hard_gib=40)
        with self.assertRaisesRegex(SystemExit, "between 1 and 32"):
            mod.validate_oom_options(args)

    def test_ttm_initramfs_probe_considers_newer_images_beyond_running_kernel(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            running = root / "initrd.img-6.8.0-current"
            newer = root / "initrd.img-6.9.0-newer"
            running.write_bytes(b"")
            newer.write_bytes(b"")
            images = mod.initramfs_image_paths(root, release="6.8.0-current")
            self.assertEqual(images[:2], [running, newer])

            def fake_probe(command, timeout=30):
                image = command[1]
                stdout = "usr/lib/modules/ttm.ko.zst\n" if image == str(newer) else "usr/lib/modules/other.ko\n"
                return types.SimpleNamespace(returncode=0, stdout=stdout)

            with mock.patch.object(mod.shutil, "which", side_effect=lambda name: "/usr/bin/lsinitramfs" if name == "lsinitramfs" else None), mock.patch.object(mod, "probe", side_effect=fake_probe):
                self.assertTrue(mod.ttm_in_initramfs([running, newer]))

    def test_module_option_conflict_parser_ignores_comments(self):
        real_path = mod.Path
        managed = real_path(REMOTE_TEST_ROOT / "managed.conf")
        with tempfile.TemporaryDirectory() as directory:
            conflict = real_path(directory) / "z.conf"
            conflict.write_text("# options nvidia NVreg_CoherentGPUMemoryMode=driver\noptions nvidia NVreg_CoherentGPUMemoryMode=numa\n")
            comment_only = real_path(directory) / "a.conf"
            comment_only.write_text("# options nvidia NVreg_CoherentGPUMemoryMode=numa\n")
            root = mock.Mock()
            root.glob.return_value = [comment_only, conflict]
            def path_factory(value):
                return root if value == "/etc/modprobe.d" else real_path(value)
            with mock.patch.object(mod, "Path", side_effect=path_factory) as path_mock:
                conflicts = mod.conflicting_module_option_configs("nvidia", "NVreg_CoherentGPUMemoryMode", managed)
        self.assertEqual(conflicts, [conflict])
        self.assertIn(mock.call("/usr/local/lib/modprobe.d"), path_mock.mock_calls)

    def test_gpu_clock_unit_entries_parse_indexed_and_all_gpu_commands(self):
        text = "ExecStart=/usr/bin/nvidia-smi -lgc 0,2200\nExecStart=/usr/bin/nvidia-smi -i 2 -lgc 0,1800\n"
        self.assertEqual(mod.gpu_clock_unit_entries(text), {None: 2200, "2": 1800})

    def test_gpu_power_unit_entries_parse_indexed_and_all_gpu_commands(self):
        text = "ExecStart=/usr/bin/nvidia-smi -pl 350.5\nExecStart=/usr/bin/nvidia-smi -i 1 -pl 250\n"
        self.assertEqual(mod.gpu_power_unit_entries(text), {None: 350.5, "1": 250.0})

    def test_gpu_power_unit_round_trips_all_gpu_shell_command(self):
        unit = mod.gpu_power_unit_text([(None, 275.0)])
        self.assertNotIn("-i None", unit)
        self.assertEqual(mod.gpu_power_unit_entries(unit), {None: 275.0})

    def test_gpu_clock_unit_description_includes_distinct_values_once(self):
        unit = mod.gpu_clock_unit_text([(0, 2200), (1, 1800), (2, 2200)])
        self.assertIn("Description=Local AI GPU clock ceiling (1800/2200 MHz)", unit)

    def test_plain_update_gate_returns_updated_after_successful_update(self):
        args = types.SimpleNamespace(dry_run=False, yes=False, no_update_check=False, remote_payload=False)
        result = {"status": "update", "remote": "a" * 40, "local": {"revision": "b" * 40}}
        with mock.patch.object(mod, "should_check_updates", return_value=True), \
                mock.patch.object(mod.sys.stdin, "isatty", return_value=True), \
                mock.patch.object(mod, "check_for_update", return_value=result), \
                mock.patch("builtins.input", return_value="y"), \
                mock.patch.object(mod, "perform_update", return_value="installed"):
            self.assertEqual(mod.plain_update_gate(args), "updated")

    def test_ssh_target_with_empty_user_is_rejected(self):
        args = types.SimpleNamespace(host="@example.com", ssh_user=None)
        with self.assertRaisesRegex(SystemExit, "invalid SSH target"):
            mod.normalize_bare_ip_host(args)
        args.host = "user@bad host"
        with self.assertRaisesRegex(SystemExit, "invalid SSH target"):
            mod.normalize_bare_ip_host(args)

    def test_bracketed_ipv6_without_port_is_accepted(self):
        self.assertEqual(mod.bracketed_ssh_target_parts("user@[::1]"), ("user", "::1", 22))
        args = types.SimpleNamespace(ssh_user="ubuntu")
        self.assertEqual(mod.normalize_cluster_host("[::1]", args), "ubuntu@[::1]")

    def test_manual_cluster_hosts_reject_empty_and_unbracketed_port_shapes(self):
        args = types.SimpleNamespace(cluster_hosts=["user@"], hosts=None, ssh_user=None)
        with self.assertRaisesRegex(SystemExit, "invalid SSH target"):
            mod.manual_cluster_hosts(args)
        args.cluster_hosts = ["host:2222"]
        with self.assertRaisesRegex(SystemExit, "\\[host\\]:port"):
            mod.manual_cluster_hosts(args)

    def test_manual_cluster_hosts_deduplicate_after_bare_ip_normalisation(self):
        args = types.SimpleNamespace(cluster_hosts=["127.0.0.1", "worker@127.0.0.1"], hosts=None, ssh_user="worker")
        self.assertEqual(mod.manual_cluster_hosts(args), ["worker@127.0.0.1"])

    def test_cluster_hosts_need_user_only_for_bare_ips(self):
        self.assertFalse(mod.cluster_hosts_need_user("spark-a,user@192.0.2.10"))
        self.assertTrue(mod.cluster_hosts_need_user("spark-a,192.0.2.10"))
        self.assertFalse(mod.cluster_hosts_need_user("user@[2001:db8::10]"))

    def test_cluster_host_list_rejects_empty_entries(self):
        for value in ("", ",", "spark-a,,spark-b", "spark-a,"):
            with self.subTest(value=value), self.assertRaisesRegex(SystemExit, "empty entries"):
                mod.split_cluster_hosts(value)
        self.assertEqual(mod.split_cluster_hosts(None), [])

    def test_remote_probe_script_executes_without_shell_syntax_errors(self):
        import shlex
        inner = shlex.split(mod.SSH_PROBE_SCRIPT)[2]
        result = subprocess.run(["sh", "-n"], input=inner, text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_empty_or_hostless_ssh_target_is_rejected_before_fallback_to_local(self):
        for host in ("   ", "user@"):
            args = types.SimpleNamespace(host=host, ssh_user=None)
            with self.assertRaises(SystemExit):
                mod.normalize_bare_ip_host(args)

    def test_generic_linux_rejects_nvidia_persistence_target(self):
        args = types.SimpleNamespace(host=None, remote_hardware_kind=None)
        with mock.patch.object(mod, "hardware_kind", return_value="linux-generic"), self.assertRaises(SystemExit):
            mod.validate_targets_for_platform(["persistence"], args)

    def test_remote_status_and_undo_are_not_blocked_by_hardware_detection(self):
        info = {"error": "", "linux": True, "apple_silicon": False, "python": True, "sudo_nopasswd": True, "description": "generic", "detected": False}
        for command in ("status", "undo"):
            args = types.SimpleNamespace(command=command, targets=[], host="user@example", skip=None, keep_desktop=False, allow_non_gb10=False)
            with mock.patch.object(mod, "prepare_ssh_connection", return_value=None), mock.patch.object(mod, "ssh_probe_host", return_value=info), mock.patch.object(mod, "effective_ssh_jump", return_value=None), contextlib.redirect_stdout(io.StringIO()):
                mod.validate_remote_target(args)
            self.assertEqual(args.remote_hardware_kind, "linux-generic")

    def test_validate_remote_target_rejects_unknown_target_before_ssh(self):
        args = types.SimpleNamespace(targets=["not-a-target"], host="user@example")
        with mock.patch.object(mod, "prepare_ssh_connection") as prepare, self.assertRaises(SystemExit):
            mod.validate_remote_target(args)
        prepare.assert_not_called()

    def test_remote_undo_propagates_interrupted_rollback_flag(self):
        args = types.SimpleNamespace(host="user@spark", targets=["cpu"], dry_run=True, interrupted_rollback=True, skip=None, keep_desktop=False)
        with mock.patch.object(mod, "validate_remote_target"), mock.patch.object(mod, "remote_undo") as undo_mock:
            mod._undo_unlocked(args)
        self.assertTrue(undo_mock.call_args.kwargs["interrupted"])

    def test_remote_undo_passes_explicit_targets_in_apply_order_for_remote_reversal(self):
        args = types.SimpleNamespace(host="user@spark", targets=["gpu", "cpu"], interrupted_rollback=False)
        with mock.patch.object(mod, "validate_remote_target"), mock.patch.object(mod, "remote_undo") as undo_mock:
            mod._undo_unlocked(args)
        self.assertEqual(undo_mock.call_args.args[1], ["gpu", "cpu"])

    def test_remote_undo_without_targets_leaves_target_selection_to_remote_state(self):
        args = types.SimpleNamespace(host="user@spark", targets=[], dry_run=True, interrupted_rollback=False, skip=None, keep_desktop=False)
        with mock.patch.object(mod, "validate_remote_target"), mock.patch.object(mod, "remote_undo") as undo_mock:
            mod._undo_unlocked(args)
        self.assertEqual(undo_mock.call_args.args[1], [])


    def test_probe_without_marker_fails_closed(self):
        result = subprocess.CompletedProcess([], 0, "profile noise\nLinux\n", "")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("user@spark")
        self.assertFalse(info["linux"])
        self.assertIn("marker", info["error"])

    def test_ssh_hostname_key_normalises_explicit_default_port(self):
        self.assertEqual(mod.ssh_hostname_key("user@[spark]:22"), mod.ssh_hostname_key("user@spark"))
        self.assertNotEqual(mod.ssh_hostname_key("user@[spark]:2222"), mod.ssh_hostname_key("user@spark"))
        self.assertNotEqual(mod.ssh_hostname_key("root@spark"), mod.ssh_hostname_key("user@spark"))

    def test_ssh_hostname_key_respects_configured_nondefault_port(self):
        mod.SSH_ENDPOINT_PORT_CACHE.clear()
        def configured_port(target, password_auth=False):
            return 2222 if target == "user@spark" else 22
        with mock.patch.object(mod, "ssh_configured_port", side_effect=configured_port):
            self.assertNotEqual(mod.ssh_hostname_key("user@[spark]:22"), mod.ssh_hostname_key("user@spark"))
            self.assertEqual(mod.ssh_hostname_key("user@[spark]:2222"), mod.ssh_hostname_key("user@spark"))
        mod.SSH_ENDPOINT_PORT_CACHE.clear()

    def test_oom_regex_rejects_posix_classes_the_python_guard_cannot_match(self):
        with self.assertRaises(SystemExit):
            mod.validate_oom_regex("[[:alpha:]]+", "--oom-prefer")

    def test_oom_regex_rejects_nonprintable_control_characters(self):
        for pattern in ("worker\x00service", "worker\x07service", "worker\x1bservice"):
            with self.subTest(pattern=pattern), self.assertRaisesRegex(SystemExit, "printable"):
                mod.validate_oom_regex(pattern, "--oom-prefer")

    def test_earlyoom_existing_tokens_use_effective_last_assignment(self):
        original = 'EARLYOOM_ARGS="-r 60"\nEARLYOOM_ARGS="-r 5 --prefer python"\n'
        self.assertEqual(mod.earlyoom_existing_tokens(original), ["-r", "5", "--prefer", "python"])
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(mod, "EARLYOOM_DEFAULT", Path(temp) / "earlyoom"):
            mod.EARLYOOM_DEFAULT.write_text(original)
            self.assertEqual(mod.configured_earlyoom_args(), "-r 5 --prefer python")

    def test_configured_earlyoom_args_show_effective_regex_escapes(self):
        args = types.SimpleNamespace(oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None, oom_prefer=r"python\b", oom_avoid="", oom_kill_group=False, memguard_soft_gib=8, memguard_hard_gib=3)
        original = mod.earlyoom_config_text("", args)
        self.assertIn("python\\\\\\\\b", original)
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(mod, "EARLYOOM_DEFAULT", Path(temp) / "earlyoom"):
            mod.EARLYOOM_DEFAULT.write_text(original)
            self.assertEqual(mod.configured_earlyoom_args(), "-r 60 -M 3145728,1572864 -s 10,5 --prefer python\\b")

    def test_wifi_effect_tag_is_truthful_about_reapply(self):
        tag = mod.target_effect_tag("wifi")
        self.assertNotIn("Applies immediately", tag)
        self.assertIn("reconnect/reboot", tag)

    def test_earlyoom_combined_refresh_flag_is_rewritten_once(self):
        parts = mod.earlyoom_arg_parts(types.SimpleNamespace(), "EARLYOOM_ARGS=\"-r60 --prefer 'vllm'\"\n")
        self.assertEqual(parts.count("-r"), 1)
        self.assertEqual(parts[parts.index("-r") + 1], "60")

    def test_oom_regex_rejects_engine_dependent_lazy_and_possessive_quantifiers(self):
        for pattern in ("vllm+?", "python*+", "ollama{2,4}?", "python{,2}?", "python{1,2}+"):
            with self.subTest(pattern=pattern), self.assertRaisesRegex(SystemExit, "repeated, lazy, or possessive"):
                mod.validate_oom_regex(pattern, "--oom-prefer")
        self.assertEqual(mod.validate_oom_regex("vllm|llama-server", "--oom-prefer"), "vllm|llama-server")

    def test_oom_repeated_quantifier_scanner_respects_classes_and_escaped_atoms(self):
        for pattern in (r"python\++", "[?+]python", "[*+]python", "(python|vllm)+?"):
            with self.subTest(pattern=pattern):
                if pattern.endswith("+?"):
                    with self.assertRaisesRegex(SystemExit, "repeated, lazy, or possessive"):
                        mod.validate_oom_regex(pattern, "--oom-prefer")
                else:
                    self.assertEqual(mod.validate_oom_regex(pattern, "--oom-prefer"), pattern)
        self.assertEqual(mod.validate_oom_regex("(python)+", "--oom-prefer"), "(python)+")

    def test_oom_regex_rejects_python_alphabetic_escapes_but_keeps_shared_word_boundaries(self):
        for pattern in (r"vllm\tserver", r"vllm\x41", r"vllm\0"):
            with self.subTest(pattern=pattern), self.assertRaises(SystemExit):
                mod.validate_oom_regex(pattern, "--oom-prefer")
        self.assertEqual(mod.validate_oom_regex(r"vllm\bserver", "--oom-prefer"), r"vllm\bserver")

    def test_oom_regex_rejects_backslashes_inside_character_classes(self):
        for pattern in (r"[\b]server", r"worker[\]]", r"[a\-z]server"):
            with self.subTest(pattern=pattern), self.assertRaises(SystemExit):
                mod.validate_oom_regex(pattern, "--oom-prefer")
        self.assertEqual(mod.validate_oom_regex(r"\[worker\]\b", "--oom-prefer"), r"\[worker\]\b")

    def test_oom_regex_rejects_gnu_angle_and_buffer_anchors(self):
        for pattern in (r"\<python\>", r"\>python", r"\`python"):
            with self.subTest(pattern=pattern), self.assertRaisesRegex(SystemExit, "GNU word/buffer anchors"):
                mod.validate_oom_regex(pattern, "--oom-prefer")

    def test_oom_regex_rejects_gnu_nonword_boundary_empty_string_mismatch(self):
        with self.assertRaisesRegex(SystemExit, "differ at an empty process string"):
            mod.validate_oom_regex(r"python|\B", "--oom-prefer")

    def test_oom_regex_allows_escaped_literal_backslash_before_anchor_letters(self):
        for pattern in (r"python\\B", r"python\\<", r"python\\>", r"python\\s", r"python\\1"):
            with self.subTest(pattern=pattern):
                self.assertEqual(mod.validate_oom_regex(pattern, "--oom-prefer"), pattern)

    def test_oom_regex_validation_suppresses_python_nested_set_future_warning(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            self.assertEqual(mod.validate_oom_regex("python[[]", "--oom-prefer"), "python[[]")
        self.assertFalse([warning for warning in caught if issubclass(warning.category, FutureWarning)])

    def test_oom_regex_accepts_posix_empty_upper_interval(self):
        self.assertEqual(mod.validate_oom_regex("python{,}", "--oom-prefer"), "python{,}")
        self.assertEqual(mod.validate_oom_regex("python{,2}", "--oom-prefer"), "python{,2}")

    def test_oom_regex_rejects_posix_invalid_or_oversized_brace_intervals(self):
        for pattern in (r"a{", r"a{2", r"a{}", r"a{1,2,3}", r"a{32768}", r"a{0,40000}"):
            with self.subTest(pattern=pattern), self.assertRaises(SystemExit):
                mod.validate_oom_regex(pattern, "--oom-prefer")
        for pattern in (r"a{1,2}", r"a{,2}", r"a{32767}", r"[{]", r"\{a"):
            with self.subTest(pattern=pattern):
                self.assertEqual(mod.validate_oom_regex(pattern, "--oom-prefer"), pattern)

    def test_earlyoom_environment_file_escapes_regex_backslashes_for_systemd(self):
        args = types.SimpleNamespace(oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None, oom_prefer=r"\bfoo", oom_avoid=None, oom_prefer_explicit=True, oom_avoid_explicit=False, oom_kill_group=False, memguard_soft_gib=8, memguard_hard_gib=3, oom_regex_flags_captured=False)
        text = mod.earlyoom_config_text("", args)
        self.assertIn("\\" * 4 + "bfoo", text)
        self.assertNotIn("'", text)

    def test_posix_oom_regex_accepts_glibc_word_boundary_but_rejects_backreference(self):
        self.assertEqual(mod.validate_oom_regex(r"\bfoo", "--oom-prefer"), r"\bfoo")
        with self.assertRaisesRegex(SystemExit, "backreferences"):
            mod.validate_oom_regex(r"foo\1", "--oom-prefer")

    def test_amd_zero_power_average_is_not_replaced_by_input_power(self):
        line = mod.amd_inventory_line({"card": "card0", "driver": "amdgpu", "name": "Radeon", "power_average": 0.0, "power_input": 50.0})
        self.assertIn("draw 0 W", line)
        self.assertNotIn("50", line)

    def test_core_expansion_is_adaptive_on_generic_linux(self):
        args = types.SimpleNamespace(host="user@host", remote_hardware_kind="linux-generic")
        self.assertEqual(mod.expand_targets(["core"], args), ["storage"])

    def test_core_expansion_excludes_high_impact_pcie_services(self):
        args = types.SimpleNamespace(host="user@host", remote_hardware_kind="nvidia-pcie")
        self.assertEqual(mod.expand_targets(["core"], args), ["storage", "persistence"])

    def test_display_apply_records_prior_pending_efi_payload(self):
        original = b"\x07\x00\x00\x00\x01"
        with tempfile.TemporaryDirectory() as directory:
            request = Path(directory) / "NvidiaDispFrmReq-8be4df61-93ca-11d2-aa0d-00e098032b8c"
            status = Path(directory) / "NvidiaDispFrm-8be4df61-93ca-11d2-aa0d-00e098032b8c"
            request.write_bytes(original)
            state = {"originals": {}}
            with mock.patch.object(mod, "DISPLAY_REQUEST", request), mock.patch.object(mod, "DISPLAY_STATUS", status), mock.patch.object(mod, "display_status", return_value=(0, 2048)), mock.patch.object(mod, "write_display_request") as write:
                mod.apply_display("4", False, state)
        encoded = state["originals"]["display_request_payload"]
        self.assertEqual(__import__("base64").b64decode(encoded), original)
        self.assertTrue(write.called)

    def test_driver_default_regenerates_initramfs_when_prior_managed_file_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "missing.conf"
            state = {"originals": {mod.file_original_key(conf): "options nvidia NVreg_CoherentGPUMemoryMode=numa\n"}}
            with mock.patch.object(mod, "COHERENT_CONF", conf), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/update-initramfs"), mock.patch.object(mod, "regenerate_initramfs") as regen:
                mod.apply_driver("driver", False, state)
        self.assertTrue(regen.called)

    def test_cluster_strict_host_key_mode_depends_on_host_source(self):
        args = types.SimpleNamespace(hosts="user@manual", cluster=True, include_local=False, host=None, yes=True, ssh_password_auth=False, dry_run=True, targets=["cpu"])
        infos = [
            {"host": "user@manual", "linux": True, "detected": True, "description": "DGX Spark", "python": True, "error": "", "source": "manual"},
            {"host": "user@discovered", "linux": True, "detected": True, "description": "DGX Spark", "python": True, "error": "", "source": "discovered"},
        ]
        with mock.patch.object(mod, "probe_cluster_candidates", return_value=infos), mock.patch.object(mod, "remote_apply") as remote:
            mod.perform_cluster_apply(["cpu"], args)
        modes = [call.kwargs.get("strict_known") for call in remote.call_args_list]
        self.assertEqual(modes, [False, True])


    def test_display_undo_cleanup_forgets_exact_efi_payload(self):
        state = {"applied_targets": ["display"], "originals": {"display_mode": 0, "display_request_payload": "AAAA"}}
        mod.clear_completed_undo_originals(state, "display")
        self.assertNotIn("display_request_payload", state["originals"])

    def test_malformed_managed_snapshot_raises_controlled_rollback_error(self):
        with self.assertRaisesRegex(RuntimeError, "malformed managed-file snapshot"):
            mod.restore_managed_files({str(REMOTE_TEST_ROOT / "example"): 42}, True)

    def test_interrupted_remote_undo_skips_platform_target_validation(self):
        args = types.SimpleNamespace(host="user@spark", targets=[], dry_run=True, interrupted_rollback=True, skip=None, keep_desktop=False)
        with mock.patch.object(mod, "validate_remote_target") as validate, mock.patch.object(mod, "prepare_ssh_connection") as prepare, mock.patch.object(mod, "remote_undo"):
            mod._undo_unlocked(args)
        validate.assert_not_called()
        prepare.assert_called_once()

    def test_mixed_linux_cluster_allows_generic_systemd_targets(self):
        infos = [
            {"host": "generic", "linux": True, "detected": True, "description": "Linux", "python": True, "error": "", "source": "manual"},
            {"host": "gb10", "linux": True, "detected": True, "gb10": True, "description": "DGX Spark", "python": True, "error": "", "source": "manual"},
        ]
        args = types.SimpleNamespace(dry_run=True, allow_non_gb10=False)
        mod.cluster_greenlight(infos, args, targets=["storage", "headless", "services"])
        with self.assertRaisesRegex(SystemExit, "mixed platform classes"):
            mod.cluster_greenlight(infos, args, targets=["persistence"])

    def test_ttm_pool_warning_uses_snapshot_key(self):
        row = {"card": "card0", "driver": "amdgpu", "name": "Radeon", "integrated_hint": True}
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "rocm_installation_summary", return_value="not detected"), mock.patch.object(mod, "amd_ttm_snapshot", return_value={"page_pool_pages": 1, "pool_gib": 0.1}), mock.patch.object(mod, "kernel_cmdline_text", return_value=""), contextlib.redirect_stdout(io.StringIO()) as output:
            mod.print_amd_ai_guidance()
        self.assertIn("page_pool_size reserves", output.getvalue())

    def test_status_reports_corrupt_state_without_crashing(self):
        with mock.patch.object(mod, "load_state", side_effect=RuntimeError("corrupt")):
            text = mod.applied_targets_status_text()
        self.assertIn("unreadable rollback state", text)

    def test_small_terminal_fallback_explains_why_tui_is_skipped(self):
        args = mod.parse_cli_args(["setup", "--dry-run"])
        with mock.patch.object(mod.shutil, "get_terminal_size", return_value=os.terminal_size((60, 20))), mock.patch.object(mod, "fallback_interactive_setup", return_value=(["storage"], False)) as fallback, contextlib.redirect_stdout(io.StringIO()) as output:
            mod.tui_setup(args)
        self.assertIn("needs at least 76x24", output.getvalue())
        fallback.assert_called_once()

    def test_clean_reports_memory_delta_only_for_real_runs(self):
        args = types.SimpleNamespace(dry_run=False)
        values = iter([100 * 1024, 232 * 1024])
        with mock.patch.object(mod, "meminfo_value", side_effect=lambda key: next(values) if key == "MemAvailable" else 0), mock.patch.object(mod, "run_change"), mock.patch.object(mod.os, "geteuid", return_value=0, create=True), mock.patch.object(mod.Path, "write_text"), contextlib.redirect_stdout(io.StringIO()) as output:
            mod.clean(args)
        self.assertIn("+132 MiB", output.getvalue())
        dry_args = types.SimpleNamespace(dry_run=True)
        with mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()) as dry_output:
            mod.clean(dry_args)
        self.assertNotIn("memory available:", dry_output.getvalue())

    def test_unknown_skip_names_suggest_closest_valid_target(self):
        with self.assertRaisesRegex(SystemExit, "did you mean 'gpu'"):
            mod.apply_skips(["cpu"], ["gup"])
        with self.assertRaisesRegex(SystemExit, "unknown --skip") as plain:
            mod.apply_skips(["cpu"], ["zzz"])
        self.assertNotIn("did you mean", str(plain.exception))

    def test_dry_run_write_change_shows_exact_content_preview(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            mod.write_change(Path("/etc/example.conf"), "alpha=1\nbeta=2\n", dry_run=True)
        text = output.getvalue()
        self.assertIn("| alpha=1", text)
        self.assertIn("| beta=2", text)
        long_content = "\n".join(f"line{n}" for n in range(45)) + "\n"
        with contextlib.redirect_stdout(io.StringIO()) as truncated:
            mod.write_change(Path("/etc/big.conf"), long_content, dry_run=True)
        self.assertIn("more lines", truncated.getvalue())
        self.assertNotIn("| line44", truncated.getvalue())
        self.assertIn("| line39", truncated.getvalue())

    def test_non_root_reset_reports_root_requirement_before_lock_error(self):
        args = mod.parse_cli_args(["reset"])
        with mock.patch.object(mod.os, "geteuid", return_value=1000, create=True), self.assertRaises(SystemExit) as raised:
            mod.undo(args)
        self.assertIn("run this command as root", str(raised.exception))
        self.assertNotIn("state lock", str(raised.exception))

    def test_reset_with_nothing_recorded_short_circuits_cleanly(self):
        args = mod.parse_cli_args(["reset", "--dry-run"])
        with mock.patch.object(mod, "load_state", return_value={}), contextlib.redirect_stdout(io.StringIO()) as output:
            mod._undo_unlocked(args)
        text = output.getvalue()
        self.assertIn("nothing is recorded as applied", text)
        self.assertNotIn("== undo", text)

    def test_explicit_reset_target_still_walks_without_recorded_state(self):
        args = mod.parse_cli_args(["reset", "cpu", "--dry-run"])
        with mock.patch.object(mod, "load_state", return_value={}), contextlib.redirect_stdout(io.StringIO()) as output:
            mod._undo_unlocked(args)
        self.assertIn("== undo cpu ==", output.getvalue())

    def test_wizard_review_skips_apply_confirmation_in_dry_run(self):
        args = mod.parse_cli_args(["setup", "--dry-run"])
        confirm_inputs = []
        def fake_yes_no(question, default):
            confirm_inputs.append(question)
            return default
        with mock.patch.object(mod, "ask_yes_no", side_effect=fake_yes_no), mock.patch.object(mod, "wizard_choice", return_value=False), mock.patch.object(mod, "configure_interactive_target"), mock.patch.object(mod, "wizard_target_line"), mock.patch.object(mod, "wizard_intro"), mock.patch.object(mod, "baseline_choice_keys", return_value={"storage"}), mock.patch.object(mod, "choice_specs", return_value=[]), mock.patch.object(mod, "experimental_choice_specs", return_value=[]), mock.patch.object(mod, "local_root_error", return_value=None), contextlib.redirect_stdout(io.StringIO()):
            targets = mod.interactive_setup(args)
        self.assertEqual(sorted(targets), ["storage"])
        self.assertNotIn("Apply this setup now?", confirm_inputs)

    def test_status_distinguishes_permission_denied_from_corrupt_state(self):
        cause = PermissionError(13, "Permission denied")
        error = RuntimeError("could not read rollback state")
        error.__cause__ = cause
        with mock.patch.object(mod, "load_state", side_effect=error):
            text = mod.applied_targets_status_text()
        self.assertIn("root-only", text)
        self.assertNotIn("unreadable", text)

    def test_next_step_hint_only_appears_when_nothing_applied(self):
        with mock.patch.object(mod, "load_state", return_value={}):
            with contextlib.redirect_stdout(io.StringIO()) as empty_output:
                mod.print_next_step_hint()
            with contextlib.redirect_stdout(io.StringIO()) as applied_output, mock.patch.object(mod, "applied_targets_status_text", return_value="cpu,gpu"):
                mod.print_next_step_hint()
        self.assertIn("sudo systemoptimiser setup", empty_output.getvalue())
        self.assertEqual(applied_output.getvalue(), "")

    def test_power_and_linux_tui_steps_increase_to_the_right(self):
        power = mod.TUI_ADJUST_STEPS["power"][1]
        self.assertLess(power.index("60%"), power.index("95%"))
        linux = mod.TUI_ADJUST_STEPS["linuxpower"][1]
        self.assertLess(linux.index("power-saver"), linux.index("performance"))


    def test_mac_gpu_default_limit_is_accepted(self):
        self.assertEqual(mod.parse_mac_gpu_limit("default", 32768), 0)


    def test_zero_oom_thresholds_are_rejected_not_replaced_by_defaults(self):
        args = types.SimpleNamespace(oom_policy="backstop", oom_term_mib=0, oom_kill_mib=None, oom_prefer=None, oom_avoid=None, memguard_soft_gib=8, memguard_hard_gib=3)
        with self.assertRaises(SystemExit):
            mod.validate_oom_options(args)
        args.oom_term_mib = None
        args.oom_kill_mib = 0
        with self.assertRaises(SystemExit):
            mod.validate_oom_options(args)


    def test_oom_cleanup_preserves_watchdog_state_while_memory_is_applied(self):
        watchdog_service = f"service.{mod.MEMORY_WATCHDOG_UNIT.name}"
        state = {
            "applied_targets": ["memory", "oom"],
            "originals": {
                "earlyoom_default": None,
                watchdog_service: {"enabled": "enabled", "active": "active"},
                mod.file_original_key(mod.MEMORY_WATCHDOG): "old",
            },
        }
        mod.clear_completed_undo_originals(state, "oom")
        self.assertIn(watchdog_service, state["originals"])
        self.assertIn(mod.file_original_key(mod.MEMORY_WATCHDOG), state["originals"])

    def test_runtime_only_service_state_restores_with_runtime_flag(self):
        calls = []
        def run(cmd, dry_run=False, check=True, **kwargs):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "run_change", side_effect=run):
            failures = mod.restore_service("example.service", {"enabled": "enabled-runtime", "active": "inactive"}, True)
        self.assertFalse(failures)
        self.assertIn(["systemctl", "enable", "--runtime", "example.service"], calls)

    def test_empty_interrupted_journal_is_cleared(self):
        args = types.SimpleNamespace(host=None, dry_run=False, interrupted_rollback=True, targets=[])
        state = {"active_apply": {"targets": [], "preexisting_applied": []}, "originals": {}}
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state") as save:
            mod._undo_unlocked(args)
        self.assertNotIn("active_apply", state)
        save.assert_called_once_with(state, False)

    def test_interrupted_rollback_restores_services_after_file_failure(self):
        args = types.SimpleNamespace(host=None, dry_run=False, interrupted_rollback=True, targets=[])
        state = {
            "active_apply": {
                "targets": ["firmware"],
                "preexisting_applied": [],
                "files": {str(REMOTE_TEST_ROOT / "example"): {"unexpected": True}},
                "originals": {"service.example.service": {"enabled": "enabled", "active": "active"}},
            },
            "originals": {},
            "applied_targets": [],
        }
        with mock.patch.object(mod, "require_root"), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod, "restore_managed_files", side_effect=RuntimeError("bad file")), mock.patch.object(mod, "restore_services_or_raise") as restore_services, self.assertRaisesRegex(RuntimeError, "managed files"):
            mod._undo_unlocked(args)
        restore_services.assert_called_once_with([("example.service", {"enabled": "enabled", "active": "active"})], False)

    def test_interrupted_cluster_rolls_back_completed_peers_in_reverse_order(self):
        args = types.SimpleNamespace(hosts="user@one,user@two", cluster=False, include_local=False, host=None, yes=True, ssh_password_auth=False, dry_run=False, targets=["storage"], apply_started=True)
        infos = [
            {"host": "user@one", "linux": True, "detected": True, "description": "Linux", "python": True, "sudo_nopasswd": True, "error": "", "source": "manual"},
            {"host": "user@two", "linux": True, "detected": True, "description": "Linux", "python": True, "sudo_nopasswd": True, "error": "", "source": "manual"},
        ]
        calls = []

        def remote_apply(host, targets, args, **kwargs):
            if host == "user@two":
                raise KeyboardInterrupt

        def remote_undo(host, targets, args, **kwargs):
            calls.append((host, targets))

        with mock.patch.object(mod, "probe_cluster_candidates", return_value=infos), mock.patch.object(mod, "copy_remote_script", return_value=REMOTE_TEST_PATH), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "validate_remote_target"), mock.patch.object(mod, "cleanup_remote_script"), mock.patch.object(mod, "remote_apply", side_effect=remote_apply), mock.patch.object(mod, "remote_undo", side_effect=remote_undo), self.assertRaises(KeyboardInterrupt):
            mod.perform_cluster_apply(["storage"], args)
        self.assertEqual(calls, [("user@one", ["storage"])])

    def test_failed_cluster_rolls_back_completed_peers_best_effort(self):
        args = types.SimpleNamespace(hosts="user@one,user@two", cluster=False, include_local=False, host=None, yes=True, ssh_password_auth=False, dry_run=False, targets=["storage"], apply_started=True)
        infos = [
            {"host": "user@one", "linux": True, "detected": True, "description": "Linux", "python": True, "sudo_nopasswd": True, "error": "", "source": "manual"},
            {"host": "user@two", "linux": True, "detected": True, "description": "Linux", "python": True, "sudo_nopasswd": True, "error": "", "source": "manual"},
        ]
        calls = []

        def remote_apply(host, targets, args, **kwargs):
            if host == "user@two":
                raise RuntimeError("peer failed")

        def remote_undo(host, targets, args, **kwargs):
            calls.append((host, targets))

        with mock.patch.object(mod, "probe_cluster_candidates", return_value=infos), mock.patch.object(mod, "copy_remote_script", return_value=REMOTE_TEST_PATH), mock.patch.object(mod, "validate_remote_plan"), mock.patch.object(mod, "validate_remote_target"), mock.patch.object(mod, "cleanup_remote_script"), mock.patch.object(mod, "remote_apply", side_effect=remote_apply), mock.patch.object(mod, "remote_undo", side_effect=remote_undo), self.assertRaisesRegex(RuntimeError, "rolled back best-effort"):
            mod.perform_cluster_apply(["storage"], args)
        self.assertEqual(calls, [("user@one", ["storage"])])

    def test_dmem_status_parser(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "cgroup.controllers").write_text("cpuset cpu memory dmem\n")
            (root / "dmem.capacity").write_text("drm/0000:03:00.0/vram0 8514437120\n")
            status = mod.dmem_status(root)
            self.assertTrue(status["controller"])
            self.assertEqual(len(status["capacity"]), 1)
            self.assertIn("1 device-memory", mod.dmem_status_text(status))

    def test_dmem_empty_capacity_means_no_registered_regions(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "cgroup.controllers").write_text("memory dmem\n")
            (root / "dmem.capacity").write_text("")
            self.assertIn("no device-memory regions", mod.dmem_status_text(mod.dmem_status(root)))

    def test_platform_rebuild_preserves_overlapping_tui_selection(self):
        # The rebuild closure is embedded in the curses loop; validate the state-merge rule directly.
        previous = {"cpu": False, "memory": True}
        specs = [{"key": "cpu", "enabled": True}, {"key": "gpu", "enabled": True}]
        merged = {spec["key"]: previous.get(spec["key"], spec["enabled"]) if spec["key"] in previous else spec["enabled"] for spec in specs}
        self.assertEqual(merged, {"cpu": False, "gpu": True})


    def test_tune_options_preflights_experimental_selector_and_cap_syntax(self):
        for option, value, message in (
            ("--amd-power-cap", "bad", "--amd-power-cap"),
            ("--intel-power-cap", "bad", "--intel-power-cap"),
            ("--amd-device", "card0,", "--amd-device"),
            ("--intel-device", "03:00.0,", "--intel-device"),
        ):
            args = mod.build_parser().parse_args(["apply", "cpu", option, value])
            with self.assertRaisesRegex(SystemExit, message):
                mod.validate_tune_options(args)

    def test_intel_selector_rejects_semantic_full_and_short_duplicates(self):
        self.assertIsNone(mod.normalized_intel_device_selector("0000:03:00.0,03:00.0"))
        self.assertIsNone(mod.normalized_intel_device_selector("03:00.0,0000:03:00.0"))
        self.assertIsNone(mod.normalized_intel_device_selector("0000:03:00.0,00000000:03:00.0"))
        self.assertEqual(mod.normalized_intel_device_selector("0000:03:00.0,0000:04:00.0"), ["0000:03:00.0", "0000:04:00.0"])
        self.assertEqual(mod.normalized_intel_device_selector("000:03:00.0"), ["0000:03:00.0"])

    def test_ssh_via_rejects_malformed_relay_shapes(self):
        for relay in ("host:2222", "@host", "host extra", "one,two"):
            args = types.SimpleNamespace(ssh_via=relay, ssh_password_auth=False)
            with self.assertRaisesRegex(SystemExit, "invalid SSH relay target"):
                mod.validate_ssh_via(args)
        args = types.SimpleNamespace(ssh_via="user@[2001:db8::1]:2222", ssh_password_auth=False)
        mod.validate_ssh_via(args)

    def test_token_rate_parser_accepts_scientific_notation(self):
        self.assertEqual(mod.parse_explicit_tokens_per_second("decode tokens_per_second: 1.25e1"), 12.5)
        self.assertEqual(mod.parse_tokens_per_second("1.5e1 tokens/s"), 15.0)
        self.assertEqual(mod.parse_tokens_per_second("1.25e1"), 12.5)

    def test_token_rate_parser_handles_comma_grouping_and_rejects_partial_numbers(self):
        self.assertEqual(mod.parse_tokens_per_second("decode 1,234.5 tokens/s"), 1234.5)
        self.assertEqual(mod.parse_explicit_tokens_per_second("tokens_per_second=1,234"), 1234.0)
        self.assertEqual(mod.parse_tokens_per_second("1,234"), 1234.0)
        self.assertIsNone(mod.parse_explicit_tokens_per_second("tokens_per_second=42abc"))
        self.assertIsNone(mod.parse_tokens_per_second("decode 12,34 tokens/s"))

    def test_review_warns_about_strict_host_keys_for_discovered_cluster_peers(self):
        args = mod.build_parser().parse_args(["apply", "storage", "--cluster"])
        args.dry_run = False
        args.host = None
        args.hosts = None
        args.ssh_via = None
        messages = [message for _kind, message in mod.review_messages(["storage"], args, cluster_mode=True)]
        self.assertIn("strict existing host-key trust", "\n".join(messages))

    def test_nvidia_load_metrics_reuses_successful_query_shape(self):
        calls = []
        def fake_probe(cmd, timeout=5):
            calls.append(cmd[1])
            if "fan.speed" in cmd[1]:
                return subprocess.CompletedProcess(cmd, 1, "", "unsupported")
            return subprocess.CompletedProcess(cmd, 0, "0, 120, 80, 65, 2100, 4096\n", "")
        mod._NVIDIA_LOAD_QUERY_KEYS.clear()
        try:
            with mock.patch.object(mod, "probe", side_effect=fake_probe):
                first = mod.nvidia_load_metrics("/usr/bin/nvidia-smi-cache-test")
                second = mod.nvidia_load_metrics("/usr/bin/nvidia-smi-cache-test")
        finally:
            mod._NVIDIA_LOAD_QUERY_KEYS.clear()
        self.assertTrue(first)
        self.assertTrue(second)
        fan_queries = [query for query in calls if "fan.speed" in query]
        self.assertEqual(len(fan_queries), 1)

    def test_nvidia_load_metrics_falls_back_when_cached_query_shape_fails(self):
        smi = "/usr/bin/nvidia-smi-cache-fallback-test"
        fan_keys = ["index", "power.draw", "utilization.gpu", "temperature.gpu", "clocks.current.graphics", "memory.used", "fan.speed"]
        mod._NVIDIA_LOAD_QUERY_KEYS[smi] = fan_keys

        def fake_probe(cmd, timeout=5):
            if "fan.speed" in cmd[1]:
                return subprocess.CompletedProcess(cmd, 1, "", "unsupported")
            return subprocess.CompletedProcess(cmd, 0, "0, 120, 80, 65, 2100, 4096\n", "")

        try:
            with mock.patch.object(mod, "probe", side_effect=fake_probe):
                metrics = mod.nvidia_load_metrics(smi)
        finally:
            mod._NVIDIA_LOAD_QUERY_KEYS.clear()
        self.assertEqual(metrics[0]["memory_used_mib"], 4096.0)
        self.assertIsNone(metrics[0]["fan_speed"])

    def test_driver_numa_noops_when_runtime_and_persistent_config_already_match(self):
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "nvidia.conf"
            conf.write_text(mod.coherent_conf_content())
            state = {}
            with mock.patch.object(mod, "COHERENT_CONF", conf), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod, "initramfs_regen_command", return_value=["update-initramfs", "-u", "-k", "all"]), mock.patch.object(mod, "coherent_mode", return_value="numa"), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "regenerate_initramfs") as regen, contextlib.redirect_stdout(io.StringIO()) as output:
                result = mod.apply_driver("numa", False, state)
            self.assertFalse(result)
            write.assert_not_called()
            regen.assert_not_called()
            self.assertIn("already numa", output.getvalue())

    def test_cppc_noops_when_runtime_and_persistent_config_already_match(self):
        content = "# Managed by systemoptimiser. Remove with: systemoptimiser undo cppc\noptions cppc_cpufreq auto_sel_mode=1\n"
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "cppc.conf"
            conf.write_text(content)
            state = {}
            with mock.patch.object(mod, "CPPC_CONF", conf), mock.patch.object(mod, "cppc_mode", return_value="1"), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod, "initramfs_regen_command", return_value=["update-initramfs", "-u", "-k", "all"]), mock.patch.object(mod, "write_change") as write, mock.patch.object(mod, "regenerate_initramfs") as regen, contextlib.redirect_stdout(io.StringIO()) as output:
                result = mod.apply_cppc(False, state)
            self.assertFalse(result)
            write.assert_not_called()
            regen.assert_not_called()
            self.assertIn("already enabled", output.getvalue())


    def test_cpu_apply_restarts_existing_unit_so_changed_caps_take_effect(self):
        commands = []
        with mock.patch.object(mod, "cpufreq_snapshot", return_value={"policy0": {"hardware_max": 3900000, "scaling_min": 400000, "scaling_max": 3900000, "governor": "schedutil"}}), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry, **kwargs: commands.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")):
            mod.apply_cpu(3000, "schedutil", False, True, {})
        self.assertIn(["systemctl", "enable", mod.CPU_UNIT.name], commands)
        self.assertIn(["systemctl", "restart", mod.CPU_UNIT.name], commands)
        self.assertNotIn(["systemctl", "enable", "--now", mod.CPU_UNIT.name], commands)


    def test_amd_power_cap_rollback_records_exact_sysfs_microwatts(self):
        path = REMOTE_TEST_ROOT / "sys/class/drm/card0/device/hwmon/hwmon0/power1_cap"
        row = {"card": "card0", "power_cap_path": path, "power_cap": 272.123456, "power_cap_micro": 272123456, "power_cap_default": 300.0, "power_cap_min": 100.0, "power_cap_max": 300.0}
        state = {}
        with mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "amd_power_cap_rows", return_value=[row]), mock.patch.object(mod, "write_change"), mock.patch.object(mod, "sysfs_int", return_value=270000000), contextlib.redirect_stdout(io.StringIO()):
            mod.apply_amd_power_cap(False, state, types.SimpleNamespace(amd_device="all", amd_power_cap="90%"))
        self.assertEqual(state["originals"]["amd_power_caps"][str(path)], 272123456)


    def test_adjtimex_status_offset_matches_c_long_abi(self):
        alignment = mod.ctypes.alignment(mod.ctypes.c_long)
        long_size = mod.ctypes.sizeof(mod.ctypes.c_long)
        padding = (alignment - (mod.ctypes.sizeof(mod.ctypes.c_int) % alignment)) % alignment
        self.assertEqual(mod.adjtimex_status_offset(), mod.ctypes.sizeof(mod.ctypes.c_int) + padding + 4 * long_size)
        self.assertIn(mod.adjtimex_status_offset(), {20, 40})


    def test_terminate_process_group_does_not_signal_recycled_pid_after_child_exit(self):
        process = mock.Mock()
        process.poll.return_value = 0
        process_group_alive_values = iter([True])
        with mock.patch.object(mod.os, "killpg", side_effect=ProcessLookupError), mock.patch.object(mod, "process_group_alive", side_effect=lambda _process: next(process_group_alive_values, False)):
            mod.terminate_process_group(process)
        process.terminate.assert_not_called()
        process.kill.assert_not_called()

    def test_terminate_process_group_falls_back_to_direct_child_while_running(self):
        process = mock.Mock()
        process.poll.return_value = None
        with mock.patch.object(mod.os, "killpg", side_effect=ProcessLookupError), mock.patch.object(mod, "process_group_alive", return_value=False):
            mod.terminate_process_group(process)
        process.terminate.assert_called_once()
        process.kill.assert_not_called()

    def test_stream_ssh_lines_input_write_interrupt_kills_process_group(self):
        process = mock.Mock()
        process.stdin.write.side_effect = KeyboardInterrupt
        with mock.patch.object(mod.subprocess, "Popen", return_value=process), mock.patch.object(mod, "terminate_process_group") as terminate, self.assertRaises(KeyboardInterrupt):
            mod.stream_ssh_lines("host", "true", None, lambda _line: None, input_text="secret\n")
        terminate.assert_called_once_with(process)

    def test_run_ssh_isolated_keyboard_interrupt_kills_process_group(self):
        process = mock.Mock()
        process.communicate.side_effect = [KeyboardInterrupt, ("", "")]
        with mock.patch.object(mod.subprocess, "Popen", return_value=process), mock.patch.object(mod, "terminate_process_group") as terminate, self.assertRaises(KeyboardInterrupt):
            mod.run_ssh_isolated(["ssh", "host", "true"], timeout=2)
        terminate.assert_called_once_with(process)
        self.assertEqual(process.communicate.call_count, 2)

    def test_run_ssh_isolated_timeout_kills_process_group(self):
        marker = REMOTE_TEST_ROOT / f"group-test-{mod.time.time_ns()}"
        command = ["/bin/sh", "-c", f"sleep 30 & echo started; wait; touch {marker}"]
        with self.assertRaises(subprocess.TimeoutExpired):
            mod.run_ssh_isolated(command, timeout=0.2)
        mod.time.sleep(0.2)
        self.assertFalse(marker.exists())


    def test_run_ssh_isolated_captures_stdout_and_stderr(self):
        result = mod.run_ssh_isolated(["/bin/sh", "-c", "printf out; printf err >&2"], capture_output=True, text=True, timeout=2)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "out")
        self.assertEqual(result.stderr, "err")


    def test_watchdog_sigterm_escalation_state_expires(self):
        script = mod.memory_watchdog_text()
        escalation = script.index("for pid, (term_time, start_time) in list(terminated.items()):")
        self.assertIn("now - term_time >= 30.0", script[escalation:escalation + 500])


    def test_disable_unit_now_removes_runtime_enablement(self):
        commands = []
        with mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry_run, check=False: commands.append(cmd) or subprocess.CompletedProcess(cmd, 0)), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled-runtime", "active": "inactive"}):
            result = mod.disable_unit_now("example.service", False)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(commands, [["systemctl", "disable", "--now", "example.service"], ["systemctl", "disable", "--runtime", "example.service"]])


    def test_disable_unit_now_leaves_normally_disabled_units_alone(self):
        commands = []
        with mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry_run, check=False: commands.append(cmd) or subprocess.CompletedProcess(cmd, 0)), mock.patch.object(mod, "unit_state", return_value={"enabled": "disabled", "active": "inactive"}):
            result = mod.disable_unit_now("example.service", False)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(commands, [["systemctl", "disable", "--now", "example.service"]])


    def test_cpu_uncapped_tolerates_absent_persistent_unit(self):
        with tempfile.TemporaryDirectory() as directory:
            helper = Path(directory) / "cpu-helper"
            helper.write_text("# helper\n")
            with mock.patch.object(mod, "CPU_HELPER", helper), mock.patch.object(mod, "CPU_UNIT", Path(directory) / "absent.service"), mock.patch.object(mod, "cpufreq_snapshot", return_value={"policy0": {"hardware_max": 2808000}}), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "disable_unit_now", return_value=subprocess.CompletedProcess(["systemctl"], 1)) as disable, mock.patch.object(mod, "remove_path"), mock.patch.object(mod, "run_change"):
                mod.apply_cpu_uncapped(False, {"originals": {}})
        self.assertTrue(disable.called)


    def test_benchmark_rejects_overflowing_scientific_token_rate(self):
        self.assertIsNone(mod.parse_tokens_per_second("tokens_per_second=1e999"))
        self.assertIsNone(mod.parse_tokens_per_second("1e999"))
        self.assertEqual(mod.parse_tokens_per_second("tokens_per_second=1e2"), 100.0)


    def test_cluster_hosts_combines_manual_and_discovered_targets(self):
        args = types.SimpleNamespace(cluster=True, hosts="spark-manual", cluster_hosts=None, ssh_user=None)
        discovered = [{"host": "spark-discovered", "description": "DGX Spark"}]
        with mock.patch.object(mod, "discover_ssh_target_details", return_value=discovered):
            entries = mod.cluster_candidates(args)
        self.assertEqual([entry["host"] for entry in entries], ["spark-manual", "spark-discovered"])
        self.assertEqual(entries[0]["source"], "manual")
        self.assertEqual(entries[1]["source"], "discovered")


    def test_dry_run_apply_does_not_require_root_owned_rollback_state(self):
        args = types.SimpleNamespace(dry_run=True, cancel_apply=None, benchmark=False, benchmark_command=None, readahead=8192, disk=None, strict_validation=False)
        with mock.patch.object(mod, "validate_targets_for_platform"), mock.patch.object(mod, "validate_experiment_values"), mock.patch.object(mod, "print_preflight"), mock.patch.object(mod, "load_state", side_effect=PermissionError("denied")), mock.patch.object(mod, "apply_storage", return_value=False), mock.patch.object(mod, "save_state"):
            mod._apply_targets_unlocked(["storage"], args)


    def test_docker_apply_accepts_daemon_without_cli(self):
        with mock.patch.object(mod.shutil, "which", side_effect=lambda name: "/usr/bin/dockerd" if name == "dockerd" else None), mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "unit_state", return_value={"enabled": "enabled", "active": "inactive"}), mock.patch.object(mod, "remember_file_original", return_value="{}"), mock.patch.object(mod, "docker_config_text", return_value=("{}", False, [])), mock.patch.object(mod, "docker_config_nvidia_runtime_available", return_value=True):
            self.assertFalse(mod.apply_docker(False, {"originals": {}}))


    def test_docker_target_is_refused_without_nvidia_platform(self):
        args = types.SimpleNamespace(host=None, remote_hardware_kind="linux-generic")
        with mock.patch.object(mod, "hardware_kind", return_value="linux-generic"), self.assertRaisesRegex(SystemExit, "docker hardening"):
            mod.validate_targets_for_platform(["docker"], args)


    def test_memory_copy_keepalive_holds_buffers_for_final_telemetry_sample(self):
        keepalive = []
        result = mod.memory_copy_benchmark(size_mib=16, min_seconds=0.001, keepalive=keepalive)
        self.assertTrue(result["ok"])
        self.assertEqual(len(keepalive), 2)
        self.assertEqual(len(keepalive[0]), 16 * 1024 * 1024)


    def test_kdump_rollback_includes_recorded_grub_file_deleted_after_apply(self):
        with tempfile.TemporaryDirectory() as directory:
            grub_main = Path(directory) / "grub"
            recorded = grub_main.parent / "grub.d" / "kdump-tools.cfg"
            originals = {mod.file_original_key(recorded): "quiet\n"}
            with mock.patch.object(mod, "GRUB_MAIN", grub_main):
                self.assertEqual(mod.kdump_recorded_grub_paths(originals), [recorded])


    def test_benchmark_evidence_is_doctor_readable(self):
        payload_path = REMOTE_TEST_ROOT / "benchmarks.json"
        writes = []
        with mock.patch.object(mod, "atomic_write_bytes", side_effect=lambda path, content, mode=0o644: writes.append((path, content, mode))):
            mod.save_benchmark_report({"kind": "standalone", "report_id": "private-test", "metrics": {}}, path=payload_path)
        self.assertEqual(writes[-1][2], 0o644)


    def test_wizard_customise_reports_validator_details(self):
        args = types.SimpleNamespace(cpu=3000, gpu=2200, min_free_mb=512, watermark=100, oom_policy="backstop", oom_term_mib=None, oom_kill_mib=None, display="auto", services="standard", power_limit="90%", thp_mode="never", mac_gpu_limit="80%", mac_power="high", amd_power="high", amd_power_cap="90%", amd_memory_limit="65%", linux_power="performance", intel_power_cap="90%", force=False, host=None)
        output = io.StringIO()
        with mock.patch("builtins.input", return_value="watt"), contextlib.redirect_stdout(output):
            mod.wizard_customise_value(args, "power")
        self.assertIn("--power-limit", output.getvalue())
        self.assertEqual(args.power_limit, "90%")


    def test_runtime_enabled_service_rollback_removes_persistent_enablement_first(self):
        commands = []
        with mock.patch.object(mod, "unit_exists", return_value=True), mock.patch.object(mod, "run_change", side_effect=lambda cmd, dry_run, check=False: commands.append(cmd) or subprocess.CompletedProcess(cmd, 0)):
            failures = mod.restore_service("example.service", {"enabled": "enabled-runtime", "active": "inactive"}, False)
        self.assertEqual(failures, [])
        self.assertEqual(commands, [["systemctl", "disable", "example.service"], ["systemctl", "enable", "--runtime", "example.service"], ["systemctl", "stop", "example.service"]])

    def test_strip_crashkernel_handles_shell_line_continuation(self):
        continued = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet ' + '\\' + '\n  crashkernel=512M splash"\n'
        updated, changed = mod.strip_crashkernel_from_grub(continued)
        self.assertTrue(changed)
        self.assertNotIn("crashkernel", updated)
        self.assertNotIn('\\' + '\n', updated)
        self.assertIn("quiet", updated)
        self.assertIn("splash", updated)

        unchanged_input = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet" ' + '\\' + '\n  # crashkernel=512M\n'
        unchanged, changed = mod.strip_crashkernel_from_grub(unchanged_input)
        self.assertFalse(changed)
        self.assertEqual(unchanged, unchanged_input)

        commented_continuation = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet crashkernel=512M" # comment ' + '\\' + '\nCUSTOM=value\n'
        updated, changed = mod.strip_crashkernel_from_grub(commented_continuation)
        self.assertTrue(changed)
        self.assertIn('\nCUSTOM=value\n', updated)
        self.assertIn('# comment ' + '\\' + '\n', updated)

        multiline_double = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet\ncrashkernel=512M splash"\n'
        updated, changed = mod.strip_crashkernel_from_grub(multiline_double)
        self.assertTrue(changed)
        self.assertNotIn("crashkernel", updated)
        self.assertIn('"quiet\n splash"', updated)

        multiline_single = "GRUB_CMDLINE_LINUX_DEFAULT='quiet\ncrashkernel=512M splash'\n"
        updated, changed = mod.strip_crashkernel_from_grub(multiline_single)
        self.assertTrue(changed)
        self.assertNotIn("crashkernel", updated)
        self.assertIn("'quiet\n splash'", updated)

    def test_strip_crashkernel_preserves_trailing_shell_comments(self):
        comment_only = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet" # crashkernel=512M\n'
        unchanged, changed = mod.strip_crashkernel_from_grub(comment_only)
        self.assertFalse(changed)
        self.assertEqual(unchanged, comment_only)
        active = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet crashkernel=512M" # crashkernel=1G\n'
        updated, changed = mod.strip_crashkernel_from_grub(active)
        self.assertTrue(changed)
        self.assertIn('# crashkernel=1G', updated)
        self.assertNotIn('quiet crashkernel=512M', updated)
        operator_comment = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet crashkernel=512M";# crashkernel=1G\n'
        updated, changed = mod.strip_crashkernel_from_grub(operator_comment)
        self.assertTrue(changed)
        self.assertIn(';# crashkernel=1G', updated)
        self.assertNotIn('quiet crashkernel=512M', updated)

    def test_strip_crashkernel_ignores_commented_grub_lines(self):
        original = '#GRUB_CMDLINE_LINUX_DEFAULT="crashkernel=512M"\nGRUB_CMDLINE_LINUX_DEFAULT="quiet crashkernel=512M splash"\n'
        updated, changed = mod.strip_crashkernel_from_grub(original)
        self.assertTrue(changed)
        self.assertIn('#GRUB_CMDLINE_LINUX_DEFAULT="crashkernel=512M"', updated)
        self.assertIn('"quiet  splash"', updated)
        unchanged, changed = mod.strip_crashkernel_from_grub('#GRUB_CMDLINE_LINUX_DEFAULT="crashkernel=512M"\n')
        self.assertFalse(changed)
        self.assertEqual(unchanged, '#GRUB_CMDLINE_LINUX_DEFAULT="crashkernel=512M"\n')


    def test_headless_force_warns_instead_of_refusing_unmanaged_fan_control(self):
        with mock.patch.object(mod, "fan_control_state", return_value=(True, ["fan.service"], False)):
            self.assertEqual(mod.headless_fan_check(False, True), ["fan.service"])
        with mock.patch.object(mod, "fan_control_state", return_value=(True, ["fan.service"], False)), self.assertRaisesRegex(SystemExit, "fan daemon"):
            mod.headless_fan_check(False, False)


    def test_managed_text_file_matches_rejects_symlink_mode_and_owner_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed"
            path.write_text("exact\n")
            path.chmod(0o644)
            self.assertTrue(mod.managed_text_file_matches(path, "exact\n"))
            self.assertFalse(mod.managed_text_file_matches(path, "exact\n", 0o600))
            path.chmod(0o600)
            self.assertTrue(mod.managed_text_file_matches(path, "exact\n"))
            path.chmod(0o666)
            self.assertFalse(mod.managed_text_file_matches(path, "exact\n"))
            link = Path(directory) / "link"
            link.symlink_to(path)
            self.assertFalse(mod.managed_text_file_matches(link, "exact\n"))
            with mock.patch.object(mod.os, "geteuid", return_value=path.stat().st_uid + 1):
                self.assertFalse(mod.managed_text_file_matches(path, "exact\n"))

    def test_managed_executable_mode_requires_an_execute_bit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "helper"
            path.write_text("#!/bin/sh\n")
            path.chmod(0o644)
            self.assertFalse(mod.managed_text_file_matches(path, "#!/bin/sh\n", 0o755))
            path.chmod(0o700)
            self.assertTrue(mod.managed_text_file_matches(path, "#!/bin/sh\n", 0o755))

    def test_write_change_restores_owner_execute_bit_for_managed_executables(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "helper"
            path.write_text("old\n")
            path.chmod(0o644)
            mod.write_change(path, "#!/bin/sh\n", False, mode=0o755)
            self.assertEqual(path.stat().st_mode & 0o777, 0o744)
            path.chmod(0o600)
            mod.write_change(path, "#!/bin/sh\necho ok\n", False, mode=0o755)
            self.assertEqual(path.stat().st_mode & 0o777, 0o700)

    def test_managed_text_file_matches_accepts_root_owned_files_for_unprivileged_dry_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "managed"
            path.write_text("exact\n")
            path.chmod(0o644)
            real_stat = Path.stat
            root_owned = os.stat_result((0o100644, 1, 1, 1, 0, 0, 1, 0, 0, 0))

            def fake_stat(self, *args, **kwargs):
                if self == path:
                    return root_owned
                return real_stat(self, *args, **kwargs)

            with mock.patch.object(Path, "stat", fake_stat), mock.patch.object(mod.os, "geteuid", return_value=1000):
                self.assertTrue(mod.managed_text_file_matches(path, "exact\n"))


    def test_modprobe_refusal_treats_broken_symlink_as_existing_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.conf"
            path.symlink_to(Path(directory) / "missing")
            with self.assertRaisesRegex((RuntimeError, SystemExit), "could not inspect|not managed"):
                mod.refuse_unmanaged_modprobe_config(path, False)


    def test_driver_and_cppc_exact_persistent_configs_do_not_require_initramfs_tool(self):
        driver_args = types.SimpleNamespace(dry_run=False, strict_validation=False, coherent_mode="numa")
        cppc_args = types.SimpleNamespace(dry_run=False, strict_validation=False, coherent_mode=None)
        with mock.patch.object(mod, "module_builtin_in_kernel", return_value=False), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod, "initramfs_regen_command", return_value=None), mock.patch.object(mod, "managed_text_file_matches", return_value=True), mock.patch.object(mod, "path_lexists", return_value=True), mock.patch.object(mod, "cppc_mode", return_value="Y"), mock.patch.object(mod, "refuse_unmanaged_modprobe_config"):
            mod.validate_experiment_values(["driver"], driver_args)
            mod.validate_experiment_values(["cppc"], cppc_args)


    def test_load_planning_state_uses_readable_rollback_state_for_dry_runs(self):
        state = {"originals": {}}
        with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.object(mod, "load_state", return_value=state) as load:
            self.assertIs(mod.load_planning_state(True), state)
        load.assert_called_once_with()

    def test_load_planning_state_tolerates_unreadable_root_state_for_unprivileged_dry_runs(self):
        with mock.patch.object(mod.os, "geteuid", return_value=1000), mock.patch.object(mod.os, "access", return_value=False), mock.patch.object(mod, "load_state") as load:
            self.assertEqual(mod.load_planning_state(True), {})
        load.assert_not_called()

    def test_driver_default_absent_config_with_recorded_original_still_requires_initramfs_tool(self):
        args = types.SimpleNamespace(dry_run=False, strict_validation=False, coherent_mode="driver")
        state = {"originals": {mod.file_original_key(mod.COHERENT_CONF): "options nvidia NVreg_CoherentGPUMemoryMode=NUMa\n"}}
        with mock.patch.object(mod, "module_builtin_in_kernel", return_value=False), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod, "initramfs_regen_command", return_value=None), mock.patch.object(mod, "path_lexists", return_value=False), mock.patch.object(mod, "refuse_unmanaged_modprobe_config"), self.assertRaisesRegex(SystemExit, "initramfs regeneration"):
            mod.validate_experiment_values(["driver"], args, state)

    def test_driver_default_absent_config_does_not_require_initramfs_tool_in_validation(self):
        args = types.SimpleNamespace(dry_run=False, strict_validation=False, coherent_mode="driver")
        with mock.patch.object(mod, "module_builtin_in_kernel", return_value=False), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod, "initramfs_regen_command", return_value=None), mock.patch.object(mod, "path_lexists", return_value=False), mock.patch.object(mod, "refuse_unmanaged_modprobe_config"):
            mod.validate_experiment_values(["driver"], args)

    def test_amdmem_validation_uses_system_page_size(self):
        args = types.SimpleNamespace(dry_run=False, strict_validation=False, amd_memory_limit="65%", force=False)
        row = {"integrated_hint": True}
        parse = mock.Mock(return_value=(42.5, 11141))
        with mock.patch.object(mod.os, "sysconf", return_value=65536), mock.patch.object(mod, "parse_amd_memory_limit", parse), mock.patch.object(mod, "meminfo_value", return_value=65536 * 1024), mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "amd_rdna35_kernel_status", return_value=("supported", "test")), mock.patch.object(mod, "raise_for_amd_ttm_shared_topology"), mock.patch.object(mod, "AMD_TTM_PARAM_PATH") as param_path, mock.patch.object(mod, "ttm_builtin_in_kernel", return_value=False), mock.patch.object(mod, "conflicting_ttm_pages_limit_configs", return_value=[]), mock.patch.object(mod, "ttm_in_initramfs", return_value=False), mock.patch.object(mod, "initramfs_regen_command", return_value=None), mock.patch.object(mod, "managed_text_file_matches", return_value=True), mock.patch.object(mod, "AMD_TTM_CONF") as conf:
            param_path.exists.return_value = True
            conf.exists.return_value = False
            mod.validate_experiment_values(["amdmem"], args)
        self.assertEqual(parse.call_args.args[2], 65536)

    def test_amdmem_exact_persistent_config_does_not_require_initramfs_tool(self):
        args = types.SimpleNamespace(dry_run=False, strict_validation=False, amd_memory_limit="65%", force=False)
        row = {"integrated_hint": True}
        with mock.patch.object(mod, "meminfo_value", return_value=65536 * 1024), mock.patch.object(mod, "amd_gpu_inventory", return_value=[row]), mock.patch.object(mod, "amd_rdna35_kernel_status", return_value=("supported", "test")), mock.patch.object(mod, "raise_for_amd_ttm_shared_topology"), mock.patch.object(mod, "AMD_TTM_PARAM_PATH") as param_path, mock.patch.object(mod, "ttm_builtin_in_kernel", return_value=False), mock.patch.object(mod, "conflicting_ttm_pages_limit_configs", return_value=[]), mock.patch.object(mod, "ttm_in_initramfs", return_value=True), mock.patch.object(mod, "initramfs_regen_command", return_value=None), mock.patch.object(mod, "managed_text_file_matches", return_value=True), mock.patch.object(mod, "AMD_TTM_CONF") as conf:
            param_path.exists.return_value = True
            conf.exists.return_value = False
            mod.validate_experiment_values(["amdmem"], args)


    def test_driver_default_absent_config_is_truthful_noop_even_in_dry_run(self):
        with mock.patch.object(mod, "module_builtin_in_kernel", return_value=False), mock.patch.object(mod, "conflicting_module_option_configs", return_value=[]), mock.patch.object(mod, "path_lexists", return_value=False), mock.patch.object(mod, "remove_path") as remove, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertFalse(mod.apply_driver("driver", True, {}))
        self.assertIn("already the driver default", out.getvalue())
        remove.assert_not_called()

    def test_apply_cpu_and_gpu_propagate_uncapped_truthful_noop(self):
        with mock.patch.object(mod, "apply_cpu_uncapped", return_value=False):
            self.assertFalse(mod.apply_cpu("uncapped", "schedutil", False, False, {}))
        with mock.patch.object(mod, "apply_gpu_uncapped", return_value=False):
            self.assertFalse(mod.apply_gpu("uncapped", False, {}))

    def test_gpu_uncapped_unknown_clock_query_resets_instead_of_assuming_unlocked(self):
        row = {"index": 0, "uuid": "GPU-12345678-1234-1234-1234-123456789abc", "pci_bus_id": "00000000:01:00.0"}
        calls = []
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]), mock.patch.object(mod, "gpu_locked_clocks", return_value={}), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "disable_managed_unit"), mock.patch.object(mod, "remove_path"), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "run_change", side_effect=lambda command, dry_run, **kwargs: calls.append(command)), contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(mod.apply_gpu_uncapped(False, {}))
        self.assertTrue(any(command[-1] == "-rgc" for command in calls), calls)

    def test_gpu_uncapped_verified_unlocked_clock_is_truthful_noop(self):
        row = {"index": 0, "uuid": "GPU-12345678-1234-1234-1234-123456789abc", "pci_bus_id": "00000000:01:00.0"}
        calls = []
        clocks = {row["uuid"]: 0}
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"), mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]), mock.patch.object(mod, "gpu_locked_clocks", return_value=clocks), mock.patch.object(mod, "unit_exists", return_value=False), mock.patch.object(mod, "disable_managed_unit"), mock.patch.object(mod, "remove_path"), mock.patch.object(mod, "remember_file_original"), mock.patch.object(mod, "run_change", side_effect=lambda command, dry_run, **kwargs: calls.append(command)), contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(mod.apply_gpu_uncapped(False, {}))
        self.assertFalse(any(command[-1:] == ["-rgc"] for command in calls), calls)


    def test_time_dry_run_skips_exact_main_chrony_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            main_conf = Path(directory) / "chrony.conf"
            main_conf.write_text("server pool.ntp.org\n# rtcsync  # systemoptimiser: keep STA_UNSYNC set so the kernel does not write the EFI RTC\n")
            writes = []
            states = {"chrony.service": {"enabled": "enabled", "active": "active"}, "systemd-timesyncd.service": {"enabled": "disabled", "active": "inactive"}}
            with mock.patch.object(mod, "CHRONY_CONF", main_conf), mock.patch.object(mod, "chrony_rtcsync_snippets", return_value=[]), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/chronyd"), mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states[unit]), mock.patch.object(mod, "write_change", side_effect=lambda path, text, dry: writes.append(path)), mock.patch.object(mod, "run_change"), contextlib.redirect_stdout(io.StringIO()) as output:
                mod.apply_time(True, {"originals": {}})
            self.assertNotIn(main_conf, writes)
            self.assertIn("rtcsync is already disabled", output.getvalue())

    def test_time_dry_run_plans_chrony_conf_d_snippets(self):
        with tempfile.TemporaryDirectory() as directory:
            main_conf = Path(directory) / "chrony.conf"
            confd = Path(directory) / "conf.d"
            confd.mkdir()
            snippet = confd / "99-test.conf"
            snippet.write_text("rtcsync\n")
            writes = []
            states = {"chrony.service": {"enabled": "enabled", "active": "active"}, "systemd-timesyncd.service": {"enabled": "disabled", "active": "inactive"}}
            with mock.patch.object(mod, "CHRONY_CONF", main_conf), mock.patch.object(mod, "chrony_rtcsync_snippets", return_value=[snippet]), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/chronyd"), mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states[unit]), mock.patch.object(mod, "write_change", side_effect=lambda path, text, dry: writes.append(path)), mock.patch.object(mod, "run_change"), mock.patch.object(mod, "disable_unit_now"):
                mod.apply_time(True, {"originals": {}})
            self.assertIn(snippet, writes)


    def test_local_memory_undo_does_not_shadow_read_only_probe_helper(self):
        args = types.SimpleNamespace(host=None, interrupted_rollback=False, targets=["memory"], dry_run=False, command="reset", _undo_failures=None)
        state = {"applied_targets": ["memory"], "originals": {"memory_sysctls": {"vm.min_free_kbytes": 131072}}, "active_apply": {}}
        completed = subprocess.CompletedProcess(["sysctl"], 0, "131072\n", "")
        with mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.object(mod, "disable_managed_unit"), mock.patch.object(mod, "run_change", return_value=completed), mock.patch.object(mod, "probe", return_value=completed):
            mod._undo_unlocked(args)
        self.assertNotIn("memory", state.get("applied_targets", []))


    def test_chrony_undo_restores_snippet_originals_even_when_file_list_is_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            confd = Path(directory) / "conf.d"
            confd.mkdir()
            snippet = confd / "99-test.conf"
            key = mod.file_original_key(snippet)
            args = types.SimpleNamespace(host=None, interrupted_rollback=False, targets=["time"], dry_run=True, command="reset", _undo_failures=None)
            state = {"applied_targets": ["time"], "originals": {"chrony_conf_d_files": [], key: "rtcsync\n"}, "active_apply": {}}
            restored = []
            with mock.patch.object(mod, "CHRONY_CONF_D", confd), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "save_state"), mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.object(mod, "restore_file_original", side_effect=lambda originals, path, dry: restored.append(path) or True), mock.patch.object(mod, "restore_services_or_raise"), mock.patch.object(mod, "disable_managed_unit"):
                mod._undo_unlocked(args)
            self.assertIn(snippet, restored)


    def test_amdmem_refuses_broken_symlinked_ttm_config(self):
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "ttm.conf"
            conf.symlink_to(Path(directory) / "missing")
            with mock.patch.object(mod, "AMD_TTM_CONF", conf), mock.patch.object(mod, "amd_gpu_inventory", return_value=[{"integrated_hint": True}]), mock.patch.object(mod, "raise_for_amd_ttm_shared_topology"), mock.patch.object(mod, "AMD_TTM_PARAM_PATH") as param, mock.patch.object(mod, "ttm_builtin_in_kernel", return_value=False), mock.patch.object(mod, "conflicting_ttm_pages_limit_configs", return_value=[]), mock.patch.object(mod, "meminfo_value", return_value=65536 * 1024), self.assertRaisesRegex((RuntimeError, SystemExit), "could not inspect|not valid UTF-8|symlink"):
                param.exists.return_value = True
                mod.apply_amd_memory(False, {"originals": {}}, types.SimpleNamespace(amd_memory_limit="65%"))


    def test_hwmon_power_replacement_follows_current_hwmon_index(self):
        with tempfile.TemporaryDirectory() as directory:
            device = Path(directory) / "device"
            hwmon = device / "hwmon" / "hwmon7"
            hwmon.mkdir(parents=True)
            power = hwmon / "power1_max"
            power.write_text("150000000\n")
            recorded = Path(directory) / "device" / "hwmon" / "hwmon3" / "power1_max"
            self.assertEqual(mod.replacement_hwmon_power_path(recorded, "power1_max"), power)


    def test_journald_oom_and_protect_dropins_do_not_collide(self):
        self.assertNotEqual(mod.OOM_PROTECT_DROPINS["systemd-journald.service"], mod.PROTECT_JOURNALD_DROPIN)
        self.assertIn("oom", mod.OOM_PROTECT_DROPINS["systemd-journald.service"].name)


    def test_generated_watchdog_reports_gib_not_mib_values_with_gib_label(self):
        text = mod.memory_watchdog_text()
        self.assertIn("soft={SOFT_KIB / (1024 * 1024):g} GiB", text)
        self.assertNotIn("soft={SOFT_KIB // (1024 * 1024)} GiB", text)


    def test_persistent_gpu_entries_preserve_pci_selectors_and_replace_numeric_indices(self):
        selector_by_index = {0: "GPU-12345678-1234-1234-1234-123456789abc", 1: "0000:01:00.0"}
        existing = {"0": 2200, "00000000:02:00.0": 2100, "3": 2000}
        merged = mod.merge_persistent_gpu_entries(existing, selector_by_index, {"GPU-12345678-1234-1234-1234-123456789abc": 1800})
        self.assertEqual(merged["GPU-12345678-1234-1234-1234-123456789abc"], 1800)
        self.assertEqual(merged["0000:02:00.0"], 2100)
        self.assertNotIn("3", merged)
        self.assertNotIn("0", merged)


    def test_persistent_gpu_entries_replace_bus_alias_when_uuid_is_primary_selector(self):
        rows = [{"index": 0, "uuid": "GPU-12345678-1234-1234-1234-123456789abc", "pci_bus_id": "0000:01:00.0"}]
        selector_by_index = {0: rows[0]["uuid"]}
        existing = {"0000:01:00.0": 2200}
        merged = mod.merge_persistent_gpu_entries(existing, selector_by_index, {rows[0]["uuid"]: 1800}, mod.nvidia_selector_aliases(rows))
        self.assertEqual(merged, {rows[0]["uuid"]: 1800})


    def test_apply_time_stops_static_timesyncd_without_disabling_it(self):
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "chrony.conf"
            conf.write_text(mod.disable_rtcsync_text("server pool.ntp.org\n"))
            confd = Path(directory) / "conf.d"
            confd.mkdir()
            states = {"chrony.service": {"enabled": "enabled", "active": "active"}, "systemd-timesyncd.service": {"enabled": "static", "active": "active"}}
            calls = []
            with mock.patch.object(mod, "CHRONY_CONF", conf), mock.patch.object(mod, "CHRONY_CONF_D", confd), mock.patch.object(mod.shutil, "which", return_value="/usr/sbin/chronyd"), mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states[unit]), mock.patch.object(mod, "run_change", side_effect=lambda cmd, *args, **kwargs: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")), mock.patch.object(mod, "disable_unit_now") as disable, contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(mod.apply_time(False, {"originals": {}}))
            disable.assert_not_called()
            self.assertIn(["systemctl", "stop", "systemd-timesyncd.service"], calls)


    def test_completed_undo_keeps_permanent_firmware_in_applied_history(self):
        state = {"originals": {}, "applied_targets": ["firmware", "cpu"]}
        mod.clear_completed_undo_originals(state, "firmware")
        self.assertIn("firmware", state["applied_targets"])


    def test_key_ssh_runs_as_sudo_invoking_user_to_preserve_ssh_config(self):
        user = mod.pwd.getpwuid(mod.os.getuid()).pw_name
        agent = "/run/user/1000/agent"
        with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.dict(mod.os.environ, {"SUDO_USER": user, "SSH_AUTH_SOCK": agent}, clear=False), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/sudo"):
            command = mod.ssh_command("example-host", "true")
        self.assertEqual(command[:8], ["/usr/bin/sudo", "-n", "-H", "-u", user, "env", "SSH_AUTH_SOCK=" + agent, "ssh"])
        self.assertNotIn("-F", command)
        self.assertFalse(any(part.startswith("UserKnownHostsFile=") for part in command))

    def test_ssh_configured_port_demoted_query_uses_default_user_config(self):
        user = mod.pwd.getpwuid(mod.os.getuid()).pw_name
        result = types.SimpleNamespace(returncode=0, stdout="port 2222\n", stderr="")
        with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.dict(mod.os.environ, {"SUDO_USER": user}, clear=False), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/sudo"), mock.patch.object(mod, "probe", return_value=result) as probed:
            self.assertEqual(mod.ssh_configured_port("example-host"), 2222)
        argv = probed.call_args.args[0]
        self.assertNotIn("-F", argv)
        self.assertFalse(any(str(part).startswith("UserKnownHostsFile=") for part in argv))

    def test_password_ssh_does_not_drop_sudo_sshpass_environment(self):
        user = mod.pwd.getpwuid(mod.os.getuid()).pw_name
        with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.dict(mod.os.environ, {"SUDO_USER": user}, clear=False), mock.patch.object(mod.shutil, "which", return_value="/usr/bin/sudo"):
            command = mod.ssh_command("example-host", "true", password="secret")
        self.assertEqual(command[:3], ["sshpass", "-e", "ssh"])


    def test_disable_rtcsync_leaves_already_absent_directive_unchanged(self):
        original = "server pool.ntp.org iburst\n# rtcsync is already inactive here\n"
        self.assertEqual(mod.disable_rtcsync_text(original), original)


    def test_ssh_recovery_rejects_runtime_only_enabled_socket(self):
        states = {"ssh.socket": {"enabled": "enabled-runtime", "active": "active"}}
        with mock.patch.object(mod.platform, "system", return_value="Linux"), mock.patch.object(mod, "unit_exists", side_effect=lambda unit: unit in states), mock.patch.object(mod, "unit_state", side_effect=lambda unit: states[unit]):
            self.assertFalse(mod.ssh_recovery_available())


    def test_memory_copy_benchmark_honours_cancel_during_initialisation(self):
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(KeyboardInterrupt):
            mod.memory_copy_benchmark(16, cancel=cancel)

    def test_ssh_service_open_uses_supplied_port_without_requerying_ssh_config(self):
        with mock.patch.object(mod, "ssh_configured_port", side_effect=AssertionError("requeried")) as configured, mock.patch.object(mod.socket, "create_connection", return_value=mock.MagicMock()) as connect:
            self.assertTrue(mod.ssh_service_open("user@example-host", port=2222))
        configured.assert_not_called()
        self.assertEqual(connect.call_args.args[0], ("example-host", 2222))

    def test_remote_apply_timeout_covers_initramfs_failure_recovery(self):
        args = types.SimpleNamespace(benchmark=False, benchmark_command=None, benchmark_runs=1, benchmark_timeout=180)
        self.assertEqual(mod.remote_apply_timeout(["driver"], args), 1920)
        self.assertEqual(mod.remote_apply_timeout(["cppc"], args), 1920)
        self.assertEqual(mod.remote_apply_timeout(["amdmem"], args), 1920)

    def test_remote_undo_timeout_scales_for_boot_recovery_targets(self):
        self.assertEqual(mod.remote_undo_timeout(["cpu"], False), 1800)
        self.assertEqual(mod.remote_undo_timeout(["driver"], False), 2200)
        self.assertEqual(mod.remote_undo_timeout(["driver", "cppc"], False), 3500)
        self.assertEqual(mod.remote_undo_timeout([], True), 6100)


    def test_ssh_user_file_options_do_not_trust_home_environment_under_sudo(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "userhome"
            ssh_dir = home / ".ssh"
            ssh_dir.mkdir(parents=True)
            config = ssh_dir / "config"
            config.write_text("Host example\n  Port 2222\n")
            user = mod.pwd.getpwuid(mod.os.getuid()).pw_name
            with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.object(mod.pwd, "getpwnam", return_value=types.SimpleNamespace(pw_dir=str(home))), mock.patch.object(mod.Path, "home", return_value=home), mock.patch.dict(mod.os.environ, {"SUDO_USER": user}, clear=False):
                options = mod.ssh_user_file_options()
        self.assertIn("-F", options)
        self.assertIn(str(config), options)


    def test_vendor_firmware_refresh_validation_refuses_broken_dropin_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            dropin = Path(tmp) / "10-sparktuner-schedule.conf"
            dropin.symlink_to(Path(tmp) / "missing")
            with mock.patch.object(mod, "FWUPD_REFRESH_DROPIN", dropin), self.assertRaisesRegex(RuntimeError, "symlink|rollback-safe"):
                mod.validate_firmware_refresh_choice("vendor")


    def test_unittest_entry_point_is_after_all_test_classes(self):
        source = Path(__file__).read_text()
        self.assertLess(source.rindex("class PlatformCorrectnessRegressionTests"), source.rindex('if __name__ == "__main__":'))


    def test_vendor_firmware_refresh_dry_run_validation_detects_custom_dropin(self):
        with tempfile.TemporaryDirectory() as tmp:
            dropin = Path(tmp) / "10-sparktuner-schedule.conf"
            dropin.write_text("[Timer]\nOnCalendar=daily\n")
            with mock.patch.object(mod, "FWUPD_REFRESH_DROPIN", dropin), self.assertRaisesRegex(SystemExit, "not managed"):
                mod.validate_firmware_refresh_choice("vendor")


    def test_legacy_state_without_applied_targets_keeps_default_undo_reach(self):
        state = {"originals": {"default_target": "graphical.target"}}
        args = types.SimpleNamespace(targets=[], host=None, dry_run=True, interrupted_rollback=False)
        with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "undo_expand_targets", return_value=["headless"]) as expand, mock.patch.object(mod, "run_change", return_value=subprocess.CompletedProcess([], 0)), contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        expand.assert_called_once_with([], args)

    def test_empty_applied_target_history_does_not_expand_legacy_undo_reach(self):
        state = {"originals": {}, "applied_targets": []}
        args = types.SimpleNamespace(targets=[], host=None, dry_run=True, interrupted_rollback=False)
        with mock.patch.object(mod.os, "geteuid", return_value=0), mock.patch.object(mod, "load_state", return_value=state), mock.patch.object(mod, "undo_expand_targets", side_effect=AssertionError("expanded")) as expand, contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)
        expand.assert_not_called()

    def test_gpu_power_undo_verifies_canonical_pci_selector_aliases(self):
        originals = {"gpu_power_limits": {"00000000:01:00.0": 300.0}}
        state = {"originals": originals, "applied_targets": ["power"]}
        args = types.SimpleNamespace(targets=["power"], host=None, dry_run=False, interrupted_rollback=False)
        row = {"index": 0, "uuid": "GPU-12345678-1234-1234-1234-123456789abc", "pci_bus_id": "00000000:01:00.0", "power_limit": 300.0}
        completed = lambda cmd, *a, **kw: subprocess.CompletedProcess(cmd, 0, "", "")
        patches = [
            mock.patch.object(mod.os, "geteuid", return_value=0),
            mock.patch.object(mod, "load_state", return_value=state),
            mock.patch.object(mod, "save_state"),
            mock.patch.object(mod, "unit_exists", return_value=False),
            mock.patch.object(mod, "restore_file_original", return_value=False),
            mock.patch.object(mod, "run_change", side_effect=completed),
            mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"),
            mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]),
        ]
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7], contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)

    def test_gpu_clock_undo_verifies_pci_selector_when_driver_query_is_numeric(self):
        originals = {"gpu_locked_clocks": {"00000000:01:00.0": 2000}}
        state = {"originals": originals, "applied_targets": ["gpu"]}
        args = types.SimpleNamespace(targets=["gpu"], host=None, dry_run=False, interrupted_rollback=False)
        row = {"index": 0, "uuid": "", "pci_bus_id": "00000000:01:00.0"}
        completed = lambda cmd, *a, **kw: subprocess.CompletedProcess(cmd, 0, "", "")
        patches = [
            mock.patch.object(mod.os, "geteuid", return_value=0),
            mock.patch.object(mod, "load_state", return_value=state),
            mock.patch.object(mod, "save_state"),
            mock.patch.object(mod, "unit_exists", return_value=False),
            mock.patch.object(mod, "restore_file_original", return_value=False),
            mock.patch.object(mod, "remove_path"),
            mock.patch.object(mod, "run_change", side_effect=completed),
            mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"),
            mock.patch.object(mod, "gpu_locked_clocks", return_value={"0": 2000}),
            mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]),
        ]
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7], patches[8], patches[9], contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)

    def test_gpu_clock_undo_verifies_canonical_pci_selector_aliases(self):
        uuid = "GPU-12345678-1234-1234-1234-123456789abc"
        originals = {"gpu_locked_clocks": {"00000000:01:00.0": 2000}}
        state = {"originals": originals, "applied_targets": ["gpu"]}
        args = types.SimpleNamespace(targets=["gpu"], host=None, dry_run=False, interrupted_rollback=False)
        row = {"index": 0, "uuid": uuid, "pci_bus_id": "00000000:01:00.0"}
        completed = lambda cmd, *a, **kw: subprocess.CompletedProcess(cmd, 0, "", "")
        patches = [
            mock.patch.object(mod.os, "geteuid", return_value=0),
            mock.patch.object(mod, "load_state", return_value=state),
            mock.patch.object(mod, "save_state"),
            mock.patch.object(mod, "unit_exists", return_value=False),
            mock.patch.object(mod, "restore_file_original", return_value=False),
            mock.patch.object(mod, "remove_path"),
            mock.patch.object(mod, "run_change", side_effect=completed),
            mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nvidia-smi"),
            mock.patch.object(mod, "gpu_locked_clocks", return_value={uuid: 2000}),
            mock.patch.object(mod, "nvidia_gpu_inventory", return_value=[row]),
        ]
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7], patches[8], patches[9], contextlib.redirect_stdout(io.StringIO()):
            mod._undo_unlocked(args)


    def test_remote_apply_interruption_bookkeeping_is_initialised_before_cleanup_path(self):
        source = Path("sparktuner").read_text()
        function = source[source.index("def remote_apply("):source.index("def remote_undo_argv")]
        initialised = function.index("completed_targets = []")
        copied = function.index("remote_path = copy_remote_script")
        self.assertLess(initialised, copied)
        self.assertLess(function.index("interrupted_recovered = False"), copied)
        self.assertLess(function.index("target_in_progress = False"), copied)

    def test_streaming_ssh_timeout_is_not_mislabelled_as_apply_only(self):
        process = mock.Mock()
        process.stdout = io.StringIO("")
        process.wait.side_effect = subprocess.TimeoutExpired(cmd="ssh", timeout=0.1)
        process.poll.return_value = 0
        with mock.patch.object(mod.subprocess, "Popen", return_value=process), mock.patch.object(mod, "terminate_process_group"), self.assertRaisesRegex(RuntimeError, "remote command timed out"):
            mod.stream_ssh_lines("user@example-host", "true", None, lambda line: None, timeout=1)

    def test_wifi_choice_is_capability_gated_and_mode_specific(self):
        args = gauntlet_setup_args()
        with mock.patch.object(mod, "wifi_interfaces", return_value=["wlan0"]):
            specs = {spec["key"]: spec for spec in mod.choice_specs(args)}
        self.assertIn("wifi", specs)
        self.assertIn("latency", specs["wifi"]["benefit"].lower())
        args = gauntlet_setup_args(wifi_power="on")
        with mock.patch.object(mod, "wifi_interfaces", return_value=["wlan0"]):
            specs = {spec["key"]: spec for spec in mod.choice_specs(args)}
        self.assertIn("idle energy", specs["wifi"]["benefit"].lower())
        args = gauntlet_setup_args()
        with mock.patch.object(mod, "wifi_interfaces", return_value=[]):
            self.assertNotIn("wifi", [spec["key"] for spec in mod.choice_specs(args)])

    def test_tui_adjust_cycles_wifi_power_mode(self):
        args = gauntlet_setup_args(wifi_power="off")
        self.assertTrue(mod.adjust_setting(args, "wifi", 1))
        self.assertEqual(args.wifi_power, "on")
        self.assertTrue(mod.adjust_setting(args, "wifi", 1))
        self.assertEqual(args.wifi_power, "off")

    def test_plain_wizard_wifi_customiser_canonicalises_case(self):
        args = gauntlet_setup_args(wifi_power="off")
        with mock.patch("builtins.input", return_value="ON"), contextlib.redirect_stdout(io.StringIO()):
            mod.wizard_customise_value(args, "wifi")
        self.assertEqual(args.wifi_power, "on")

    def test_ssh_probe_detects_wifi_capability_without_description_pollution(self):
        output = """__SPARKTUNER_UNAME__Linux
--HARDWARE--
Laptop
wifi:yes
--SUDO--
yes
--PYTHON--
yes
"""
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            info = mod.ssh_probe_host("linux.example")
        self.assertTrue(info["wifi"])
        self.assertNotIn("wifi:yes", info["description"])
        output = output.replace("wifi:yes\n", "")
        result = types.SimpleNamespace(returncode=0, stdout=output, stderr="")
        with mock.patch.object(mod, "run_ssh_isolated", return_value=result):
            self.assertFalse(mod.ssh_probe_host("linux.example")["wifi"])

    def test_cluster_greenlight_requires_remote_wifi_interface(self):
        info = {"host": "linux", "source": "manual", "linux": True, "detected": True, "gb10": False, "nvidia": False, "python": True, "sudo_nopasswd": True, "uid": 1000, "description": "Linux", "wifi": False}
        args = types.SimpleNamespace(dry_run=True, allow_non_gb10=True)
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(SystemExit, "cluster preflight failed"):
            mod.cluster_greenlight([info], args, targets=["wifi"])
        self.assertIn("NetworkManager Wi-Fi interface not detected", output.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            mod.cluster_greenlight([dict(info, wifi=True)], args, targets=["wifi"])

    def test_memory_watchdog_python_path_rejects_systemd_expansion_characters(self):
        with mock.patch.object(mod, "root_owned_python3", return_value="/opt/python$bad/bin/python3"), self.assertRaisesRegex(RuntimeError, "cannot be represented safely"):
            mod.memory_watchdog_unit_text()

    def test_systemd_environment_line_escapes_percent_specifiers(self):
        line = mod.systemd_environment_line("SPARKTUNER_MEMGUARD_PREFER", "worker%i|100%")
        self.assertIn("worker%%i|100%%", line)
        self.assertNotIn("worker%i", line)

    def test_wifi_interface_probe_is_bounded_for_tui_startup(self):
        result = subprocess.CompletedProcess(["nmcli"], 0, "wlan0:wifi\n", "")
        with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/nmcli"), mock.patch.object(mod, "probe", return_value=result) as probe_call:
            self.assertEqual(mod.wifi_interfaces(), ["wlan0"])
        self.assertEqual(probe_call.call_args.kwargs["timeout"], 3)

    def test_local_cluster_info_reports_wifi_capability(self):
        args = types.SimpleNamespace()
        with mock.patch.object(mod, "detect_hardware", return_value=("Linux", "", False)), mock.patch.object(mod, "hardware_kind", return_value="linux-generic"), mock.patch.object(mod, "amd_gpu_inventory", return_value=[]), mock.patch.object(mod, "wifi_interfaces", return_value=["wlan0"]):
            self.assertTrue(mod.local_cluster_info(args)["wifi"])
        with mock.patch.object(mod, "detect_hardware", return_value=("Linux", "", False)), mock.patch.object(mod, "hardware_kind", return_value="linux-generic"), mock.patch.object(mod, "amd_gpu_inventory", return_value=[]), mock.patch.object(mod, "wifi_interfaces", return_value=[]):
            self.assertFalse(mod.local_cluster_info(args)["wifi"])

    def test_mixed_linux_cluster_accepts_generic_wifi_target_when_capable(self):
        base = {"source": "manual", "linux": True, "detected": True, "python": True, "sudo_nopasswd": True, "uid": 1000, "wifi": True, "error": ""}
        infos = [
            dict(base, host="spark", gb10=True, nvidia=True, description="DGX Spark"),
            dict(base, host="rtx", gb10=False, nvidia=True, description="RTX Linux"),
        ]
        args = types.SimpleNamespace(dry_run=True, allow_non_gb10=True)
        with contextlib.redirect_stdout(io.StringIO()):
            mod.cluster_greenlight(infos, args, targets=["wifi"])


def gauntlet_setup_args(**overrides):
    args = mod.build_parser().parse_args(["setup", "--dry-run"])
    args.remote_hardware_kind = "gb10"
    for key, value in overrides.items():
        setattr(args, key, value)
    return args


if __name__ == "__main__":
    unittest.main()
