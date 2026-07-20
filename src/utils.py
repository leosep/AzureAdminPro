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


def check_az_installed():
    try:
        result = subprocess.run(
            ["az", "version", "--output", "json"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            data = __import__("json").loads(result.stdout)
            return data.get("azure-cli", "unknown")
        return None
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def clear_screen():
    if detect_os() == "windows":
        subprocess.run("cls", shell=True)
    else:
        subprocess.run("clear", shell=True)


def format_timestamp(ts):
    return datetime.fromisoformat(ts).strftime("%Y-%m-%d %H:%M:%S")
