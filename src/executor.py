import json
import shlex
import subprocess

from rich.console import Console
from rich.markup import escape

from src.config import load_config, save_config
from src.utils import (
    az_environment, build_az_command, check_az_installed, format_command, get_az_cmd, run_az,
)

console = Console()

CAPTURE_TIMEOUT = 300


def _param_args(name, value):
    """Arguments for one parameter. `name` may list aliases ("--name -n").

    value: str, list of str (multi-value parameter) or True (flag without a value).
    """
    if value is None or value is False or value == "" or value == []:
        return []
    flag = name.split()[0]
    if value is True:
        return [flag]
    values = [str(v) for v in value] if isinstance(value, (list, tuple)) else [str(value)]
    if not flag.startswith("-"):  # positional argument
        return values
    if len(values) == 1 and values[0].startswith("-"):
        # Otherwise az would take a value such as "-abc" for another option.
        return [f"{flag}={values[0]}"]
    return [flag] + values


def build_args(command, params=None):
    """Arguments after `az`. Never modifies `command`."""
    args = shlex.split(command) if isinstance(command, str) else list(command)
    if args and args[0] in ("az", "az.cmd"):
        args = args[1:]
    params = params or {}
    # Positionals go first: after a multi-value option they would be swallowed by it.
    for positional in (True, False):
        for name, value in params.items():
            if name.strip() and (not name.startswith("-")) == positional:
                args.extend(_param_args(name, value))
    return args


def _has_output_option(args):
    return any(a in ("--output", "-o") or a.startswith("--output=") for a in args)


def execute_az_command(cmd_str, params=None, output_format="json", capture=True):
    """Run an az command. Returns {"data": ...} or {"error": ...}, plus "command".

    With capture=False az uses the terminal directly and there is no time limit,
    since creating some resources takes far longer than any sensible timeout.
    """
    if not check_az_installed():
        return {"error": "Azure CLI is not installed. Please install it first."}

    try:
        args = build_args(cmd_str, params)
    except ValueError as e:
        return {"error": f"Invalid command: {e}"}
    if not args:
        return {"error": "Empty command"}

    if output_format and output_format != "text" and not _has_output_option(args):
        args.extend(["--output", output_format])

    command = format_command(args)
    az_cmd = get_az_cmd()
    try:
        kwargs = {"env": az_environment(az_cmd)}
        if capture:
            # With captured output a prompt would be invisible: fail instead of hanging.
            kwargs.update(capture_output=True, text=True, errors="replace",
                          stdin=subprocess.DEVNULL, timeout=CAPTURE_TIMEOUT)
        result = subprocess.run(build_az_command(az_cmd, args), **kwargs)
    except subprocess.TimeoutExpired:
        return {"error": f"Command timed out after {CAPTURE_TIMEOUT} seconds", "command": command}
    except FileNotFoundError:
        return {"error": "Azure CLI (az) not found in PATH", "command": command}
    except (OSError, ValueError) as e:
        return {"error": str(e), "command": command}

    if result.returncode != 0:
        error = (result.stderr or "").strip() if capture else ""
        return {
            "error": error or f"Command failed with exit code {result.returncode}",
            "command": command,
            "returncode": result.returncode,
        }

    data = result.stdout if capture else None
    if data and output_format == "json":
        try:
            data = json.loads(data)
        except ValueError:
            pass  # table/tsv/plain text
    return {"data": data, "command": command, "returncode": 0}


def get_az_help(command_group):
    return execute_az_command(f"{command_group} --help", output_format="text")


def _store_subscription(value):
    config = load_config()
    if config.get("subscription") != value:
        config["subscription"] = value
        save_config(config)


def refresh_subscription():
    """Active subscription label, or None. Clears the stored one when logged out."""
    try:
        result = run_az(["account", "show", "--output", "json"], timeout=60)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    label = None
    if result.returncode == 0:
        try:
            acct = json.loads(result.stdout)
            label = f"{acct['name']} ({acct['id'][:8]}...)"
        except (ValueError, KeyError, TypeError):
            return None
    _store_subscription(label)
    return label


def run_attached(args):
    """Run az on the user's terminal. Returns its exit code, or None if it didn't finish."""
    try:
        return run_az(args, capture=False).returncode
    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled.[/yellow]")
    except FileNotFoundError:
        console.print("[red]Azure CLI (az) not found. Install it from the main menu.[/red]")
    except (OSError, ValueError) as e:
        console.print(f"[red]Could not run Azure CLI: {escape(str(e))}[/red]")
    return None


def _login(args, label):
    code = run_attached(["login"] + args)
    if code != 0:
        if code is not None:
            console.print(f"[red]{label} failed.[/red]")
        return False
    sub = refresh_subscription()
    console.print(f"[green]{label} successful! Subscription: {escape(sub or 'none')}[/green]")
    return True


def login_interactive():
    console.print("[cyan]Opening browser for Azure login...[/cyan]")
    return _login([], "Login")


def login_device_code():
    console.print("[cyan]Open the URL shown below and enter the code.[/cyan]")
    return _login(["--use-device-code"], "Login")


def login_sp(client_id, tenant_id, client_secret):
    if not (client_id and tenant_id and client_secret):
        console.print("[red]Client ID, tenant ID and client secret are all required.[/red]")
        return False
    console.print("[cyan]Logging in with service principal...[/cyan]")
    # "--password=" because generated secrets may start with "-".
    return _login(
        ["--service-principal", "--username", client_id, "--tenant", tenant_id,
         f"--password={client_secret}"],
        "Service principal login",
    )


def login_identity():
    console.print("[cyan]Logging in with managed identity...[/cyan]")
    return _login(["--identity"], "Managed identity login")


def logout():
    console.print("[yellow]Logging out...[/yellow]")
    code = run_attached(["logout"])
    if code != 0:
        if code is not None:
            console.print("[red]Logout failed.[/red]")
        return False
    # Other accounts may still be signed in, so ask az instead of assuming none.
    refresh_subscription()
    console.print("[green]Logged out successfully.[/green]")
    return True
