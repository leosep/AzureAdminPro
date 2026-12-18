# Azure Admin Pro

Complete Azure resource management via an intuitive, menu-driven CLI. No Azure CLI knowledge required.

## Quick Start

```bash
pip install -r requirements.txt
python src/main.py
```

Or install as a package:

```bash
pip install -e .
azureadmin
```

## Features

- **17 categories** covering all Azure services (Compute, Networking, Storage, Containers, Databases, Identity, AI, DevOps, Monitoring, Governance, and more)
- **126+ az service groups** organized with friendly names — no need to know `az` commands
- **15 quick actions** for common tasks: login, install, upgrade CLI, manage extensions
- **Dynamic discovery** — every `az` subcommand and parameter is discovered at runtime; when Microsoft adds new commands, they appear automatically
- **Interactive parameter prompting** — the app asks for each parameter with clear descriptions
- **Cross-platform Azure CLI installer** — Windows (winget/MSI), Linux (apt/dnf/zypper/tdnf), macOS (brew)
- **Authentication flows** — interactive browser, device code, service principal, managed identity
- **Python Azure SDK integration** for optimized operations
- **Command history and favorites** (secrets are never stored; press F on a command to favorite it)

## Tested

```bash
python test_qa.py                      # 451 tests, 0 failures
python -m unittest test_robustness -v  # regression tests
```

## Project Structure

```
azureadmin/
├── spec.md                 # Full specification (spec-driven)
├── skills/                 # OpenCode skill definitions
├── src/
│   ├── main.py             # Entry point
│   ├── menu.py             # Rich interactive menu system
│   ├── commands.py         # Category definitions and friendly names
│   ├── discoverer.py       # Dynamic az command discovery
│   ├── executor.py         # Command execution engine
│   ├── installer.py        # Cross-platform Azure CLI installer
│   ├── azure_sdk.py        # Python Azure SDK integration
│   ├── config.py           # Configuration, history, favorites
│   └── utils.py            # OS detection, helpers
├── test_qa.py              # QA test suite (451 tests)
└── test_robustness.py      # Regression tests
```

## Requirements

- Python >= 3.10
- Azure CLI (optional — the app can install it for you)
