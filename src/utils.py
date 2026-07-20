import sys
import platform
import subprocess
from datetime import datetime


def detect_os():
    system = platform.system().lower()
    if system == "windows":
        return "windows"
    elif system == "linux":
        return "linux"
    elif system == "darwin":
        return "macos"
    return system


def get_distro():
    if detect_os() != "linux":
        return None
    try:
        import distro
        return distro.id()
    except ImportError:
        try:
            with open("/etc/os-release") as f:
                for line in f:
                    if line.startswith("ID="):
                        return line.strip().split("=")[1].strip('"')
        except FileNotFoundError:
            pass
    return "linux"


_AZ_EXE = None

def check_az_installed():
    candidates = ["az.cmd", "az"] if detect_os() == "windows" else ["az"]
    for cmd in candidates:
        try:
            result = subprocess.run(
                [cmd, "version", "--output", "json"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0 and result.stdout.strip():
                import json as _json
                data = _json.loads(result.stdout)
                ver = data.get("azure-cli")
                if ver:
                    return ver
        except Exception:
            continue
    return None

def get_az_cmd():
    global _AZ_EXE
    if _AZ_EXE:
        return _AZ_EXE
    candidates = ["az.cmd", "az"] if detect_os() == "windows" else ["az"]
    for cmd in candidates:
        try:
            subprocess.run([cmd, "--version"], capture_output=True, text=True, timeout=5)
            _AZ_EXE = cmd
            return cmd
        except Exception:
            continue
    _AZ_EXE = "az"
    return "az"


def clear_screen():
    if detect_os() == "windows":
        subprocess.run("cls", shell=True)
    else:
        subprocess.run("clear", shell=True)


def format_timestamp(ts):
    return datetime.fromisoformat(ts).strftime("%Y-%m-%d %H:%M:%S")
