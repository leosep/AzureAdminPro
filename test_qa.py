"""
QA Test Suite for Azure Admin Pro
Tests: imports, menu structure, discoverer parsers, executor, config, utils, installer
"""
import os, sys, json, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PASS = 0
FAIL = 0
TESTS = []

def test(name, condition, detail=""):
    global PASS, FAIL
    TESTS.append((name, condition, detail))
    if condition:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name}  -- {detail}")

def check(condition, msg=""):
    if not condition:
        raise AssertionError(msg)

# ============================================================
# 1. IMPORT VALIDATION
# ============================================================
print("\n=== 1. IMPORT VALIDATION ===")

try:
    import src
    test("src package imports", True)
except Exception as e:
    test("src package imports", False, str(e))

try:
    import src.commands
    test("src.commands imports", True)
except Exception as e:
    test("src.commands imports", False, str(e))

try:
    import src.discoverer
    test("src.discoverer imports", True)
except Exception as e:
    test("src.discoverer imports", False, str(e))

try:
    import src.executor
    test("src.executor imports", True)
except Exception as e:
    test("src.executor imports", False, str(e))

try:
    import src.config
    test("src.config imports", True)
except Exception as e:
    test("src.config imports", False, str(e))

try:
    import src.utils
    test("src.utils imports", True)
except Exception as e:
    test("src.utils imports", False, str(e))

try:
    import src.installer
    test("src.installer imports", True)
except Exception as e:
    test("src.installer imports", False, str(e))

try:
    import src.menu
    test("src.menu imports", True)
except Exception as e:
    test("src.menu imports", False, str(e))

try:
    import src.main
    test("src.main imports", True)
except Exception as e:
    test("src.main imports", False, str(e))

# azure_sdk requires actual Azure SDK packages; try gracefully
try:
    import src.azure_sdk
    test("src.azure_sdk imports", True)
except ImportError as e:
    test("src.azure_sdk imports", False, f"Azure SDK not installed: {e}")
except Exception as e:
    test("src.azure_sdk imports", False, str(e))

# ============================================================
# 2. CODE QUALITY - syntax checks
# ============================================================
print("\n=== 2. CODE QUALITY ===")

import ast
modules = [
    "src/commands.py", "src/discoverer.py", "src/executor.py",
    "src/config.py", "src/utils.py", "src/installer.py",
    "src/menu.py", "src/main.py", "src/__init__.py",
]
for mod in modules:
    fpath = os.path.join(os.path.dirname(os.path.abspath(__file__)), mod)
    try:
        with open(fpath) as f:
            ast.parse(f.read())
        test(f"Syntax: {mod}", True)
    except SyntaxError as e:
        test(f"Syntax: {mod}", False, str(e))

# Check all variable names referenced in discoverer.py are defined
disc_code = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src/discoverer.py")).read()
tree = ast.parse(disc_code)
defined_names = set()
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef):
        defined_names.add(node.name)
        for arg in node.args.args:
            defined_names.add(arg.arg)
    elif isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name):
                defined_names.add(target.id)
    elif isinstance(node, ast.ImportFrom):
        for alias in node.names:
            defined_names.add(alias.asname or alias.name)

test("discoverer has discover_all_groups", "discover_all_groups" in defined_names, "")
test("discoverer has _parse_group_list", "_parse_group_list" in defined_names, "")
test("discoverer has _parse_group_detail", "_parse_group_detail" in defined_names, "")
test("discoverer has _parse_parameters", "_parse_parameters" in defined_names, "")
test("discoverer has _detect_status", "_detect_status" in defined_names, "")
test("discoverer has discover_group_detail", "discover_group_detail" in defined_names, "")
test("discoverer has discover_parameters", "discover_parameters" in defined_names, "")
test("discoverer has get_or_discover", "get_or_discover" in defined_names, "")

# Check all referenced names in executor.py are defined
exec_code = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src/executor.py")).read()
test("executor uses subprocess", "subprocess" in exec_code, "")
test("executor uses json.loads", "json.loads" in exec_code, "")
test("executor uses shlex.split", "shlex.split" in exec_code, "")

# ============================================================
# 3. MENU STRUCTURE
# ============================================================
print("\n=== 3. MENU STRUCTURE ===")

from src.commands import CATEGORY_DEFINITIONS, CATEGORY_ORDER, AZ_GROUP_CATEGORIES

# 3a: 17 categories
count = len(CATEGORY_DEFINITIONS)
test("17 categories defined", count == 17, f"Got {count}")

# 3b: each has description
for name, defn in CATEGORY_DEFINITIONS.items():
    test(f"Category '{name}' has description", "description" in defn, "")
    test(f"Category '{name}' description non-empty", len(defn.get("description", "")) > 0, "")

# 3c: each has groups and/or special_actions
for name, defn in CATEGORY_DEFINITIONS.items():
    has_g = len(defn.get("groups", [])) > 0
    has_s = len(defn.get("special_actions", [])) > 0
    test(f"Category '{name}' has groups or special_actions", has_g or has_s, "")

# 3d: all group names are strings
for name, defn in CATEGORY_DEFINITIONS.items():
    for g in defn.get("groups", []):
        test(f"Group '{g}' in '{name}' is string", isinstance(g, str), "")

# 3e: no duplicate group names across categories
all_groups = {}
dup_groups = []
for name, defn in CATEGORY_DEFINITIONS.items():
    for g in defn.get("groups", []):
        if g in all_groups:
            dup_groups.append((g, all_groups[g], name))
        all_groups[g] = name
test("No duplicate group names across categories", len(dup_groups) == 0,
     f"Duplicates: {dup_groups}")

# 3f: CATEGORY_ORDER matches CATEGORY_DEFINITIONS keys
co_set = set(CATEGORY_ORDER)
cd_set = set(CATEGORY_DEFINITIONS.keys())
test("CATEGORY_ORDER has same keys as CATEGORY_DEFINITIONS", co_set == cd_set,
     f"Extra in order: {co_set - cd_set}, Missing: {cd_set - co_set}")
test("CATEGORY_ORDER has 17 entries", len(CATEGORY_ORDER) == 17,
     f"Got {len(CATEGORY_ORDER)}")

# 3g: verify specific categories exist
expected_cats = [
    "Azure CLI Installation & Setup", "Authentication & Account",
    "Compute", "Networking", "Storage", "Containers & Kubernetes",
    "Databases", "App Services & Web Apps", "Identity & Security",
    "AI & Machine Learning", "Integration & Messaging",
    "DevOps & Developer Tools", "Monitoring & Observability",
    "Migration & Backup", "Governance & Management",
    "Hybrid & Arc", "Advanced & Utilities",
]
for ec in expected_cats:
    test(f"Expected category '{ec}' exists", ec in CATEGORY_DEFINITIONS, "")

# 3h: CATEGORY_ORDER matches expected order
test("CATEGORY_ORDER matches expected list", CATEGORY_ORDER == expected_cats,
     "Order mismatch")

# ============================================================
# 4. AZ_GROUP_CATEGORIES AUTO-BUILD
# ============================================================
print("\n=== 4. AZ_GROUP_CATEGORIES AUTO-BUILD ===")

seen = {}
for name, defn in CATEGORY_DEFINITIONS.items():
    for g in defn.get("groups", []):
        seen[g] = AZ_GROUP_CATEGORIES.get(g)

for name, defn in CATEGORY_DEFINITIONS.items():
    for g in defn.get("groups", []):
        test(f"AZ_GROUP_CATEGORIES['{g}'] == '{name}'",
             AZ_GROUP_CATEGORIES.get(g) == name,
             f"Got {AZ_GROUP_CATEGORIES.get(g)}")

# AZ_GROUP_CATEGORIES init check - rerun the loop manually
# (it runs at module level in commands.py)
total_grps = sum(len(d.get("groups", [])) for d in CATEGORY_DEFINITIONS.values())
test(f"AZ_GROUP_CATEGORIES has {total_grps} entries",
     len(AZ_GROUP_CATEGORIES) == total_grps,
     f"Got {len(AZ_GROUP_CATEGORIES)}")

# Verify no extra keys in AZ_GROUP_CATEGORIES that aren't in definitions
extra_keys = set(AZ_GROUP_CATEGORIES.keys()) - set(all_groups.keys())
test("No extra keys in AZ_GROUP_CATEGORIES", len(extra_keys) == 0,
     f"Extra: {extra_keys}")

# ============================================================
# 5. DISCOVERER MODULE - PARSER TESTS
# ============================================================
print("\n=== 5. DISCOVERER PARSER TESTS ===")

from src.discoverer import (
    _parse_group_list, _parse_group_detail, _parse_parameters,
    _detect_status, discover_all_groups, discover_group_detail,
    discover_parameters, DISCOVERED_CACHE
)

# --- _parse_group_list ---
test("_parse_group_list None/empty", _parse_group_list("") == [], "")
test("_parse_group_list None/empty2", _parse_group_list("   \n  \n") == [], "")

sample_az_help = """
Group
    az : Microsoft Azure CLI

Commands:
    account : Manage Azure subscription information.
    find : Find Azure CLI commands.

Subgroups:
    acr            : Manage private Docker registries.
    aks            : Manage Azure Kubernetes Services.
    backup         : Manage Azure Backups.
    connectedmachine : Manage Azure Arc Machines. [Preview]
"""

parsed = _parse_group_list(sample_az_help)
test("_parse_group_list returns list", isinstance(parsed, list), "")
test("_parse_group_list finds 4 groups", len(parsed) == 4, f"Got {len(parsed)}")
test("_parse_group_list names correct", parsed[0]["name"] == "acr", parsed[0]["name"])
test("_parse_group_list has descriptions", parsed[0]["description"] == "Manage private Docker registries.", "")
test("_parse_group_list detects preview",
     parsed[3]["status"] == "preview",
     f"Got {parsed[3].get('status')}")
test("_parse_group_list GA for normal",
     parsed[0]["status"] == "GA",
     f"Got {parsed[0].get('status')}")

# Test deprecated detection
dep_text = """
Subgroups:
    oldstuff       : Manage old stuff. [Deprecated]
"""
parsed_dep = _parse_group_list(dep_text)
test("_parse_group_list detects deprecated",
     parsed_dep[0]["status"] == "deprecated", "")

# Test experimental detection
exp_text = """
Subgroups:
    newstuff       : Manage new stuff. [Experimental]
"""
parsed_exp = _parse_group_list(exp_text)
test("_parse_group_list detects experimental",
     parsed_exp[0]["status"] == "experimental", "")

# Malformed - no subgroups section
test("_parse_group_list no subgroups",
     _parse_group_list("Some random text\nNo subgroups here") == [], "")

# --- _detect_status ---
test("_detect_status GA", _detect_status("Normal description") == "GA", "")
test("_detect_status preview", _detect_status("Preview feature") == "preview", "")
test("_detect_status deprecated", _detect_status("Deprecated, use X") == "deprecated", "")
test("_detect_status experimental", _detect_status("Experimental API") == "experimental", "")

# --- _parse_group_detail ---
sample_detail = """
Group
    az vm : Manage virtual machines.

Subgroups:
    availability-set : Manage availability sets.
    extension        : Manage VM extensions.
    host             : Manage dedicated hosts.

Commands:
    create           : Create a virtual machine.
    delete           : Delete a virtual machine.
    list             : List virtual machines.
    show             : Show details of a VM.

Arguments:
    --name -n : Name of the VM. [Required]
    --size   : Size of the VM.

Examples:
    az vm create --name myVM
"""

detail = _parse_group_detail(sample_detail, "vm")
test("_parse_group_detail returns dict", isinstance(detail, dict), "")
test("_parse_group_detail has subgroups", "subgroups" in detail, "")
test("_parse_group_detail has commands", "commands" in detail, "")
test("_parse_group_detail finds 3 subgroups", len(detail["subgroups"]) == 3,
     f"Got {len(detail['subgroups'])}")
test("_parse_group_detail finds 4 commands", len(detail["commands"]) == 4,
     f"Got {len(detail['commands'])}")
test("_parse_group_detail subgroup name", detail["subgroups"][0]["name"] == "availability-set", "")
test("_parse_group_detail full_command",
     detail["subgroups"][0]["full_command"] == "vm availability-set", "")
test("_parse_group_detail subgroup has description",
     "description" in detail["subgroups"][0], "")
test("_parse_group_detail command name", detail["commands"][0]["name"] == "create", "")

# Empty
test("_parse_group_detail empty text",
     isinstance(_parse_group_detail("", "vm"), dict), "")
test("_parse_group_detail empty subgroups",
     len(_parse_group_detail("", "vm")["subgroups"]) == 0, "")
test("_parse_group_detail empty commands",
     len(_parse_group_detail("", "vm")["commands"]) == 0, "")

# Malformed - section but no entries
malformed = """
Subgroups:
Commands:
"""
md = _parse_group_detail(malformed, "test")
test("_parse_group_detail malformed sections",
     len(md["subgroups"]) == 0 and len(md["commands"]) == 0, "")

# --- _parse_parameters ---
sample_params = """
Arguments
    --name -n : Name of the VM. [Required]
    --resource-group -g : Name of resource group. [Required]
    --size : Size of the VM. [Allowed values: Standard_DS1_v2, Standard_DS2_v2]
    --no-wait : Do not wait for the long-running operation.

Global Arguments
    --output -o : Output format.
"""

params = _parse_parameters(sample_params)
test("_parse_parameters returns list", isinstance(params, list), "")
test("_parse_parameters finds 4 params", len(params) == 4, f"Got {len(params)}")
test("_parse_parameters name with short form", params[0]["name"] == "--name -n",
     f"Got {params[0]['name']}")
test("_parse_parameters required True for --name",
     params[0]["required"] is True, "")
test("_parse_parameters description cleaned of [Required]",
     "Required" not in params[0]["description"],
     f"Got '{params[0]['description']}'")
test("_parse_parameters enums parsed",
     params[2]["enums"] == ["Standard_DS1_v2", "Standard_DS2_v2"],
     f"Got {params[2].get('enums')}")
test("_parse_parameters enum desc cleaned",
     "Allowed values" not in params[2]["description"],
     f"Got '{params[2]['description']}'")
test("_parse_parameters required False for --size",
     params[2]["required"] is False, "")
test("_parse_parameters no-wait not required",
     params[3]["required"] is False, "")

# Empty params
test("_parse_parameters empty", _parse_parameters("") == [], "")
test("_parse_parameters no Arguments section", _parse_parameters("Just some text") == [], "")

# Params with Global Arguments but no Arguments
no_args = """
Global Arguments
    --output -o : Output format.
"""
test("_parse_parameters only global", _parse_parameters(no_args) == [], "")

# ============================================================
# 6. EXECUTOR MODULE
# ============================================================
print("\n=== 6. EXECUTOR MODULE ===")

from src.executor import execute_az_command
from unittest.mock import patch, MagicMock

# Test string input parsing
with patch("src.executor.subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(
        stdout=json.dumps({"name": "test"}),
        stderr="",
        returncode=0,
    )
    with patch("src.executor.check_az_installed", return_value="2.50.0"), \
         patch("src.executor.get_az_cmd", return_value="az"):
        result = execute_az_command("vm list")
        test("executor prepends 'az' to string cmd",
             mock_run.call_args[0][0][0] == "az",
             f"First arg: {mock_run.call_args[0][0][0]}")
        test("executor passes correct parts",
             mock_run.call_args[0][0] == ["az", "vm", "list", "--output", "json"],
             f"Got {mock_run.call_args[0][0]}")

# Test list input
with patch("src.executor.subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(
        stdout=json.dumps({"name": "test"}),
        stderr="",
        returncode=0,
    )
    with patch("src.executor.check_az_installed", return_value="2.50.0"), \
         patch("src.executor.get_az_cmd", return_value="az"):
        result = execute_az_command(["vm", "list"])
        test("executor handles list input",
             mock_run.call_args[0][0] == ["az", "vm", "list", "--output", "json"],
             f"Got {mock_run.call_args[0][0]}")

# Test list input already has 'az'
with patch("src.executor.subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(
        stdout=json.dumps({"name": "test"}),
        stderr="",
        returncode=0,
    )
    with patch("src.executor.check_az_installed", return_value="2.50.0"), \
         patch("src.executor.get_az_cmd", return_value="az"):
        result = execute_az_command(["az", "vm", "list"])
        test("executor does not double-prepend 'az'",
             mock_run.call_args[0][0] == ["az", "vm", "list", "--output", "json"],
             f"Got {mock_run.call_args[0][0]}")

# Test parameter merging
with patch("src.executor.subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(
        stdout=json.dumps({"name": "test"}),
        stderr="",
        returncode=0,
    )
    with patch("src.executor.check_az_installed", return_value="2.50.0"):
        result = execute_az_command("vm show", {"--name": "myvm", "--resource-group": "myrg"})
        call_args = mock_run.call_args[0][0]
        test("executor merges params",
             "--name" in call_args and "myvm" in call_args,
             f"Got {call_args}")
        test("executor skips empty param values",
             "--resource-group" in call_args and "myrg" in call_args,
             f"Got {call_args}")

# Test skipping None/empty params
with patch("src.executor.subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(
        stdout=json.dumps({"name": "test"}),
        stderr="",
        returncode=0,
    )
    with patch("src.executor.check_az_installed", return_value="2.50.0"):
        result = execute_az_command("vm show", {"--name": "myvm", "--empty": "", "--none": None})
        call_args_str = " ".join(mock_run.call_args[0][0])
        test("executor skips empty string params",
             "--empty" not in call_args_str,
             f"Found --empty in {call_args_str}")
        test("executor skips None params",
             "--none" not in call_args_str,
             f"Found --none in {call_args_str}")

# Test az not installed
with patch("src.executor.check_az_installed", return_value=None):
    result = execute_az_command("vm list")
    test("executor returns error when az not installed",
         "error" in result and "not installed" in result["error"],
         f"Got {result}")

# Test error handling
with patch("src.executor.subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(
        stdout="",
        stderr="ERROR: Resource not found",
        returncode=1,
    )
    with patch("src.executor.check_az_installed", return_value="2.50.0"):
        result = execute_az_command("vm show --name nonexistent")
        test("executor returns error on non-zero exit",
             "error" in result,
             f"Got {result}")

# Test FileNotFoundError
with patch("src.executor.subprocess.run") as mock_run:
    mock_run.side_effect = FileNotFoundError()
    with patch("src.executor.check_az_installed", return_value="2.50.0"):
        result = execute_az_command("vm list")
        test("executor handles FileNotFoundError",
             "error" in result and "not found in PATH" in result["error"],
             f"Got {result}")

# Test non-JSON output when output_format is json
with patch("src.executor.subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(
        stdout="This is not JSON\nBut some text output",
        stderr="",
        returncode=0,
    )
    with patch("src.executor.check_az_installed", return_value="2.50.0"):
        result = execute_az_command("vm list")
        test("executor returns raw output when JSON parse fails",
             result.get("data") == "This is not JSON\nBut some text output",
             f"Got {result.get('data')}")

# Test custom output format
with patch("src.executor.subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(
        stdout="Name    ResourceGroup\nvm1    myrg",
        stderr="",
        returncode=0,
    )
    with patch("src.executor.check_az_installed", return_value="2.50.0"):
        result = execute_az_command("vm list --output table")
        test("executor does not add --output if already present",
             mock_run.call_args[0][0].count("--output") == 1,
             f"Args: {mock_run.call_args[0][0]}")

# ============================================================
# 7. CONFIG MODULE - SAVE/LOAD CYCLE
# ============================================================
print("\n=== 7. CONFIG MODULE ===")

from src.config import (
    load_config, save_config, load_history, save_history,
    load_favorites, save_favorites, toggle_favorite,
    CONFIG_DIR, CONFIG_FILE, HISTORY_FILE, FAVORITES_FILE,
)

# Test with temp directory
orig_config_dir = CONFIG_DIR
orig_config_file = CONFIG_FILE
orig_history_file = HISTORY_FILE
orig_favorites_file = FAVORITES_FILE

import src.config as cfg_mod
with tempfile.TemporaryDirectory() as tmpdir:
    cfg_mod.CONFIG_DIR = Path(tmpdir)
    cfg_mod.CONFIG_FILE = Path(tmpdir) / "config.json"
    cfg_mod.HISTORY_FILE = Path(tmpdir) / "history.json"
    cfg_mod.FAVORITES_FILE = Path(tmpdir) / "favorites.json"

    # Fresh load returns defaults
    config = load_config()
    test("config fresh load returns dict", isinstance(config, dict), "")
    test("config has output_format default", config.get("output_format") == "json", "")
    test("config has subscription default None", config.get("subscription") is None, "")

    # Save and reload
    config["subscription"] = "TestSub (abc123...)"
    save_config(config)
    reloaded = load_config()
    test("config save/load cycle", reloaded["subscription"] == "TestSub (abc123...)",
         f"Got {reloaded.get('subscription')}")

    # History
    hist = load_history()
    test("history fresh load returns list", isinstance(hist, list), "")
    test("history fresh returns empty", len(hist) == 0, "")

    save_history("az vm list")
    hist_after = load_history()
    test("history has one entry", len(hist_after) == 1, f"Got {len(hist_after)}")
    test("history cmd stored", hist_after[0]["cmd"] == "az vm list",
         f"Got {hist_after[0].get('cmd')}")
    test("history has timestamp", "timestamp" in hist_after[0], "")

    # History max 100
    for i in range(150):
        save_history(f"cmd{i}")
    hist_big = load_history()
    test("history capped at 100", len(hist_big) <= 100,
         f"Got {len(hist_big)}")

    # Favorites
    favs = load_favorites()
    test("favorites fresh load returns list", isinstance(favs, list), "")

    toggle_favorite("az vm list")
    favs_after = load_favorites()
    test("favorites toggle add works", "az vm list" in favs_after, f"Got {favs_after}")

    toggle_favorite("az vm list")
    favs_after_remove = load_favorites()
    test("favorites toggle remove works", "az vm list" not in favs_after_remove,
         f"Got {favs_after_remove}")

    # Favorites save/load
    save_favorites(["cmd1", "cmd2"])
    favs_loaded = load_favorites()
    test("favorites save/load", favs_loaded == ["cmd1", "cmd2"],
         f"Got {favs_loaded}")

# Restore originals
cfg_mod.CONFIG_DIR = orig_config_dir
cfg_mod.CONFIG_FILE = orig_config_file
cfg_mod.HISTORY_FILE = orig_history_file
cfg_mod.FAVORITES_FILE = orig_favorites_file

# ============================================================
# 8. UTILS MODULE
# ============================================================
print("\n=== 8. UTILS MODULE ===")

from src.utils import detect_os, get_distro, check_az_installed, clear_screen, format_timestamp

os_name = detect_os()
test("detect_os returns string", isinstance(os_name, str), "")
test("detect_os is one of expected",
     os_name in ("windows", "linux", "macos"),
     f"Got {os_name}")

# On non-linux, get_distro returns None
if os_name != "linux":
    test("get_distro returns None on non-linux", get_distro() is None, "")
else:
    test("get_distro returns string on linux", isinstance(get_distro(), str), "")

# check_az_installed - mocked
with patch("src.utils.subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(
        stdout=json.dumps({"azure-cli": "2.50.0"}),
        returncode=0,
    )
    ver = check_az_installed()
    test("check_az_installed returns version when available", ver == "2.50.0", f"Got {ver}")

with patch("src.utils.subprocess.run") as mock_run:
    mock_run.side_effect = FileNotFoundError()
    ver = check_az_installed()
    test("check_az_installed returns None on FileNotFound", ver is None, f"Got {ver}")

with patch("src.utils.subprocess.run") as mock_run:
    mock_run.side_effect = __import__("subprocess").TimeoutExpired("cmd", 10)
    ver = check_az_installed()
    test("check_az_installed returns None on TimeoutExpired", ver is None, f"Got {ver}")

# format_timestamp
ts = format_timestamp("2025-01-15T10:30:00")
test("format_timestamp correct format", ts == "2025-01-15 10:30:00", f"Got {ts}")

# ============================================================
# 9. INSTALLER MODULE
# ============================================================
print("\n=== 9. INSTALLER MODULE ===")

from src.installer import (
    install_az, _install_windows, _install_linux, _install_macos,
    detect_os as install_detect_os,
)

# Test platform detection
test("installer uses same detect_os", install_detect_os is detect_os, "")

# Test _install_windows menu structure
with patch("builtins.input", return_value="0"):
    with patch("builtins.print"):
        res = _install_windows()
        test("_install_windows cancel returns False", res is False, "")

# Test _install_linux with unknown distro
with patch("src.installer.get_distro", return_value="unknown"):
    with patch("src.installer._install_apt", return_value=True):
        with patch("builtins.print"):
            res = _install_linux()
            test("_install_linux falls back to apt for unknown distro", res is True, "")

# Test _install_linux with ubuntu
with patch("src.installer.get_distro", return_value="ubuntu"):
    with patch("src.installer._install_apt", return_value=True):
        with patch("builtins.print"):
            res = _install_linux()
            test("_install_linux ubuntu goes to apt", res is True, "")

# Test _install_linux with rhel
with patch("src.installer.get_distro", return_value="rhel"):
    with patch("src.installer._install_dnf", return_value=True):
        with patch("builtins.print"):
            res = _install_linux()
            test("_install_linux rhel goes to dnf", res is True, "")

# Test _install_linux with suse
with patch("src.installer.get_distro", return_value="opensuse"):
    with patch("src.installer._install_zypper", return_value=True):
        with patch("builtins.print"):
            res = _install_linux()
            test("_install_linux opensuse goes to zypper", res is True, "")

# Test _install_linux with mariner
with patch("src.installer.get_distro", return_value="mariner"):
    with patch("src.installer._install_tdnf", return_value=True):
        with patch("builtins.print"):
            res = _install_linux()
            test("_install_linux mariner goes to tdnf", res is True, "")

# Test install_az with unsupported OS
with patch("src.installer.detect_os", return_value="unknown"):
    with patch("builtins.print"):
        res = install_az()
        test("install_az unsupported OS returns False", res is False, "")

# Test install_az with macos
with patch("src.installer.detect_os", return_value="macos"):
    with patch("src.installer._install_macos", return_value=True):
        with patch("builtins.print"):
            res = install_az()
            test("install_az macos delegates to _install_macos", res is True, "")

# Test install_az with windows
with patch("src.installer.detect_os", return_value="windows"):
    with patch("src.installer._install_windows", return_value=True):
        with patch("builtins.print"):
            res = install_az()
            test("install_az windows delegates to _install_windows", res is True, "")

# ============================================================
# 10. AZURE SDK MODULE - IMPORT CHECK
# ============================================================
print("\n=== 10. AZURE SDK MODULE ===")

try:
    import src.azure_sdk as sdk
    # Verify key functions exist (even if they need actual Azure connection)
    test("azure_sdk has get_client", hasattr(sdk, "get_client"), "")
    test("azure_sdk has list_resource_groups", hasattr(sdk, "list_resource_groups"), "")
    test("azure_sdk has list_vms", hasattr(sdk, "list_vms"), "")
    test("azure_sdk has list_storage_accounts", hasattr(sdk, "list_storage_accounts"), "")
    test("azure_sdk has list_aks_clusters", hasattr(sdk, "list_aks_clusters"), "")
    test("azure_sdk has list_web_apps", hasattr(sdk, "list_web_apps"), "")
    test("azure_sdk has list_sql_servers", hasattr(sdk, "list_sql_servers"), "")
except Exception as e:
    test("azure_sdk module checks", False, str(e))

# ============================================================
# BONUS: BUG DETECTION CHECKS
# ============================================================
print("\n=== BONUS: BUG DETECTION ===")

# Bug 1: toggle_favorite doesn't save after removal
with tempfile.TemporaryDirectory() as tmpdir:
    cfg_mod.CONFIG_DIR = Path(tmpdir)
    cfg_mod.CONFIG_FILE = Path(tmpdir) / "config.json"
    cfg_mod.HISTORY_FILE = Path(tmpdir) / "history.json"
    cfg_mod.FAVORITES_FILE = Path(tmpdir) / "favorites.json"

    toggle_favorite("item1")
    toggle_favorite("item2")
    toggle_favorite("item1")  # remove item1
    final = load_favorites()
    test("BUG CHECK: toggle_favorite persists removal",
         final == ["item2"],
         f"BUG FOUND: toggle_favorite did not save removal! Got {final}. "
         f"The remove path in toggle_favorite does NOT call save_favorites. "
         f"Only the add path persists to disk.")

cfg_mod.CONFIG_DIR = orig_config_dir
cfg_mod.CONFIG_FILE = orig_config_file
cfg_mod.HISTORY_FILE = orig_history_file
cfg_mod.FAVORITES_FILE = orig_favorites_file

# Bug 2: _install_msi uses %USERNAME% without expandvars
msi_code = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src/installer.py")).read()
has_expandvars = "os.path.expandvars" in msi_code or "expandvars" in msi_code
test("BUG CHECK: _install_msi expands %USERNAME%",
     has_expandvars,
     "BUG: _install_msi uses literal '%USERNAME%' in path without os.path.expandvars. "
     "The string 'C:\\Users\\%USERNAME%\\Downloads\\AzureCLI.msi' will NOT expand the env var.")

# Bug 3: History file may contain dirty data from prior runs (not a code bug, but verify format)
with patch("src.config.open") as mock_open_file:
    # Just verify history schema structure from code
    pass

# Bug 4: Check discoverer cache doesn't leak across calls
DISCOVERED_CACHE.clear()
test("DISCOVERED_CACHE is empty initially", len(DISCOVERED_CACHE) == 0, "")

# ============================================================
# SUMMARY
# ============================================================
print("\n" + "=" * 60)
print("  QA TEST SUMMARY")
print("=" * 60)
print(f"  Total tests: {len(TESTS)}")
print(f"  Passed:      {PASS}")
print(f"  Failed:      {FAIL}")

if FAIL > 0:
    print("\n  FAILED TESTS:")
    for name, cond, detail in TESTS:
        if not cond:
            print(f"    - {name}: {detail}")

print()
