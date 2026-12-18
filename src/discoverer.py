import re
import shlex
import subprocess

from src.utils import check_az_installed, run_az

DISCOVERED_CACHE = {}
HELP_TIMEOUT = 60

# "name [Preview] : description". az pads the columns but may leave a single space.
_ITEM = re.compile(r"^(?P<name>\S.*?)(?P<tags>(?:\s*\[[^\]]+\])*)\s+:(?:\s+(?P<desc>.*))?$")
_ITEM_NO_COLON = re.compile(r"^(?P<name>\S+(?:\s-\S+)*)(?P<tags>)\s{2,}(?P<desc>.+)$")
_PARAM_NAME = re.compile(r"^(?:--?[A-Za-z]\S*(?:\s+--?\S+)*|<?[A-Z][A-Z0-9_]*>?)$")


def _help_text(args):
    """Output of `az <args> --help`, or None if it failed."""
    if not check_az_installed():
        return None
    try:
        result = run_az(list(args) + ["--help"], timeout=HELP_TIMEOUT)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout if result.stdout.strip() else result.stderr


def _sections(text):
    """Yield (header, items) from az help; items are dicts with name, tags, desc.

    Headers are the unindented lines. Lines indented deeper than the first item
    of a section are the wrapped continuation of the previous description.
    """
    header, entries, base = None, [], None
    for line in text.expandtabs().splitlines():
        s = line.strip()
        if not s:
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            if header is not None:
                yield header, _parse_items(entries)
            header, entries, base = s.rstrip(":").strip(), [], None
        elif header is not None:
            if base is None:
                base = indent
            if indent > base and entries:
                entries[-1] += " " + s
            else:
                entries.append(s)
    if header is not None:
        yield header, _parse_items(entries)


def _parse_items(entries):
    items = []
    for entry in entries:
        m = _ITEM.match(entry) or _ITEM_NO_COLON.match(entry)
        if m:
            items.append({
                "name": m.group("name").strip(),
                "tags": re.findall(r"\[([^\]]+)\]", m.group("tags") or ""),
                "desc": (m.group("desc") or "").strip(),
            })
    return items


def _describe(item):
    """Description including status tags such as [Preview]."""
    return " ".join([f"[{t}]" for t in item["tags"]] + [item["desc"]]).strip()


def discover_all_groups():
    # Plain `az` only prints a banner and an unsectioned list; --help has the sections.
    text = _help_text([])
    return None if text is None else _parse_group_list(text)


def _parse_group_list(text):
    groups = []
    for header, items in _sections(text):
        if header == "Subgroups":
            for item in items:
                desc = _describe(item)
                groups.append({
                    "name": item["name"],
                    "description": desc,
                    "status": _detect_status(desc),
                })
    return groups


def _detect_status(desc):
    for word in ("Deprecated", "Preview", "Experimental"):
        if word in desc:
            return word.lower()
    return "GA"


def discover_group_detail(group_name):
    text = _help_text(shlex.split(group_name))
    return None if text is None else _parse_group_detail(text, group_name)


def _parse_group_detail(text, group_name):
    """Subgroups and commands. is_command: the name is a command (e.g. `az rest`)."""
    detail = {"subgroups": [], "commands": [], "is_command": False}
    for header, items in _sections(text):
        if header == "Command":
            detail["is_command"] = True
        elif header == "Subgroups":
            for item in items:
                detail["subgroups"].append({
                    "name": item["name"],
                    "description": _describe(item),
                    "full_command": f"{group_name} {item['name']}",
                })
        elif header == "Commands":
            for item in items:
                detail["commands"].append({
                    "name": item["name"],
                    "description": _describe(item),
                    "group": group_name,
                })
    return detail


def discover_parameters(full_command_parts):
    """Parameters of a command, or None if its help could not be read."""
    text = _help_text(full_command_parts)
    return None if text is None else _parse_parameters(text)


def _extract_enums(desc):
    for pattern in (r"\s*\[Allowed values:\s*(.+?)\]", r"\s*Allowed values:\s*(.+?)(?:\.(?=\s|$)|$)"):
        m = re.search(pattern, desc)
        if m:
            enums = [e.strip() for e in m.group(1).split(",") if e.strip()]
            return enums, (desc[:m.start()] + desc[m.end():]).strip()
    return None, desc


def _parse_parameters(text):
    params = []
    for header, items in _sections(text):
        # "Arguments", "Authentication Arguments", "Resource Id Arguments"...
        if not header.endswith("Arguments") or header == "Global Arguments":
            continue
        for item in items:
            if not _PARAM_NAME.match(item["name"]):
                continue
            required = "Required" in item["tags"] or "[Required]" in item["desc"]
            tags = [t for t in item["tags"] if t != "Required"]
            desc = re.sub(r"\s*\[Required\]\s*", " ", item["desc"]).strip()
            enums, desc = _extract_enums(desc)
            params.append({
                "name": item["name"],
                "description": _describe({"tags": tags, "desc": desc}),
                "required": required,
                "enums": enums,
            })
    return params


def execute_command(group, command, params=None, output_format="json"):
    from src.executor import execute_az_command
    return execute_az_command(shlex.split(group) + [command], params, output_format)


def get_or_discover(group_name):
    """Group contents, cached. Parameters are looked up later, one command at a time:
    each lookup starts az, so doing it for a whole group would take minutes."""
    if group_name not in DISCOVERED_CACHE:
        detail = discover_group_detail(group_name)
        if not detail or not (detail["subgroups"] or detail["commands"] or detail["is_command"]):
            return detail
        DISCOVERED_CACHE[group_name] = detail
    return DISCOVERED_CACHE[group_name]
