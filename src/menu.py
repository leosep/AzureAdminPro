import re
import shlex
import sys

from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from src.commands import (
    AZ_GROUP_CATEGORIES, CATEGORY_DEFINITIONS, CATEGORY_ORDER, GROUP_FRIENDLY_NAMES,
)
from src.config import load_config, load_favorites, load_history, save_history, toggle_favorite
from src.discoverer import (
    DISCOVERED_CACHE, discover_all_groups, discover_parameters, get_or_discover,
)
from src.executor import (
    build_args, execute_az_command, login_device_code, login_identity, login_interactive,
    login_sp, logout, run_attached,
)
from src.installer import install_az
from src.utils import (
    check_az_installed, clear_screen, format_command, format_timestamp, is_secret_param,
    split_values,
)

console = Console()

# Typed as a value, passes the option without one (az help doesn't mark flags as such).
FLAG_ONLY = "--"
KNOWN_FLAGS = {"--no-wait", "--yes"}
HTTP_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
OUTPUT_FORMATS = {"json", "jsonc", "yaml", "yamlc", "table", "tsv", "none"}

_notice = None


def _set_notice(message):
    """Message for the next screen: printing it now would be wiped by the redraw."""
    global _notice
    _notice = message


def _ask_option(color="cyan"):
    return (Prompt.ask(f"[bold {color}]Option", default=None) or "").strip().upper()


def _ask(label, **kwargs):
    return (Prompt.ask(label, default=None, show_default=False, **kwargs) or "").strip()


def _pause():
    Prompt.ask("[dim]Press Enter", default=None)


def _index(choice, total):
    """Zero-based index for a menu choice, or None if it isn't valid."""
    if choice.isascii() and choice.isdigit() and 1 <= int(choice) <= total:
        return int(choice) - 1
    return None


def print_header(subtitle=None):
    global _notice
    clear_screen()
    azv = check_az_installed()
    h = "[bold cyan]  Azure Admin Pro v1.0.0  [/bold cyan]"
    if azv:
        h += f"\n[dim]az CLI: v{escape(azv)}[/dim]"
    sub = load_config().get("subscription") or "Not set"
    h += f"\n[dim]Subscription: {escape(str(sub))}[/dim]"
    if subtitle:
        h += f"\n[bold yellow]{escape(subtitle)}[/bold yellow]"
    console.print(Panel(h, box=box.DOUBLE_EDGE, border_style="cyan"))
    if _notice:
        console.print(_notice)
        _notice = None


def show_main_menu():
    while True:
        print_header()
        t = Table(show_header=True, header_style="bold cyan", box=box.ROUNDED)
        t.add_column("#", style="dim", width=3)
        t.add_column("Category", style="bold white")
        t.add_column("Description", style="dim")
        for i, c in enumerate(CATEGORY_ORDER, 1):
            t.add_row(str(i), escape(c), escape(CATEGORY_DEFINITIONS.get(c, {}).get("description", "")))
        t.add_row("", "")
        t.add_row("A", "Browse All az Services (Uncategorized)", "Discover every Azure CLI group")
        t.add_row("H", "History & Favorites", "Recent commands and favorites")
        t.add_row("Q", "Quit", "Exit")
        console.print(t)
        console.print()
        ch = _ask_option()
        if ch == "Q":
            console.print("[yellow]Goodbye![/yellow]")
            sys.exit(0)
        if ch == "H":
            show_history_menu()
            continue
        if ch == "A":
            browse_all_services()
            continue
        i = _index(ch, len(CATEGORY_ORDER))
        if i is not None:
            show_category_menu(CATEGORY_ORDER[i])
            continue
        _set_notice("[red]Invalid option[/red]")


def show_category_menu(cat_name):
    cat = CATEGORY_DEFINITIONS.get(cat_name, {})
    specials = cat.get("special_actions", [])
    groups = cat.get("groups", [])

    while True:
        print_header(subtitle=f"  {cat_name}")

        t = Table(show_header=True, header_style="bold yellow", box=box.ROUNDED)
        t.add_column("#", style="dim", width=3)
        t.add_column("Action / Service", style="bold white")
        t.add_column("Description", style="dim")

        idx = 1
        for s in specials:
            t.add_row(str(idx), f"[cyan]> {escape(s['name'])}[/cyan]", escape(s.get("description", "")))
            idx += 1
        if specials and groups:
            t.add_row("--", "[dim]--- az service groups ---[/dim]", "")
        for g in groups:
            fname = GROUP_FRIENDLY_NAMES.get(g, g.replace("-", " ").title())
            t.add_row(str(idx), f"[green]{escape(fname)}[/green] [dim](az {escape(g)})[/dim]", "")
            idx += 1

        t.add_row("", "")
        t.add_row("B", "Back to Main Menu", "")
        console.print(t)
        console.print()
        if specials:
            console.print("[dim]> Items are quick actions. 'az' items are service groups you can explore.[/dim]\n")

        ch = _ask_option("yellow")
        if ch == "B":
            return
        i = _index(ch, len(specials) + len(groups))
        if i is None:
            _set_notice("[red]Invalid option[/red]")
        elif i < len(specials):
            handle_special_action(specials[i])
        else:
            show_dynamic_group_menu(groups[i - len(specials)])


def handle_special_action(action):
    aid = action["id"]
    if aid == "install_cli":
        print_header(subtitle="  Install Azure CLI")
        console.print("[yellow]Starting Azure CLI installation...[/yellow]\n")
        if install_az():
            DISCOVERED_CACHE.clear()
            ver = check_az_installed(refresh=True)
            if ver:
                console.print(f"[green]Azure CLI v{escape(ver)} installed![/green]")
            else:
                console.print("[yellow]Installed, but az was not found. Restart the terminal.[/yellow]")
        else:
            console.print("[red]Installation failed or cancelled.[/red]")

    elif aid == "az_version":
        print_header(subtitle="  Azure CLI Version")
        _show_raw(execute_az_command("version"))

    elif aid == "az_upgrade":
        print_header(subtitle="  Upgrade Azure CLI")
        console.print("[yellow]Upgrading Azure CLI...[/yellow]")
        if run_attached(["upgrade"]) != 0:
            console.print("[red]The upgrade did not complete.[/red]")
        DISCOVERED_CACHE.clear()
        check_az_installed(refresh=True)

    elif aid == "extension_list":
        print_header(subtitle="  Installed Extensions")
        _show_raw(execute_az_command("extension list"))

    elif aid == "extension_add":
        print_header(subtitle="  Install Extension")
        name = _ask("[bold cyan]Extension name")
        if name:
            console.print("[yellow]Installing...[/yellow]")
            _show_raw(execute_az_command(["extension", "add", "--yes"], {"--name": name}))

    elif aid == "extension_list_available":
        print_header(subtitle="  Available Extensions")
        _show_raw(execute_az_command("extension list-available", output_format="table"))

    elif aid == "login_interactive":
        print_header(subtitle="  Login to Azure")
        login_interactive()

    elif aid == "login_device_code":
        print_header(subtitle="  Login (Device Code)")
        login_device_code()

    elif aid == "login_sp":
        print_header(subtitle="  Service Principal Login")
        cid = _ask("  Client ID / App ID")
        tid = _ask("  Tenant ID")
        secret = _ask("  Client secret", password=True)
        console.print()
        if Confirm.ask("[bold yellow]Proceed?"):
            login_sp(cid, tid, secret)

    elif aid == "login_identity":
        print_header(subtitle="  Managed Identity Login")
        login_identity()

    elif aid == "logout":
        print_header(subtitle="  Logout")
        logout()

    elif aid == "az_find":
        print_header(subtitle="  az find (AI Search)")
        q = _ask("[bold cyan]What do you want to do?")
        if q:
            _show_raw(execute_az_command(["find", q], output_format="text"))

    elif aid == "az_interactive":
        print_header(subtitle="  Interactive Shell")
        console.print("[yellow]Launching Azure CLI interactive mode...[/yellow]")
        console.print("[yellow]Type 'exit' to return.[/yellow]\n")
        run_attached(["interactive"])

    elif aid == "az_rest_prompt":
        print_header(subtitle="  Custom REST API Call")
        _rest_call()

    elif aid == "az_feedback":
        run_attached(["feedback"])

    else:
        console.print(f"[red]Unknown action: {escape(str(aid))}[/red]")

    _pause()


def _rest_call():
    method = (_ask("[bold cyan]HTTP method (Enter = GET)") or "GET").upper()
    if method not in HTTP_METHODS:
        console.print(f"[red]Invalid method. Use one of: {', '.join(HTTP_METHODS)}[/red]")
        return
    url = _ask("[bold cyan]URL (full, or relative to ARM)")
    if not url:
        return
    if "://" not in url and not url.startswith("/"):
        url = "/" + url  # az only completes URLs that start with "/"
    body = _ask("[bold cyan]Request body (JSON or @file, optional)")
    if method not in ("GET", "HEAD", "OPTIONS") and not Confirm.ask(
        f"[bold yellow]Send {method} {escape(url)}?"
    ):
        return
    _show_raw(execute_az_command(["rest"], {"--method": method, "--url": url, "--body": body}))


def show_dynamic_group_menu(group_name):
    while True:
        print_header(subtitle=f"  az {group_name}")
        if not check_az_installed():
            console.print("[red]Azure CLI is not installed. Install it first via the main menu.[/red]")
            _pause()
            return
        with console.status("Reading Azure CLI help..."):
            detail = get_or_discover(group_name)
        if detail and detail.get("is_command"):
            # Entries such as `az rest` are commands, not groups.
            *parents, name = shlex.split(group_name)
            show_dynamic_command(" ".join(parents), {"name": name})
            return
        if not detail or not (detail["subgroups"] or detail["commands"]):
            result = execute_az_command(shlex.split(group_name) + ["--help"], output_format="text")
            if "error" in result:
                console.print(f"[red]{escape(result['error'])}[/red]")
                console.print("[dim]The group may need an extension or a different CLI version.[/dim]")
            else:
                console.print("[yellow]Could not parse structured help. Showing raw help:[/yellow]\n")
                console.print(result.get("data") or "(no output)", markup=False)
            _pause()
            return

        subgroups = detail["subgroups"]
        commands = detail["commands"]

        t = Table(show_header=True, header_style="bold yellow", box=box.ROUNDED)
        t.add_column("#", style="dim", width=3)
        t.add_column("Subgroup / Command", style="bold white")
        t.add_column("Description", style="dim")
        for i, sg in enumerate(subgroups, 1):
            t.add_row(str(i), f"[cyan]{escape(sg['name'])}/[/cyan]", escape(sg["description"]))
        for i, cmd in enumerate(commands, len(subgroups) + 1):
            t.add_row(str(i), escape(cmd["name"]), escape(cmd["description"]))
        t.add_row("", "")
        t.add_row("B", "Back to previous menu", "")
        console.print(t)
        console.print()
        console.print("[dim]Select a subgroup to explore further, or a command to execute.[/dim]\n")

        ch = _ask_option("yellow")
        if ch == "B":
            return
        i = _index(ch, len(subgroups) + len(commands))
        if i is None:
            _set_notice("[red]Invalid option[/red]")
        elif i < len(subgroups):
            show_dynamic_group_menu(subgroups[i]["full_command"])
        else:
            show_dynamic_command(group_name, commands[i - len(subgroups)])


def show_dynamic_command(group, cmd):
    parts = shlex.split(group) + [cmd["name"]]
    label = f"az {' '.join(parts)}"
    if cmd.get("params") is None:
        with console.status("Reading command parameters..."):
            cmd["params"] = discover_parameters(parts)
    params = cmd["params"]
    if params is None:
        # Running it without knowing its parameters would only mislead.
        console.print(f"[red]Could not read the parameters of '{escape(label)}'.[/red]")
        console.print(f"[dim]Check it with: {escape(label)} --help[/dim]")
        _pause()
        return
    description = cmd.get("description", "")

    while True:
        print_header(subtitle=f"  {label}")
        info = Table(box=box.SIMPLE, show_header=False)
        info.add_row("[bold]Command:[/bold]", f"[green]{escape(label)}[/green]")
        if description:
            info.add_row("[bold]Description:[/bold]", escape(description))
        console.print(info)
        console.print()

        if params:
            pt = Table(show_header=True, header_style="bold", box=box.SIMPLE)
            pt.add_column("Parameter", style="cyan")
            pt.add_column("Description", style="white")
            pt.add_column("Required", style="dim")
            for p in params:
                req = "[red]Yes[/red]" if p.get("required") else "[dim]No[/dim]"
                desc = escape(p.get("description", ""))
                if p.get("enums"):
                    desc += f" [dim]({escape(', '.join(p['enums']))})[/dim]"
                pt.add_row(escape(p.get("name", "")), desc, req)
            console.print(pt)
        else:
            console.print("[dim]This command has no parameters[/dim]")

        is_favorite = label in load_favorites()
        console.print()
        console.print("  1. Execute this command")
        console.print(f"  F. {'Remove from' if is_favorite else 'Add to'} favorites")
        console.print("  B. Back")
        console.print()

        ch = _ask_option()
        if ch == "B":
            return
        if ch == "F":
            added = toggle_favorite(label)
            _set_notice(f"[green]{'Added to' if added else 'Removed from'} favorites[/green]")
            continue
        if ch == "1":
            _run_dynamic(parts, params)
            _pause()
            return
        _set_notice("[red]Invalid option[/red]")


def _is_multi_value(description):
    return bool(re.search(r"space[- ](?:separated|delimited)", description, re.IGNORECASE))


def _ask_param(p, parts):
    """Value for one parameter: str, list, True (flag only) or None (skipped)."""
    name = p.get("name", "")
    desc = p.get("description", "") or name
    required = p.get("required", False)
    enums = p.get("enums")
    flag = name.split()[0] if name.strip() else ""

    if flag in KNOWN_FLAGS and not enums:
        return Confirm.ask(f"  {flag} ({escape(desc[:50])})", default=False) or None

    secret = is_secret_param(name, parts)
    if enums:
        console.print(f"  [dim]Options: {escape(', '.join(enums))}[/dim]")
    prompt = f"  {escape(name)}" if enums else f"  {escape(name)} ({escape(desc[:50])})"
    while True:
        value = _ask(prompt, password=secret)
        if not value:
            if not required:
                return None
            console.print("[red]Required parameter[/red]")
            continue
        if value == FLAG_ONLY and flag.startswith("-"):
            return True
        if not secret and _is_multi_value(desc):
            try:
                return split_values(value)
            except ValueError:
                console.print("[red]Unbalanced quotes[/red]")
                continue
        return value


def _run_dynamic(parts, params_def):
    console.print(f"\n[bold cyan]{escape('az ' + ' '.join(parts))}[/bold cyan]")
    if params_def:
        console.print("[dim]Enter values (leave empty for optional params).[/dim]")
        console.print(f"[dim]For options that take no value, type {FLAG_ONLY} to enable them.[/dim]\n")

    vals = {}
    for p in params_def:
        value = _ask_param(p, parts)
        if value is not None:
            vals[p["name"]] = value

    command = format_command(build_args(parts, vals), parts)
    console.print(f"\n[dim]{escape(command)}[/dim]")
    if not Confirm.ask("[bold yellow]Execute?"):
        return

    fmt = load_config().get("output_format")
    try:
        console.print()
        r = execute_az_command(
            parts, vals, output_format=fmt if fmt in OUTPUT_FORMATS else "json", capture=False
        )
    except KeyboardInterrupt:
        console.print("\n[yellow]Command cancelled by user.[/yellow]")
        return
    if "error" in r:
        console.print(f"[red]Error: {escape(r['error'])}[/red]")
    else:
        save_history(command)


def browse_all_services():
    print_header(subtitle="  Browse All az Services")
    with console.status("Discovering all groups..."):
        all_g = discover_all_groups()
    if not all_g:
        console.print("[red]Could not discover. Is Azure CLI installed?[/red]")
        _pause()
        return

    uncat = sorted(
        (g for g in all_g if g["name"] not in AZ_GROUP_CATEGORIES), key=lambda g: g["name"]
    )
    if not uncat:
        console.print("[green]All discovered services are categorized. Nothing uncategorized![/green]")
        _pause()
        return

    while True:
        print_header(subtitle="  Browse All az Services")
        t = Table(box=box.ROUNDED)
        t.add_column("#", style="dim", width=3)
        t.add_column("az Service", style="bold white")
        t.add_column("Description", style="dim")
        t.add_column("Status", style="dim")
        for i, g in enumerate(uncat, 1):
            name = g["name"]
            fname = GROUP_FRIENDLY_NAMES.get(name, name.replace("-", " ").title())
            t.add_row(str(i), f"{escape(fname)} [dim](az {escape(name)})[/dim]",
                      escape(g["description"]), g["status"])
        t.add_row("", "")
        t.add_row("B", "Back", "")
        console.print(t)
        console.print()

        ch = _ask_option()
        if ch == "B":
            return
        i = _index(ch, len(uncat))
        if i is None:
            _set_notice("[red]Invalid option[/red]")
        else:
            show_dynamic_group_menu(uncat[i]["name"])


def show_history_menu():
    while True:
        print_header(subtitle="  History & Favorites")
        hist = load_history()
        favs = load_favorites()

        if hist:
            console.print("\n[bold]Recent Commands:[/bold]")
            for item in hist[:10]:
                ts = format_timestamp(item.get("timestamp"), "%Y-%m-%d %H:%M")
                console.print(escape(f"  {ts}  {item['cmd']}"))
        if favs:
            console.print("\n[bold yellow]Favorites (type the number to open):[/bold yellow]")
            for i, f in enumerate(favs, 1):
                console.print(f"  {i}. {escape(f)}")
        if not hist and not favs:
            console.print("\n[dim]Nothing here yet.[/dim]")

        console.print("\n[dim]B. Back to Main Menu[/dim]")
        ch = _ask_option()
        if ch == "B":
            return
        i = _index(ch, len(favs))
        words = favs[i].split()[1:] if i is not None else []
        if words:
            show_dynamic_command(" ".join(words[:-1]), {"name": words[-1]})
        else:
            _set_notice("[red]Invalid option[/red]")


def _cell(value, limit):
    text = "" if value is None else str(value)
    return escape(text if len(text) <= limit else text[:limit - 3] + "...")


def _show_raw(result):
    if "error" in result:
        console.print(f"\n[red]Error:[/red] {escape(str(result['error']))}")
        return
    data = result.get("data")
    if data is None or (isinstance(data, str) and not data.strip()):
        console.print("[green]Done (no output).[/green]")
        return
    if isinstance(data, list):
        if not data:
            console.print("[yellow]No results.[/yellow]")
            return
        t = Table(box=box.ROUNDED)
        if all(isinstance(item, dict) for item in data):
            # Not every item has the same fields.
            keys = list(dict.fromkeys(k for item in data for k in item))[:10]
            for k in keys:
                t.add_column(escape(str(k)), style="cyan")
            for item in data[:50]:
                t.add_row(*[_cell(item.get(k), 60) for k in keys])
        else:
            t.add_column("Value", style="cyan")
            for item in data[:50]:
                t.add_row(_cell(item, 200))
        console.print(t)
        if len(data) > 50:
            console.print(f"[dim]... {len(data) - 50} more[/dim]")
    elif isinstance(data, dict):
        t = Table(box=box.SIMPLE, show_header=False)
        for k, v in data.items():
            t.add_row(f"[bold]{escape(str(k))}[/bold]", _cell(v, 100))
        console.print(t)
    else:
        console.print(str(data), markup=False)
    console.print(f"\n[dim]Exit code: {result.get('returncode', '?')}[/dim]")
