import os
import shutil
import subprocess

from src.utils import detect_os, find_az, get_distro, read_os_release

MSI_URL = "https://aka.ms/installazurecliwindowsx64"
MS_KEY_URL = "https://packages.microsoft.com/keys/microsoft.asc"


def install_az():
    os_name = detect_os()
    print(f"[azureadmin] Detected OS: {os_name}")
    print("[azureadmin] Starting Azure CLI installation...\n")

    installers = {"windows": _install_windows, "linux": _install_linux, "macos": _install_macos}
    if os_name not in installers:
        print(f"[ERROR] Unsupported OS: {os_name}")
        return False
    try:
        return installers[os_name]()
    except KeyboardInterrupt:
        print("\nInstallation cancelled.")
        return False
    except OSError as e:
        print(f"[ERROR] {e}")
        return False


def _install_windows():
    methods = [
        ("WinGet (recommended)", _install_winget),
        ("MSI Installer", _install_msi),
    ]
    for i, (name, _) in enumerate(methods, 1):
        print(f"  [{i}] {name}")
    print("  [0] Cancel")
    try:
        choice = input("\nSelect installation method: ").strip()
    except EOFError:
        return False
    if choice == "0":
        return False
    if choice in [str(i) for i in range(1, len(methods) + 1)]:
        return methods[int(choice) - 1][1]()
    print("Invalid choice.")
    return False


def _install_winget():
    if not shutil.which("winget"):
        print("WinGet is not available on this system. Try the MSI installer.")
        return False
    print("Installing Azure CLI via WinGet...")
    result = subprocess.run([
        "winget", "install", "--exact", "--id", "Microsoft.AzureCLI",
        "--accept-source-agreements", "--accept-package-agreements",
    ])
    if result.returncode == 0:
        print("\nAzure CLI installed successfully!")
        return True
    if find_az():  # winget also reports an error when it is already up to date
        print("\nAzure CLI is already installed.")
        return True
    print("WinGet installation failed. Try another method.")
    return False


# The MSI installs for all users: without elevation a quiet install just fails,
# so it runs elevated (the user accepts the UAC prompt). The download goes to a
# unique temp file (expanded by PowerShell itself) and must be signed by Microsoft.
_MSI_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
$msi = Join-Path ([IO.Path]::GetTempPath()) ('AzureCLI-' + [guid]::NewGuid() + '.msi')
try {
    Invoke-WebRequest -UseBasicParsing -Uri '__URL__' -OutFile $msi
    $sig = Get-AuthenticodeSignature $msi
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
        throw 'The downloaded installer is not signed by Microsoft.'
    }
    $p = Start-Process msiexec.exe -Verb RunAs -Wait -PassThru -ArgumentList "/i `"$msi`" /passive /norestart"
    $code = $p.ExitCode
} catch {
    Write-Host $_.Exception.Message
    $code = 1
} finally {
    Remove-Item $msi -ErrorAction SilentlyContinue
}
exit $code
"""


def _install_msi():
    print("Downloading the Azure CLI MSI and installing it (accept the administrator prompt)...")
    script = _MSI_SCRIPT.replace("__URL__", MSI_URL)
    result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script])
    if result.returncode in (0, 3010):  # 3010: installed, restart pending
        print("\nAzure CLI installed successfully!")
        return True
    print(f"MSI installation failed (exit code {result.returncode}).")
    return False


def _run_steps(steps):
    """Run shell steps in order, stopping at the first failure."""
    if hasattr(os, "geteuid") and os.geteuid() == 0 and not shutil.which("sudo"):
        # Containers usually run as root and have no sudo.
        steps = [s.replace("sudo ", "") for s in steps]
    for step in steps:
        # pipefail: otherwise a failed download piped into tee looks like a success.
        result = subprocess.run(["bash", "-o", "pipefail", "-c", step])
        if result.returncode != 0:
            print(f"Command failed: {step[:100]}")
            return False
    print("\nAzure CLI installed successfully!")
    return True


def _install_linux():
    distro = get_distro() or ""
    if distro in ("ubuntu", "debian", "linuxmint"):
        return _install_apt()
    if distro in ("rhel", "centos", "fedora", "rocky", "almalinux", "ol"):
        return _install_dnf()
    if distro.startswith(("opensuse", "suse", "sles", "sled")):  # e.g. opensuse-leap
        return _install_zypper()
    if distro in ("mariner", "azurelinux"):
        return _install_tdnf()

    for tool, installer in (
        ("apt-get", _install_apt), ("tdnf", _install_tdnf),
        ("dnf", _install_dnf), ("zypper", _install_zypper),
    ):
        if shutil.which(tool):
            print(f"No specific installer for distro '{distro}'. Using {tool}...")
            return installer()
    print(f"No specific installer for distro '{distro}'. Trying apt...")
    return _install_apt()


def _install_apt():
    print("Installing Azure CLI via apt (Debian/Ubuntu)...")
    release = read_os_release()
    # Derivatives such as Mint have their own codename, which Microsoft doesn't publish for.
    codename = release.get("UBUNTU_CODENAME") or release.get("VERSION_CODENAME") or "$(lsb_release -cs)"
    return _run_steps([
        "sudo apt-get update",
        "sudo apt-get install -y apt-transport-https ca-certificates curl gnupg lsb-release",
        "sudo mkdir -p /etc/apt/keyrings",
        f"curl -fsSL {MS_KEY_URL} | gpg --dearmor | sudo tee /etc/apt/keyrings/microsoft.gpg > /dev/null",
        "sudo chmod go+r /etc/apt/keyrings/microsoft.gpg",
        'echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/microsoft.gpg] '
        f'https://packages.microsoft.com/repos/azure-cli/ {codename} main" '
        "| sudo tee /etc/apt/sources.list.d/azure-cli.list",
        "sudo apt-get update",
        "sudo apt-get install -y azure-cli",
    ])


def _install_dnf():
    print("Installing Azure CLI via dnf (RHEL/CentOS)...")
    repo = "\\n".join([
        "[azure-cli]",
        "name=Azure CLI",
        "baseurl=https://packages.microsoft.com/yumrepos/azure-cli",
        "enabled=1",
        "gpgcheck=1",
        f"gpgkey={MS_KEY_URL}",
    ])
    return _run_steps([
        f"sudo rpm --import {MS_KEY_URL}",
        f"printf '{repo}\\n' | sudo tee /etc/yum.repos.d/azure-cli.repo",
        "sudo $(command -v dnf || command -v yum) install -y azure-cli",
    ])


def _install_zypper():
    print("Installing Azure CLI via zypper (openSUSE/SLES)...")
    return _run_steps([
        f"sudo rpm --import {MS_KEY_URL}",
        # Adding a repository that already exists is an error, so a retry would fail.
        "zypper lr azure-cli > /dev/null 2>&1 || sudo zypper addrepo --name 'Azure CLI' --check "
        "https://packages.microsoft.com/yumrepos/azure-cli azure-cli",
        "sudo zypper --non-interactive install --from azure-cli azure-cli",
    ])


def _install_tdnf():
    print("Installing Azure CLI via tdnf (Azure Linux)...")
    return _run_steps(["sudo tdnf install -y azure-cli"])


def _install_macos():
    if not shutil.which("brew"):
        print("Homebrew is required. Install it from https://brew.sh and try again.")
        return False
    print("Installing Azure CLI via Homebrew...")
    return _run_steps(["brew update && brew install azure-cli"])
