import subprocess
import sys
import os
from src.utils import detect_os, get_distro, check_az_installed


def install_az():
    os_name = detect_os()
    print(f"[azureadmin] Detected OS: {os_name}")
    print("[azureadmin] Starting Azure CLI installation...\n")

    if os_name == "windows":
        return _install_windows()
    elif os_name == "linux":
        return _install_linux()
    elif os_name == "macos":
        return _install_macos()
    else:
        print(f"[ERROR] Unsupported OS: {os_name}")
        return False


def _install_windows():
    methods = [
        ("WinGet (recommended)", _install_winget),
        ("MSI Installer", _install_msi),
        ("PowerShell MSI", _install_ps_msi),
    ]
    for i, (name, fn) in enumerate(methods, 1):
        print(f"  [{i}] {name}")
    print("  [0] Cancel")
    try:
        choice = int(input("\nSelect installation method: ").strip())
        if choice == 0:
            return False
        if 1 <= choice <= len(methods):
            return methods[choice - 1][1]()
    except (ValueError, IndexError):
        print("Invalid choice.")
    return False


def _install_winget():
    print("Installing Azure CLI via WinGet...")
    result = subprocess.run(
        ["winget", "install", "--exact", "--id", "Microsoft.AzureCLI", "--accept-source-agreements"],
        capture_output=False
    )
    if result.returncode == 0:
        print("\nAzure CLI installed successfully!")
        return True
    print("WinGet installation failed. Try another method.")
    return False


def _install_msi():
    print("Downloading Azure CLI MSI installer...")
    url = "https://aka.ms/installazurecliwindowsx64"
    msi_path = os.path.expandvars(r"C:\Users\%USERNAME%\Downloads\AzureCLI.msi")
    try:
        import urllib.request
        urllib.request.urlretrieve(url, msi_path)
        print(f"Downloaded to {msi_path}")
        print("Run the MSI file to complete installation.")
        subprocess.run(["msiexec", "/i", msi_path, "/quiet"], check=True)
        print("\nAzure CLI installed successfully!")
        return True
    except Exception as e:
        print(f"MSI installation failed: {e}")
        return False


def _install_ps_msi():
    print("Installing Azure CLI via PowerShell...")
    ps_cmd = (
        "$ProgressPreference='SilentlyContinue'; "
        "Invoke-WebRequest -Uri 'https://aka.ms/installazurecliwindowsx64' "
        "-OutFile '$env:TEMP\\AzureCLI.msi'; "
        "Start-Process msiexec.exe -Wait -ArgumentList '/I $env:TEMP\\AzureCLI.msi /quiet'; "
        "Remove-Item '$env:TEMP\\AzureCLI.msi'"
    )
    result = subprocess.run(["powershell", "-Command", ps_cmd], capture_output=False)
    if result.returncode == 0:
        print("\nAzure CLI installed successfully!")
        return True
    print("PowerShell installation failed.")
    return False


def _install_linux():
    distro = get_distro()
    if distro in ("ubuntu", "debian", "linuxmint"):
        return _install_apt()
    elif distro in ("rhel", "centos", "fedora", "rocky", "almalinux"):
        return _install_dnf()
    elif distro in ("opensuse", "suse", "sles"):
        return _install_zypper()
    elif distro in ("mariner", "azurelinux"):
        return _install_tdnf()
    else:
        print(f"No specific installer for distro '{distro}'. Trying apt...")
        return _install_apt()


def _install_apt():
    print("Installing Azure CLI via apt (Debian/Ubuntu)...")
    cmds = [
        "sudo apt-get update",
        "sudo apt-get install -y apt-transport-https ca-certificates curl gnupg lsb-release",
        "curl -sL https://packages.microsoft.com/keys/microsoft.asc | "
        "gpg --dearmor | sudo tee /etc/apt/keyrings/microsoft.gpg > /dev/null",
        'echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/microsoft.gpg] '
        'https://packages.microsoft.com/repos/azure-cli/ $(lsb_release -cs) main" '
        "| sudo tee /etc/apt/sources.list.d/azure-cli.list",
        "sudo apt-get update",
        "sudo apt-get install -y azure-cli",
    ]
    for cmd in cmds:
        ret = subprocess.run(cmd, shell=True)
        if ret.returncode != 0:
            print(f"Command failed: {cmd[:60]}...")
            return False
    print("\nAzure CLI installed successfully!")
    return True


def _install_dnf():
    print("Installing Azure CLI via dnf (RHEL/CentOS)...")
    cmds = [
        "sudo rpm --import https://packages.microsoft.com/keys/microsoft.asc",
        'echo -e "[azure-cli]\nname=Azure CLI\nbaseurl=https://packages.microsoft.com/yumrepos/azure-cli\nenabled=1\ngpgcheck=1\ngpgkey=https://packages.microsoft.com/keys/microsoft.asc" | sudo tee /etc/yum.repos.d/azure-cli.repo',
        "sudo dnf install -y azure-cli",
    ]
    for cmd in cmds:
        ret = subprocess.run(cmd, shell=True)
        if ret.returncode != 0:
            print(f"Command failed: {cmd[:60]}...")
            return False
    print("\nAzure CLI installed successfully!")
    return True


def _install_zypper():
    print("Installing Azure CLI via zypper (openSUSE/SLES)...")
    cmds = [
        "sudo rpm --import https://packages.microsoft.com/keys/microsoft.asc",
        "sudo zypper addrepo --name 'Azure CLI' --check https://packages.microsoft.com/yumrepos/azure-cli azure-cli",
        "sudo zypper install --from azure-cli -y azure-cli",
    ]
    for cmd in cmds:
        ret = subprocess.run(cmd, shell=True)
        if ret.returncode != 0:
            print(f"Command failed: {cmd[:60]}...")
            return False
    print("\nAzure CLI installed successfully!")
    return True


def _install_tdnf():
    print("Installing Azure CLI via tdnf (Azure Linux)...")
    cmds = [
        "sudo tdnf install -y azure-cli",
    ]
    for cmd in cmds:
        ret = subprocess.run(cmd, shell=True)
        if ret.returncode != 0:
            print(f"Command failed: {cmd[:60]}...")
            return False
    print("\nAzure CLI installed successfully!")
    return True


def _install_macos():
    print("Installing Azure CLI via Homebrew...")
    cmds = [
        "brew update && brew install azure-cli",
    ]
    for cmd in cmds:
        ret = subprocess.run(cmd, shell=True)
        if ret.returncode == 0:
            print("\nAzure CLI installed successfully!")
            return True
    print("Homebrew installation failed. Try: curl -sL https://aka.ms/InstallAzureCli | sudo bash")
    return False
