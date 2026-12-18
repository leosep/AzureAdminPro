#!/usr/bin/env python3
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich.console import Console
from rich.panel import Panel
from rich.markup import escape
from rich.prompt import Prompt
from rich.box import DOUBLE_EDGE

from src.menu import show_main_menu
from src.utils import check_az_installed
from src.installer import install_az
from src.executor import refresh_subscription

console = Console()


def check_prerequisites():
    az_ver = check_az_installed()
    if not az_ver:
        console.print(Panel(
            "[yellow]Azure CLI is not installed or not found in PATH.[/yellow]\n\n"
            "Azure Admin Pro needs Azure CLI to manage Azure resources.\n"
            "Select an option below:",
            title="Azure CLI Not Found",
            box=DOUBLE_EDGE,
            border_style="yellow"
        ))
        console.print("  1. [bold green]Install Azure CLI now[/bold green] (recommended)")
        console.print("  2. Continue anyway (some features will be limited)")
        console.print("  Q. Quit")
        choice = (Prompt.ask("[bold cyan]Option", default=None) or "").strip().upper()

        if choice == "1":
            success = install_az()
            if success:
                ver = check_az_installed(refresh=True)
                if ver:
                    console.print(f"[green]Azure CLI v{escape(ver)} installed successfully![/green]")
                else:
                    console.print("[yellow]Installation completed but verification failed. Please check PATH.[/yellow]")
            else:
                console.print("[red]Installation failed. You can try again later.[/red]")
        elif choice == "Q":
            console.print("[yellow]Goodbye![/yellow]")
            sys.exit(0)
        else:
            console.print("[dim]Continuing without Azure CLI...[/dim]")

        if not check_az_installed():
            return False
    else:
        console.print(f"[dim]Azure CLI v{escape(az_ver)} detected[/dim]")

    sub = refresh_subscription()
    if sub:
        console.print(f"[green]Active subscription: {escape(sub)}[/green]")
    else:
        console.print("[yellow]Not logged in. Select 'Authentication & Account' > 'Login to Azure' from the menu.[/yellow]")

    return True


def main():
    console.print(Panel.fit(
        "[bold cyan]  Azure Admin Pro v1.0.0  [/bold cyan]\n"
        "[dim]Complete Azure Resource Management[/dim]\n"
        "[dim]Every az command at your fingertips[/dim]",
        box=DOUBLE_EDGE,
        border_style="cyan"
    ))
    console.print()

    try:
        check_prerequisites()
        show_main_menu()
    except (KeyboardInterrupt, EOFError):  # Ctrl+C, or Ctrl+Z / closed input
        console.print("\n[yellow]Interrupted. Goodbye![/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Unexpected error: {escape(str(e))}[/red]")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
