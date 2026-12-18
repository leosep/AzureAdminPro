"""Regression tests for robustness fixes. Run: python -m unittest test_robustness -v"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import src.config as cfg
import src.menu as menu
from src import discoverer, executor, utils

# Real `az vm create --help` layout: a single space before [Required], wrapped
# descriptions and "Allowed values: ...  Default: ..." inline.
VM_CREATE_HELP = """
Command
    az vm create : Create an Azure Virtual Machine.

Arguments
    --name -n           [Required] : Name of the virtual machine.
    --resource-group -g [Required] : Name of resource group. You can configure the default
                                     group using `az configure --defaults group=<name>`.
    --admin-password               : Password for the VM if authentication type is 'Password'.
    --os-type                      : Type of OS installed on a custom VHD.  Allowed values:
                                     linux, windows.
    --tags                         : Space-separated tags: key[=value] [key[=value] ...].
    --zone -z           [Preview]  : Availability zone into which to provision the resource.

Global Arguments
    --debug                        : Increase logging verbosity to show all debug logs.

Examples
    Create a default Ubuntu VM.
        az vm create -n MyVm -g MyResourceGroup --image Ubuntu2204
"""

ROOT_HELP = """
Group
    az

Subgroups:
    account            : Manage Azure subscription information.
    connectedmachine   [Preview] : Manage Azure Arc-Enabled Server.
    mg                 : Manage Azure Management Groups.
    zzz                : Last group, with a description that wraps onto
                         the next line.

Commands:
    configure          : Manage Azure CLI configuration.
"""

REST_HELP = """
Command
    az rest : Invoke a custom request.

Arguments
    --url -u [Required] : Request URL.
"""


class TempConfig(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        d = Path(self._tmp.name)
        self._saved = (cfg.CONFIG_DIR, cfg.CONFIG_FILE, cfg.HISTORY_FILE, cfg.FAVORITES_FILE)
        cfg.CONFIG_DIR, cfg.CONFIG_FILE = d, d / "config.json"
        cfg.HISTORY_FILE, cfg.FAVORITES_FILE = d / "history.json", d / "favorites.json"

    def tearDown(self):
        cfg.CONFIG_DIR, cfg.CONFIG_FILE, cfg.HISTORY_FILE, cfg.FAVORITES_FILE = self._saved
        self._tmp.cleanup()


class ParserTests(unittest.TestCase):
    def test_required_param_with_single_space_is_kept(self):
        params = {p["name"]: p for p in discoverer._parse_parameters(VM_CREATE_HELP)}
        self.assertIn("--resource-group -g", params)
        self.assertTrue(params["--resource-group -g"]["required"])
        self.assertTrue(params["--name -n"]["required"])
        self.assertNotIn("--debug", params)

    def test_descriptions_are_clean_and_unwrapped(self):
        params = {p["name"]: p for p in discoverer._parse_parameters(VM_CREATE_HELP)}
        self.assertEqual(params["--name -n"]["description"], "Name of the virtual machine.")
        self.assertIn("configure the default group", params["--resource-group -g"]["description"])
        self.assertTrue(params["--zone -z"]["description"].startswith("[Preview]"))

    def test_inline_allowed_values(self):
        params = {p["name"]: p for p in discoverer._parse_parameters(VM_CREATE_HELP)}
        self.assertEqual(params["--os-type"]["enums"], ["linux", "windows"])
        self.assertNotIn("Allowed", params["--os-type"]["description"])

    def test_group_list_with_tags_and_group_word(self):
        groups = {g["name"]: g for g in discoverer._parse_group_list(ROOT_HELP)}
        # "Groups" in a description used to end the section; [Preview] hid an entry.
        self.assertEqual(set(groups), {"account", "connectedmachine", "mg", "zzz"})
        self.assertEqual(groups["connectedmachine"]["status"], "preview")
        self.assertIn("next line", groups["zzz"]["description"])

    def test_leaf_command_is_detected(self):
        detail = discoverer._parse_group_detail(REST_HELP, "rest")
        self.assertTrue(detail["is_command"])

    def test_root_discovery_uses_help(self):
        with patch.object(discoverer, "check_az_installed", return_value="2.70.0"), \
             patch.object(discoverer, "run_az",
                          return_value=MagicMock(returncode=0, stdout=ROOT_HELP, stderr="")) as run:
            self.assertEqual(len(discoverer.discover_all_groups()), 4)
        self.assertEqual(run.call_args[0][0], ["--help"])

    def test_group_discovery_does_not_fetch_every_command(self):
        discoverer.DISCOVERED_CACHE.clear()
        detail = {"subgroups": [], "commands": [{"name": "list", "description": ""}], "is_command": False}
        with patch.object(discoverer, "discover_group_detail", return_value=detail), \
             patch.object(discoverer, "discover_parameters") as params:
            discoverer.get_or_discover("vm")
        params.assert_not_called()
        discoverer.DISCOVERED_CACHE.clear()

    def test_parameter_failure_is_not_empty_list(self):
        with patch.object(discoverer, "check_az_installed", return_value="2.70.0"), \
             patch.object(discoverer, "run_az", return_value=MagicMock(returncode=2, stdout="", stderr="x")):
            self.assertIsNone(discoverer.discover_parameters(["vm", "nope"]))


class ExecutorTests(TempConfig):
    def run_cmd(self, *args, **kwargs):
        with patch.object(executor, "check_az_installed", return_value="2.70.0"), \
             patch.object(executor, "get_az_cmd", return_value="az"), \
             patch.object(executor.subprocess, "run",
                          return_value=MagicMock(stdout="[]", stderr="", returncode=0)) as run:
            result = executor.execute_az_command(*args, **kwargs)
        return result, run

    def test_caller_list_is_not_mutated(self):
        parts = ["vm", "list"]
        self.run_cmd(parts, {"--resource-group -g": "rg"})
        self.assertEqual(parts, ["vm", "list"])

    def test_unbalanced_quote_is_an_error_not_a_crash(self):
        result, _ = self.run_cmd("find can't")
        self.assertIn("error", result)

    def test_command_text_hides_secrets(self):
        result, run = self.run_cmd(["vm", "create"], {"--admin-password": "S3cret!"})
        self.assertIn("S3cret!", run.call_args[0][0])
        self.assertNotIn("S3cret!", result["command"])

    def test_value_starting_with_dash(self):
        _, run = self.run_cmd(["x"], {"--password": "-abc"})
        self.assertIn("--password=-abc", run.call_args[0][0])

    def test_multi_value_flag_and_positional(self):
        _, run = self.run_cmd(["config", "set"],
                              {"--tags": ["a=1", "b=2"], "--no-wait": True, "KEY_VALUE": "core.x=1"})
        self.assertEqual(run.call_args[0][0],
                         ["az", "config", "set", "core.x=1", "--tags", "a=1", "b=2", "--no-wait",
                          "--output", "json"])

    def test_streaming_has_no_timeout_and_captured_has_no_stdin(self):
        _, run = self.run_cmd(["aks", "create"], capture=False)
        self.assertIsNone(run.call_args.kwargs.get("timeout"))
        _, run = self.run_cmd(["vm", "list"])
        self.assertEqual(run.call_args.kwargs["stdin"], subprocess.DEVNULL)

    def test_text_output_adds_no_invalid_format(self):
        _, run = self.run_cmd(["vm", "--help"], output_format="text")
        self.assertNotIn("--output", run.call_args[0][0])

    def test_logged_out_clears_stored_subscription(self):
        cfg.save_config({"subscription": "Old (12345678...)"})
        with patch.object(executor, "run_az", return_value=MagicMock(returncode=1, stdout="", stderr="")):
            self.assertIsNone(executor.refresh_subscription())
        self.assertIsNone(cfg.load_config()["subscription"])

    def test_logout_failure_is_reported(self):
        with patch.object(executor, "run_attached", return_value=1), \
             patch.object(executor, "refresh_subscription") as refresh:
            self.assertFalse(executor.logout())
        refresh.assert_not_called()


class SecretTests(unittest.TestCase):
    def test_secret_names(self):
        for name in ("--admin-password", "--client-secret", "--sas-token", "--account-key -k",
                     "--connection-string"):
            self.assertTrue(utils.is_secret_param(name), name)
        for name in ("--name -n", "--secret-name", "--key-name", "--resource-group"):
            self.assertFalse(utils.is_secret_param(name), name)
        self.assertTrue(utils.is_secret_param("--value", ["keyvault", "secret", "set"]))

    def test_format_command(self):
        line = utils.format_command(["vm", "create", "--admin-password", "p w", "--password=x",
                                     "--settings", "A=1", "B=2", "--name", "my vm"])
        self.assertEqual(line, 'az vm create --admin-password *** --password=*** '
                               '--settings *** --name "my vm"')

    def test_split_values_keeps_windows_paths(self):
        self.assertEqual(utils.split_values(r'a=1 "b c" C:\dir\file'), ["a=1", "b c", r"C:\dir\file"])


@unittest.skipUnless(os.name == "nt", "Windows batch file behaviour")
class WindowsBatchTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name) / "dir with space"
        self.folder.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_metacharacters_are_not_executed(self):
        az = self.folder / "az.cmd"
        az.write_text("@echo off\r\necho ARGS: %*\r\n")
        cmd = utils.build_az_command(str(az), ["rest", "--url", "/x?a=1&echo", "INJECTED|more"])
        out = subprocess.run(cmd, capture_output=True, text=True).stdout
        self.assertEqual(out.count("\n"), 1, out)  # one line: nothing else ran
        self.assertIn("a=1&echo", out)

    def test_unsafe_characters_are_refused(self):
        az = self.folder / "az.cmd"
        az.write_text("@echo off\r\n")
        with self.assertRaises(ValueError):
            utils.build_az_command(str(az), ["--query", '"x"'])

    def test_msi_layout_calls_python_directly(self):
        wbin = self.folder / "wbin"
        wbin.mkdir()
        (self.folder / "python.exe").write_bytes(b"")
        az = wbin / "az.cmd"
        az.write_text('@echo off\r\nSET AZ_INSTALLER=MSI\r\n"%~dp0\\..\\python.exe" -IBm azure.cli %*\r\n')
        cmd = utils.build_az_command(str(az), ["rest", "--url", "a&b"])
        self.assertEqual(cmd[1:], ["-IBm", "azure.cli", "rest", "--url", "a&b"])
        self.assertTrue(cmd[0].endswith("python.exe"))
        self.assertEqual(utils.az_environment(str(az))["AZ_INSTALLER"], "MSI")


class ConfigTests(TempConfig):
    def test_corrupt_files_do_not_crash(self):
        cfg.CONFIG_FILE.write_text("{bad", encoding="utf-8")
        cfg.HISTORY_FILE.write_text('{"not": "a list"}', encoding="utf-8")
        self.assertEqual(cfg.load_config()["output_format"], "json")
        self.assertEqual(cfg.load_history(), [])
        self.assertTrue(cfg.CONFIG_FILE.with_name("config.json.corrupt").exists())

    def test_partial_config_gets_defaults(self):
        cfg.save_config({"subscription": "S"})
        self.assertEqual(cfg.load_config()["default_location"], "eastus")

    def test_unicode_round_trip(self):
        cfg.save_history("az group create --name grupo-año")
        self.assertEqual(cfg.load_history()[0]["cmd"], "az group create --name grupo-año")


class MenuTests(TempConfig):
    def setUp(self):
        super().setUp()
        self.out = patch.object(menu.console, "print")
        self.out.start()
        patch.object(menu, "print_header").start()
        self.addCleanup(patch.stopall)

    def test_history_with_favorites_does_not_crash(self):
        cfg.save_favorites(["az vm list"])
        cfg.HISTORY_FILE.write_text(json.dumps([{"cmd": "az [/x]", "timestamp": "bad"}]), encoding="utf-8")
        with patch.object(menu.Prompt, "ask", return_value="b"):
            menu.show_history_menu()

    def test_show_raw_list_of_scalars_and_mixed_dicts(self):
        menu._show_raw({"data": ["a", "[/bold]"]})
        menu._show_raw({"data": [{"a": 1}, {"b": 2}], "returncode": 0})

    def test_history_saved_without_az_prefix_or_secret(self):
        params = [{"name": "--admin-password", "required": True}, {"name": "--name -n", "required": True}]
        with patch.object(menu.Prompt, "ask", side_effect=["S3cret", "vm1"]), \
             patch.object(menu.Confirm, "ask", return_value=True), \
             patch.object(menu, "execute_az_command", return_value={"data": None}):
            menu._run_dynamic(["vm", "create"], params)
        self.assertEqual(cfg.load_history()[0]["cmd"], "az vm create --admin-password *** --name vm1")

    def test_flag_and_multi_value_input(self):
        params = [{"name": "--enable-x", "description": "Enable x."},
                  {"name": "--tags", "description": "Space-separated tags."}]
        with patch.object(menu.Prompt, "ask", side_effect=["--", 'a=1 "b=2 3"']), \
             patch.object(menu.Confirm, "ask", return_value=True), \
             patch.object(menu, "execute_az_command", return_value={"data": None}) as run:
            menu._run_dynamic(["x"], params)
        self.assertEqual(run.call_args[0][1], {"--enable-x": True, "--tags": ["a=1", "b=2 3"]})

    def test_leaf_command_opens_command_view(self):
        with patch.object(menu, "check_az_installed", return_value="2.70.0"), \
             patch.object(menu, "get_or_discover",
                          return_value={"subgroups": [], "commands": [], "is_command": True}), \
             patch.object(menu, "show_dynamic_command") as show:
            menu.show_dynamic_group_menu("rest")
        show.assert_called_once_with("", {"name": "rest"})

    def test_out_of_range_and_unicode_digits(self):
        self.assertIsNone(menu._index("0", 3))
        self.assertIsNone(menu._index("²", 3))
        self.assertEqual(menu._index("3", 3), 2)


if __name__ == "__main__":
    unittest.main()
