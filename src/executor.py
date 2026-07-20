import subprocess
import json
import shlex
import time
from rich.console import Console
from src.utils import check_az_installed, get_az_cmd
from src.config import load_config, save_config

console = Console()


def execute_az_command(cmd_str, params=None, output_format="json", capture=True):
    if not check_az_installed():
        return {"error": "Azure CLI is not installed. Please install it first."}

    az_cmd = get_az_cmd()
    parts = shlex.split(cmd_str) if isinstance(cmd_str, str) else cmd_str
    if parts[0] in ("az", "az.cmd"):
        parts[0] = az_cmd
    else:
        parts.insert(0, az_cmd)

    if params:
        for k, v in params.items():
            if v is not None and v != "":
                arg = k.split()[0]
                parts.extend([arg, v])

    if "--output" not in parts and "-o" not in parts:
        parts.extend(["--output", output_format])

    try:
        result = subprocess.run(
            parts,
            capture_output=capture,
            text=True,
            timeout=300,
        )
        output = result.stdout
        error = result.stderr.strip() if result.stderr else None

        if result.returncode != 0:
            return {
                "error": error or f"Command failed with exit code {result.returncode}",
                "command": " ".join(parts),
                "returncode": result.returncode,
            }

        if output_format == "json" and output:
            try:
                parsed = json.loads(output)
                return {"data": parsed, "command": " ".join(parts), "returncode": 0}
            except json.JSONDecodeError:
                pass

        return {"data": output, "command": " ".join(parts), "returncode": 0}

    except subprocess.TimeoutExpired:
        return {"error": "Command timed out after 300 seconds", "command": " ".join(parts)}
    except FileNotFoundError:
        return {"error": "Azure CLI (az) not found in PATH", "command": " ".join(parts)}
    except Exception as e:
        return {"error": str(e), "command": " ".join(parts)}


def get_az_help(command_group):
    return execute_az_command(f"az {command_group} --help", output_format="text")


def refresh_subscription():
    try:
        az_cmd = get_az_cmd()
        result = subprocess.run(
            [az_cmd, "account", "show", "--query", "{name:name, id:id}", "--output", "json"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            acct = json.loads(result.stdout)
            config = load_config()
            config["subscription"] = f"{acct['name']} ({acct['id'][:8]}...)"
            save_config(config)
            return config["subscription"]
    except Exception:
        pass
    return None


def login_interactive():
    console.print("[cyan]Opening browser for Azure login...[/cyan]")
    try:
        result = subprocess.run([get_az_cmd(), "login"], capture_output=False)
        if result.returncode == 0:
            sub = refresh_subscription()
            console.print(f"[green]Login successful! Subscription: {sub}[/green]")
            return True
        console.print("[red]Login failed.[/red]")
        return False
    except Exception as e:
        console.print(f"[red]Login error: {e}[/red]")
        return False


def login_device_code():
    console.print("[cyan]Device code login requires you to visit https://microsoft.com/devicelogin[/cyan]")
    console.print("[yellow]Opening the URL and showing the code...[/yellow]")
    try:
        result = subprocess.run([get_az_cmd(), "login", "--use-device-code"], capture_output=False)
        if result.returncode == 0:
            sub = refresh_subscription()
            console.print(f"[green]Login successful! Subscription: {sub}[/green]")
            return True
        console.print("[red]Login failed.[/red]")
        return False
    except Exception as e:
        console.print(f"[red]Login error: {e}[/red]")
        return False


def login_sp(client_id, tenant_id, client_secret):
    console.print("[cyan]Logging in with service principal...[/cyan]")
    try:
        result = subprocess.run([
            get_az_cmd(), "login", "--service-principal",
            "-u", client_id,
            "-t", tenant_id,
            "-p", client_secret
        ], capture_output=False)
        if result.returncode == 0:
            sub = refresh_subscription()
            console.print(f"[green]Service principal login successful! Subscription: {sub}[/green]")
            return True
        console.print("[red]Service principal login failed.[/red]")
        return False
    except Exception as e:
        console.print(f"[red]Login error: {e}[/red]")
        return False


def login_identity():
    console.print("[cyan]Logging in with managed identity...[/cyan]")
    try:
        result = subprocess.run([get_az_cmd(), "login", "--identity"], capture_output=False)
        if result.returncode == 0:
            sub = refresh_subscription()
            console.print(f"[green]Managed identity login successful! Subscription: {sub}[/green]")
            return True
        console.print("[red]Managed identity login failed.[/red]")
        return False
    except Exception as e:
        console.print(f"[red]Login error: {e}[/red]")
        return False


def logout():
    console.print("[yellow]Logging out...[/yellow]")
    try:
        subprocess.run([get_az_cmd(), "logout"], capture_output=False)
        config = load_config()
        config["subscription"] = None
        save_config(config)
        console.print("[green]Logged out successfully.[/green]")
        return True
    except Exception as e:
        console.print(f"[red]Logout error: {e}[/red]")
        return False
