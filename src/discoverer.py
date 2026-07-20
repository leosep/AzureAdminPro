import subprocess
import re
import shlex
from src.utils import check_az_installed, get_az_cmd

DISCOVERED_CACHE = {}


def discover_all_groups():
    if not check_az_installed():
        return None
    try:
        result = subprocess.run([get_az_cmd()], capture_output=True, text=True, timeout=15)
        text = result.stdout + result.stderr
        return _parse_group_list(text)
    except Exception:
        return None


def _parse_group_list(text):
    groups = []
    in_subgroups = False
    for line in text.splitlines():
        s = line.strip()
        if "Subgroups:" in s:
            in_subgroups = True
            continue
        if in_subgroups:
            if not s or s.startswith("Commands:") or "Group" in s:
                in_subgroups = False
                continue
            m = re.match(r"^(\S+)\s+:\s+(.+)$", s)
            if m:
                desc = m.group(2).strip()
                groups.append({
                    "name": m.group(1),
                    "description": desc,
                    "status": _detect_status(desc),
                })
    return groups


def _detect_status(desc):
    if "Deprecated" in desc: return "deprecated"
    if "Preview" in desc: return "preview"
    if "Experimental" in desc: return "experimental"
    return "GA"


def discover_group_detail(group_name):
    if not check_az_installed():
        return None
    cmd = shlex.split(group_name) if " " in group_name else [group_name]
    try:
        result = subprocess.run(
            [get_az_cmd()] + cmd + ["--help"],
            capture_output=True, text=True, timeout=15
        )
        text = result.stdout if result.stdout.strip() else result.stderr
        if result.returncode != 0:
            return None
        return _parse_group_detail(text, group_name)
    except Exception:
        return None


def _parse_group_detail(text, group_name):
    subgroups = []
    commands = []
    section = None

    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("--") or s.startswith("-"):
            if section:
                section = None
            continue
        if "Subgroups:" in s:
            section = "subgroups"
            continue
        if "Commands:" in s:
            section = "commands"
            continue
        if "Arguments" in s or "Examples" in s:
            section = None
            continue
        if section and s:
            m = re.match(r"^(\S+)\s{2,}(.+)$", s)
            if not m:
                m = re.match(r"^(\S+)\s+:\s+(.+)$", s)
            if m and not m.group(1).startswith("-"):
                item = {
                    "name": m.group(1),
                    "description": m.group(2).strip(),
                }
                if section == "subgroups":
                    item["full_command"] = f"{group_name} {m.group(1)}" if " " not in group_name else f"{group_name} {m.group(1)}"
                    subgroups.append(item)
                elif section == "commands":
                    commands.append(item)

    return {"subgroups": subgroups, "commands": commands}


def discover_parameters(full_command_parts):
    if not check_az_installed():
        return []
    cmd = [get_az_cmd()] + full_command_parts + ["--help"]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        text = result.stdout if result.stdout.strip() else result.stderr
        return _parse_parameters(text)
    except Exception:
        return []


def _parse_parameters(text):
    params = []
    in_arguments = False

    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if "Global Arguments" in s:
            in_arguments = False
            continue
        if "Examples" in s:
            in_arguments = False
            continue
        if "Arguments" in s and not s.startswith("--"):
            in_arguments = True
            continue
        if in_arguments and s:
            m = re.match(r"^(--\S+(?:\s+-\S+)?)\s{2,}(.+)$", s)
            if not m:
                m = re.match(r"^(--\S+(?:\s+-\S+)?)\s+:\s+(.+)$", s)
            if m:
                pname = m.group(1).strip()
                desc = m.group(2).strip()
                required = "[Required]" in desc
                clean_desc = re.sub(r"\s*\[Required\]\s*", "", desc).strip()
                enums = None
                enum_m = re.search(r"\[Allowed values:\s*(.+?)\]", clean_desc)
                if enum_m:
                    enums = [e.strip() for e in enum_m.group(1).split(",")]
                    clean_desc = re.sub(r"\s*\[Allowed values:[^\]]+\]", "", clean_desc).strip()
                params.append({
                    "name": pname,
                    "description": clean_desc,
                    "required": required,
                    "enums": enums,
                })

    return params


def execute_command(group, command, params=None, output_format="json"):
    from src.executor import execute_az_command
    cmd_str = f"az {group} {command}"
    return execute_az_command(cmd_str, params, output_format)


def get_or_discover(group_name):
    if group_name in DISCOVERED_CACHE:
        return DISCOVERED_CACHE[group_name]
    detail = discover_group_detail(group_name)
    if detail and detail.get("commands"):
        for c in detail["commands"]:
            c["group"] = group_name
            parts = shlex.split(group_name) if " " in group_name else [group_name]
            c["params"] = discover_parameters(parts + [c["name"]])
        DISCOVERED_CACHE[group_name] = detail
    elif detail and not detail.get("commands"):
        pass
    return detail
