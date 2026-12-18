import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime

# Starting az can take well over 10s on a cold disk or behind an antivirus.
AZ_PROBE_TIMEOUT = 60


def detect_os():
    system = platform.system().lower()
    if system == "darwin":
        return "macos"
    return system


def read_os_release():
    data = {}
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for line in f:
                key, sep, value = line.strip().partition("=")
                if sep:
                    data[key] = value.strip("\"'")
    except OSError:
        pass
    return data


def get_distro():
    if detect_os() != "linux":
        return None
    return read_os_release().get("ID", "").lower() or "linux"


_AZ_EXE = None
_AZ_VERSION = None


def reset_az_cache():
    """Forget the detected Azure CLI (call after installing or upgrading it)."""
    global _AZ_EXE, _AZ_VERSION
    _AZ_EXE = None
    _AZ_VERSION = None


def _known_az_locations():
    """Default install paths: a fresh install is not in this process's PATH yet."""
    system = detect_os()
    if system == "windows":
        roots = [os.environ.get(v) for v in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")]
        return [
            os.path.join(r, "Microsoft SDKs", "Azure", "CLI2", "wbin", "az.cmd")
            for r in roots if r
        ]
    if system == "macos":
        return ["/opt/homebrew/bin/az", "/usr/local/bin/az"]
    return ["/usr/bin/az", "/usr/local/bin/az"]


def find_az():
    """Full path of the Azure CLI launcher, or None."""
    names = ["az.cmd", "az.exe", "az.bat"] if detect_os() == "windows" else ["az"]
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    for path in _known_az_locations():
        if os.path.isfile(path):
            return path
    return None


def get_az_cmd():
    global _AZ_EXE
    if not _AZ_EXE:
        # A miss is not cached, so az is picked up as soon as it is installed.
        _AZ_EXE = find_az()
    return _AZ_EXE or "az"


def _is_batch(path):
    return path.lower().endswith((".cmd", ".bat"))


def _read_launcher(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _python_for_launcher(az_cmd, script):
    """Interpreter behind az.cmd/az.bat, when it is where Microsoft/pip put it."""
    if "azure.cli" not in script:
        return None
    folder = os.path.dirname(os.path.abspath(az_cmd))
    for candidate in (os.path.join(folder, "..", "python.exe"), os.path.join(folder, "python.exe")):
        if os.path.isfile(candidate):
            return os.path.normpath(candidate)
    return None


def build_az_command(az_cmd, args):
    """Build the first argument for subprocess.run.

    On Windows az is a batch file, so cmd.exe would interpret characters such as
    & | > % inside the arguments (breaking URLs and queries, or running something
    else entirely). Call its Python directly, or quote everything if we can't.
    """
    args = [str(a) for a in args]
    if not _is_batch(az_cmd):
        return [az_cmd] + args

    script = _read_launcher(az_cmd)
    python = _python_for_launcher(az_cmd, script)
    if python:
        flags = ["-IBm"] if "-IBm" in script else ["-m"]
        return [python] + flags + ["azure.cli"] + args

    quoted = []
    for a in args:
        if re.search(r'["%\r\n]', a):
            raise ValueError(
                'This Azure CLI installation cannot safely receive values containing ", % '
                "or line breaks. Put the value in a file and pass @file instead."
            )
        trailing = len(a) - len(a.rstrip("\\"))
        quoted.append(f'"{a}{chr(92) * trailing}"')
    return " ".join([f'"{az_cmd}"'] + quoted)


def az_environment(az_cmd):
    """Environment for az; keeps the installer hint that `az upgrade` relies on."""
    env = os.environ.copy()
    if _is_batch(az_cmd):
        m = re.search(r"AZ_INSTALLER=(\w+)", _read_launcher(az_cmd))
        if m:
            env["AZ_INSTALLER"] = m.group(1)
    return env


def run_az(args, capture=True, timeout=None, az_cmd=None):
    """Run az and return the CompletedProcess. The single place az is launched from."""
    az_cmd = az_cmd or get_az_cmd()
    kwargs = {"timeout": timeout, "env": az_environment(az_cmd)}
    if capture:
        # With captured output a prompt would be invisible, so make az fail instead of hang.
        kwargs.update(capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL)
    return subprocess.run(build_az_command(az_cmd, args), **kwargs)


def check_az_installed(refresh=False):
    """Azure CLI version, or None. A successful result is cached for the session."""
    global _AZ_VERSION
    if refresh:
        reset_az_cache()
    if _AZ_VERSION:
        return _AZ_VERSION
    try:
        result = run_az(["version", "--output", "json"], timeout=AZ_PROBE_TIMEOUT)
        if result.returncode == 0:
            _AZ_VERSION = json.loads(result.stdout).get("azure-cli")
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return None
    return _AZ_VERSION


def split_values(text):
    """Split on spaces honouring quotes, but keep backslashes (Windows paths)."""
    lexer = shlex.shlex(text, posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    lexer.escape = ""
    return list(lexer)


_SECRET_PARAM = re.compile(
    r"(password|passwd|pwd|secret|secrets|token|credential|credentials|connection-string"
    r"|account-key|access-key|shared-key|primary-key|secondary-key|api-key|storage-key"
    r"|private-key|protected-settings|secure-environment-variables)$"
)

# Often carry secrets: hidden from stored/displayed commands, but typed in the clear.
_SENSITIVE_PARAM = re.compile(r"(settings|env-vars|environment-variables)$")


def is_secret_param(name, command=()):
    """True if this parameter's value must not be displayed or stored."""
    name = name.split()[0].lstrip("-").lower() if name.strip() else ""
    if _SECRET_PARAM.search(name):
        return True
    return list(command)[:2] == ["keyvault", "secret"] and name == "value"


def format_command(args, command=None):
    """Printable `az ...` line with secret values replaced by ***."""
    args = [str(a) for a in args]
    command = args if command is None else command
    out, hide = ["az"], False
    for a in args:
        if a.startswith("--"):
            name, sep, _ = a.partition("=")
            secret = is_secret_param(name, command) or bool(_SENSITIVE_PARAM.search(name))
            hide = secret and not sep
            out.append(f"{name}=***" if secret and sep else _quote(a))
        elif hide:
            if out[-1] != "***":
                out.append("***")
        else:
            out.append(_quote(a))
    return " ".join(out)


def _quote(a):
    if a and not re.search(r"\s", a):
        return a
    return "'" + a + "'" if '"' in a else '"' + a + '"'


def clear_screen():
    if not sys.stdout.isatty():
        return
    subprocess.run("cls" if detect_os() == "windows" else "clear", shell=True)


def format_timestamp(ts, fmt="%Y-%m-%d %H:%M:%S"):
    try:
        return datetime.fromisoformat(ts).strftime(fmt)
    except (TypeError, ValueError):
        return "?"
