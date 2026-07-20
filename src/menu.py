import sys
import shlex
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich import box
from datetime import datetime

from src.commands import CATEGORY_DEFINITIONS, CATEGORY_ORDER, GROUP_FRIENDLY_NAMES
from src.discoverer import get_or_discover, discover_parameters, discover_all_groups
from src.executor import execute_az_command
from src.config import load_config, load_history, save_history, load_favorites, toggle_favorite
from src.utils import check_az_installed, get_az_cmd, clear_screen

console = Console()


def print_header(subtitle=None):
    clear_screen()
    azv = check_az_installed()
    h = "[bold cyan]  Azure Admin Pro v1.0.0  [/bold cyan]"
    if azv:
        h += f"\n[dim]az CLI: v{azv}[/dim]"
    cfg = load_config()
    sub = cfg.get("subscription", "Not set")
    h += f"\n[dim]Subscription: {sub}[/dim]"
    if subtitle:
        h += f"\n[bold yellow]{subtitle}[/bold yellow]"
    console.print(Panel(h, box=box.DOUBLE_EDGE, border_style="cyan"))


def show_main_menu():
    while True:
        print_header()
        t = Table(show_header=True, header_style="bold cyan", box=box.ROUNDED)
        t.add_column("#", style="dim", width=3)
        t.add_column("Category", style="bold white")
        t.add_column("Description", style="dim")
        for i, c in enumerate(CATEGORY_ORDER, 1):
            d = CATEGORY_DEFINITIONS.get(c, {}).get("description", "")
            t.add_row(str(i), c, d)
        t.add_row("", "")
        t.add_row("A", "Browse All az Services (Uncategorized)", "Discover every Azure CLI group")
        t.add_row("H", "History & Favorites", "Recent commands and favorites")
        t.add_row("Q", "Quit", "Exit")
        console.print(t)
        console.print()
        ch = (Prompt.ask("[bold cyan]Option", default=None) or "").strip().upper()
        if ch == "Q":
            console.print("[yellow]Goodbye![/yellow]")
            sys.exit(0)
        if ch == "H":
            show_history_menu()
            continue
        if ch == "A":
            browse_all_services()
            continue
        if ch.isdigit():
            i = int(ch) - 1
            if 0 <= i < len(CATEGORY_ORDER):
                show_category_menu(CATEGORY_ORDER[i])
                continue
        console.print("[red]Invalid option[/red]")


def show_category_menu(cat_name):
    cat = CATEGORY_DEFINITIONS.get(cat_name, {})
    specials = cat.get("special_actions", [])
    groups = cat.get("groups", [])

    while True:
        print_header(subtitle=f"  {cat_name}")

        has_specials = len(specials) > 0
        has_groups = len(groups) > 0

        t = Table(show_header=True, header_style="bold yellow", box=box.ROUNDED)
        t.add_column("#", style="dim", width=3)
        t.add_column("Action / Service", style="bold white")
        t.add_column("Description", style="dim")

        idx = 1
        for s in specials:
            t.add_row(str(idx), f"[cyan]> {s['name']}[/cyan]", s.get("description", ""))
            idx += 1

        if has_specials and has_groups:
            t.add_row("--", "[dim]--- az service groups ---[/dim]", "")

        for g in groups:
            fname = GROUP_FRIENDLY_NAMES.get(g, g.replace("-", " ").title())
            t.add_row(str(idx), f"[green]{fname}[/green] [dim](az {g})[/dim]", "")
            idx += 1

        t.add_row("", "")
        t.add_row("B", "Back to Main Menu", "")
        console.print(t)
        console.print()

        if has_specials > 0:
            console.print("[dim]> Items are quick actions. 'az' items are service groups you can explore.[/dim]\n")

        ch = (Prompt.ask("[bold yellow]Option", default=None) or "").strip().upper()

        if ch == "B":
            return
        if ch.isdigit():
            i = int(ch) - 1
            total = len(specials) + len(groups)
            if 0 <= i < total:
                if i < len(specials):
                    handle_special_action(specials[i])
                else:
                    grp = groups[i - len(specials)]
                    show_dynamic_group_menu(grp)
                continue
        console.print("[red]Invalid option[/red]")


def handle_special_action(action):
    aid = action["id"]
    if aid == "install_cli":
        from src.installer import install_az
        print_header(subtitle="  Install Azure CLI")
        console.print("[yellow]Starting Azure CLI installation...[/yellow]\n")
        ok = install_az()
        if ok:
            ver = check_az_installed()
            console.print(f"[green]Azure CLI v{ver} installed![/green]" if ver else "[green]Installation complete![/green]")
        else:
            console.print("[red]Installation failed or cancelled.[/red]")
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "az_version":
        print_header(subtitle="  Azure CLI Version")
        r = execute_az_command("version")
        _show_raw(r)
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "az_upgrade":
        print_header(subtitle="  Upgrade Azure CLI")
        console.print("[yellow]Upgrading Azure CLI...[/yellow]")
        r = execute_az_command("upgrade", capture=False)
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "extension_list":
        print_header(subtitle="  Installed Extensions")
        r = execute_az_command("extension list")
        _show_raw(r)
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "extension_add":
        print_header(subtitle="  Install Extension")
        name = Prompt.ask("[bold cyan]Extension name", default=None)
        if name:
            r = execute_az_command(f"extension add --name {name}")
            _show_raw(r)
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "extension_list_available":
        print_header(subtitle="  Available Extensions")
        r = execute_az_command("extension list-available --output table")
        _show_raw(r)
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "login_interactive":
        from src.executor import login_interactive
        print_header(subtitle="  Login to Azure")
        login_interactive()
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "login_device_code":
        from src.executor import login_device_code
        print_header(subtitle="  Login (Device Code)")
        login_device_code()
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "login_sp":
        from src.executor import login_sp
        print_header(subtitle="  Service Principal Login")
        cid = Prompt.ask("  Client ID / App ID")
        tid = Prompt.ask("  Tenant ID")
        secret = Prompt.ask("  Client secret", password=True)
        console.print()
        if Confirm.ask("[bold yellow]Proceed?"):
            login_sp(cid, tid, secret)
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "login_identity":
        from src.executor import login_identity
        print_header(subtitle="  Managed Identity Login")
        login_identity()
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "logout":
        from src.executor import logout
        print_header(subtitle="  Logout")
        logout()
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "az_find":
        print_header(subtitle="  az find (AI Search)")
        q = Prompt.ask("[bold cyan]What do you want to do?", default=None)
        if q:
            r = execute_az_command(f"find {q}")
            _show_raw(r)
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "az_interactive":
        print_header(subtitle="  Interactive Shell")
        console.print("[yellow]Launching Azure CLI interactive mode...[/yellow]")
        console.print("[yellow]Type 'exit' to return.[/yellow]\n")
        import subprocess
        subprocess.run([get_az_cmd(), "interactive"])
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "az_rest_prompt":
        print_header(subtitle="  Custom REST API Call")
        method = Prompt.ask("[bold cyan]HTTP method", default="GET")
        url = Prompt.ask("[bold cyan]URL (relative to ARM)", default=None)
        body = Prompt.ask("[bold cyan]Request body (JSON, optional)", default=None)
        if url:
            cmd = f"rest --method {method} --url {url}"
            if body:
                cmd += f" --body '{body}'"
            r = execute_az_command(cmd)
            _show_raw(r)
        Prompt.ask("[dim]Press Enter", default=None)
        return

    if aid == "az_feedback":
        import subprocess
        subprocess.run([get_az_cmd(), "feedback"])
        Prompt.ask("[dim]Press Enter", default=None)
        return

    console.print(f"[red]Unknown action: {aid}[/red]")
    Prompt.ask("[dim]Press Enter", default=None)


def show_dynamic_group_menu(group_name):
    while True:
        print_header(subtitle=f"  az {group_name}")
        detail = get_or_discover(group_name)
        if not detail or (not detail.get("subgroups") and not detail.get("commands")):
            from src.executor import execute_az_command
            from src.utils import check_az_installed
            if not check_az_installed():
                console.print("[red]Azure CLI is not installed. Install it first via the main menu.[/red]")
                Prompt.ask("[dim]Press Enter", default=None)
                return
            console.print("[yellow]Could not parse structured help. Showing raw help:[/yellow]\n")
            result = execute_az_command(f"{group_name} --help", output_format="text")
            if "error" in result:
                console.print(f"[red]{result['error']}[/red]")
            else:
                console.print(result.get("data", "(no output)"))
            Prompt.ask("[dim]Press Enter", default=None)
            return

        subgroups = detail.get("subgroups", [])
        commands = detail.get("commands", [])

        t = Table(show_header=True, header_style="bold yellow", box=box.ROUNDED)
        t.add_column("#", style="dim", width=3)
        t.add_column("Subgroup / Command", style="bold white")
        t.add_column("Description", style="dim")

        idx = 1
        for sg in subgroups:
            t.add_row(str(idx), f"[cyan]{sg['name']}/[/cyan]", sg.get("description", ""))
            idx += 1
        for cmd in commands:
            t.add_row(str(idx), cmd["name"], cmd.get("description", ""))
            idx += 1

        t.add_row("", "")
        t.add_row("B", "Back to previous menu", "")
        console.print(t)
        console.print()
        console.print("[dim]Select a subgroup to explore further, or a command to execute.[/dim]\n")

        ch = (Prompt.ask("[bold yellow]Option", default=None) or "").strip().upper()
        if ch == "B":
            return
        if ch.isdigit():
            i = int(ch) - 1
            total = len(subgroups) + len(commands)
            if 0 <= i < total:
                if i < len(subgroups):
                    sg = subgroups[i]
                    show_dynamic_group_menu(sg.get("full_command", f"{group_name} {sg['name']}"))
                else:
                    cmd = commands[i - len(subgroups)]
                    show_dynamic_command(group_name, cmd)
                continue
        console.print("[red]Invalid option[/red]")


def show_dynamic_command(group, cmd):
    cmd_name = cmd["name"]
    parts = shlex.split(group) + [cmd_name]
    params = cmd.get("params", [])
    if not params:
        params = discover_parameters(parts) or []
        cmd["params"] = params
    description = cmd.get("description", "")

    while True:
        print_header(subtitle=f"  az {group} {cmd_name}")
        info = Table(box=box.SIMPLE, show_header=False)
        info.add_row("[bold]Command:[/bold]", f"[green]az {group} {cmd_name}[/green]")
        info.add_row("[bold]Description:[/bold]", description or "(no description)")
        console.print(info)
        console.print()

        if params:
            pt = Table(show_header=True, header_style="bold", box=box.SIMPLE)
            pt.add_column("Parameter", style="cyan")
            pt.add_column("Description", style="white")
            pt.add_column("Required", style="dim")
            for p in params:
                req = "[red]Yes[/red]" if p.get("required") else "[dim]No[/dim]"
                desc = p.get("description", "")
                if p.get("enums"):
                    desc += f" [dim]({', '.join(p['enums'])})[/dim]"
                pt.add_row(p.get("name", ""), desc, req)
            console.print(pt)
        else:
            console.print("[dim]No parameters required[/dim]")

        console.print()
        console.print("  1. Execute this command")
        console.print("  B. Back")
        console.print()

        ch = (Prompt.ask("[bold cyan]Option", default=None) or "").strip().upper()
        if ch == "B":
            return
        if ch == "1":
            _run_dynamic(parts, params)
            Prompt.ask("[dim]Press Enter", default=None)
            return
        console.print("[red]Invalid option[/red]")


def _run_dynamic(parts, params_def):
    vals = {}
    console.print(f"\n[bold cyan]az {' '.join(parts)}[/bold cyan]")
    console.print("[dim]Enter values (leave empty for optional params):[/dim]\n")

    for p in params_def:
        pname = p.get("name", "")
        desc = p.get("description", pname)
        req = p.get("required", False)
        enums = p.get("enums")
        while True:
            if enums:
                console.print(f"  [dim]Options: {', '.join(enums)}[/dim]")
                v = Prompt.ask(f"  {pname}", default=None)
            else:
                v = Prompt.ask(f"  {pname} ({desc[:50]})", default=None)
            if v and v.strip():
                vals[pname] = v.strip()
                break
            if not req:
                break
            console.print("[red]Required parameter[/red]")

    console.print()
    if not Confirm.ask("[bold yellow]Execute?"):
        return

    try:
        console.print()
        r = execute_az_command(parts, vals, capture=False)
        if "error" in r:
            console.print(f"[red]Error: {r['error']}[/red]")
        else:
            save_history(f"az {' '.join(parts)}")
    except KeyboardInterrupt:
        console.print("\n[yellow]Command cancelled by user.[/yellow]")


def browse_all_services():
    print_header(subtitle="  Browse All az Services")
    console.print("[yellow]Discovering all groups...[/yellow]\n")
    all_g = discover_all_groups()
    if not all_g:
        console.print("[red]Could not discover. Is Azure CLI installed?[/red]")
        Prompt.ask("[dim]Press Enter", default=None)
        return

    from src.commands import AZ_GROUP_CATEGORIES, GROUP_FRIENDLY_NAMES
    uncat = [g for g in all_g if g["name"] not in AZ_GROUP_CATEGORIES]
    uncat.sort(key=lambda x: x["name"])

    if not uncat:
        console.print("[green]All discovered services are categorized. Nothing uncategorized![/green]")
        Prompt.ask("[dim]Press Enter", default=None)
        return

    t = Table(box=box.ROUNDED)
    t.add_column("#", style="dim", width=3)
    t.add_column("az Service", style="bold white")
    t.add_column("Description", style="dim")
    t.add_column("Status", style="dim")
    for i, g in enumerate(uncat, 1):
        fname = GROUP_FRIENDLY_NAMES.get(g["name"], g["name"].replace("-", " ").title())
        t.add_row(str(i), f"{fname} [dim](az {g['name']})[/dim]", g.get("description", ""), g.get("status", ""))
    t.add_row("", "")
    t.add_row("B", "Back", "")
    console.print(t)
    console.print()

    ch = (Prompt.ask("[bold cyan]Option", default=None) or "").strip().upper()
    if ch.isdigit():
        i = int(ch) - 1
        if 0 <= i < len(uncat):
            show_dynamic_group_menu(uncat[i]["name"])


def show_history_menu():
    while True:
        print_header(subtitle="  History & Favorites")
        hist = load_history()
        favs = load_favorites()

        if hist:
            console.print("\n[bold]Recent Commands:[/bold]")
            for i, item in enumerate(hist[:10], 1):
                ts = datetime.fromisoformat(item['timestamp']).strftime("%H:%M")
                console.print(f"  {i}. [{ts}] {item['cmd']}")

        if favs:
            console.print(f"\n[bold yellow]Favorites:[/bold]")
            for i, f in enumerate(favs, 1):
                console.print(f"  {i}. {f}")

        console.print("\n[dim]B. Back to Main Menu[/dim]")
        ch = (Prompt.ask("[bold cyan]Option", default=None) or "").strip().upper()
        if ch == "B":
            return
        console.print("[red]Invalid option[/red]")


def _show_raw(result):
    if "error" in result:
        console.print(f"\n[red]Error:[/red] {result['error']}")
        return
    data = result.get("data")
    if data is None:
        console.print("[yellow]Done (no output).[/yellow]")
        return
    if isinstance(data, list):
        if not data:
            console.print("[yellow]No results.[/yellow]")
            return
        t = Table(box=box.ROUNDED)
        keys = list(data[0].keys()) if data else []
        for k in keys[:10]:
            t.add_column(str(k), style="cyan", no_wrap=False)
        for item in data[:50]:
            row = [str(item.get(k, ""))[:60] for k in keys[:10]]
            t.add_row(*row)
        if len(data) > 50:
            t.add_row(f"... {len(data) - 50} more")
        console.print(t)
    elif isinstance(data, dict):
        t = Table(box=box.SIMPLE, show_header=False)
        for k, v in data.items():
            t.add_row(f"[bold]{k}[/bold]", str(v)[:100])
        console.print(t)
    else:
        console.print(str(data))
    console.print(f"\n[dim]Exit code: {result.get('returncode', '?')}[/dim]")
