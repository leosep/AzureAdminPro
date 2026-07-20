# Azure Admin Pro - Specification Document

## 1. Overview

**Azure Admin Pro** is a comprehensive, production-ready Python application that provides a unified command center for managing all Azure resources. It wraps the Azure CLI (`az`) into an intuitive, menu-driven interface while also leveraging the Azure Python SDK (`azure-mgmt-*`) for optimized operations.

### 1.1 Purpose
- Simplify Azure resource management through an interactive menu system
- Eliminate the need to memorize complex Azure CLI commands
- Provide a single entry point for ALL Azure operations (9000+ commands)
- Include Azure CLI installation capability
- Deliver a production-grade tool for Azure administrators

## 2. Technology Stack

| Component | Technology | Version |
|-----------|-----------|---------|
| Language | Python | >= 3.10 |
| CLI Backend | Azure CLI (az) | >= 2.88.0 |
| SDK | azure-mgmt-resource | >= 26.0.0 |
| SDK | azure-mgmt-compute | >= 38.0.0 |
| SDK | azure-mgmt-network | >= 31.0.0 |
| SDK | azure-mgmt-storage | Latest |
| SDK | azure-mgmt-containerservice | >= 41.3.0 |
| SDK | azure-identity | >= 1.25.0 |
| Terminal UI | Rich | >= 13.0.0 |
| Output Parsing | jmespath | Latest |

## 3. Architecture

```
src/
├── main.py          # Entry point & orchestrator
├── menu.py          # Hierarchical menu system (Rich-based)
├── installer.py     # Azure CLI cross-platform installer
├── executor.py      # Command execution (subprocess + SDK fallback)
├── commands.py      # All 150+ command groups organized by category
├── config.py        # Configuration management
├── azure_sdk.py     # Python Azure SDK integration layer
└── utils.py         # Helper utilities
```

### 3.1 Execution Flow

```
User Input → Menu System → Command Selection → Executor
                                                    ↓
                              ┌────────────────────┼────────────────────┐
                              ▼                    ▼                    ▼
                        subprocess(az)      Python SDK (mgmt)    Hybrid (az + SDK)
```

## 4. Functional Requirements

### 4.1 FR-001: Azure CLI Installation
- Detect current OS (Windows/Linux/macOS)
- Install Azure CLI via platform-specific method:
  - Windows: winget, MSI, or PowerShell
  - Linux (apt): curl script or manual repository
  - Linux (dnf): Microsoft repository
  - macOS: Homebrew
- Verify installation with `az version`
- Handle upgrades and reinstallation

### 4.2 FR-002: Authentication & Account Management
- `az login` (interactive, device code, service principal)
- `az logout`
- `az account show / list / set`
- `az account subscription` management
- Managed Identity support

### 4.3 FR-003: Complete Azure Resource Management
The application MUST support ALL Azure CLI reference groups. Commands are organized hierarchically:

| # | Category | Command Groups | Commands |
|---|----------|---------------|----------|
| 1 | **Account & Subscriptions** | account, billing, consumption | 50+ |
| 2 | **Compute** | vm, vmss, disk, snapshot, sig, image, availability-set, compute-fleet, compute-recommender | 800+ |
| 3 | **Networking** | network, dns, front-door, cdn, traffic-manager, private-link, load-balancer, application-gateway, vpn-gateway, firewall, bastion | 1500+ |
| 4 | **Storage** | storage, backup, storagesync, elastic-san, fileshare | 600+ |
| 5 | **Containers** | aks, acr, container, containerapp, fleet, k8s-configuration, k8s-extension | 700+ |
| 6 | **Databases** | sql, mysql, postgres, mariadb, cosmosdb, redis, synapse | 900+ |
| 7 | **App Services** | webapp, functionapp, appservice, staticwebapp, logicapp, spring | 400+ |
| 8 | **Identity & Security** | ad (Entra ID), role, keyvault, security, sentinel, policy, managedapp, managedidentity, defender | 1000+ |
| 9 | **AI & ML** | ml, cognitiveservices, search, openai, bot, ams, vi, healthbot | 300+ |
| 10 | **Integration** | servicebus, eventgrid, eventhubs, relay, signalr, webpubsub, notification-hub | 400+ |
| 11 | **DevOps & Pipelines** | pipelines, boards, repos, artifacts, devops, bicep, terraform | 500+ |
| 12 | **Monitoring** | monitor, advisor, log-analytics, application-insights, alerts-management, grafana | 400+ |
| 13 | **Migration & Backup** | backup, site-recovery, databox, datamigration, migrate, resource-mover | 300+ |
| 14 | **Management & Governance** | group, resource, tag, policy, blueprint, managedapp, cost-management, reservations, stack | 500+ |
| 15 | **Hybrid & Arc** | connectedmachine, connectedk8s, connectedvmware, arcgateway, stack-hci | 200+ |
| 16 | **Advanced** | rest, find, interactive, config, cloud, extension, version, upgrade, bicep | 100+ |

### 4.4 FR-004: Command Execution
- Execute any `az` command via subprocess
- Stream real-time output to terminal
- Capture JSON output and display formatted results
- Support --query parameter with JMESPath
- Support --output formats (json, table, tsv, yaml)
- Error handling with clear messages

### 4.5 FR-005: Python SDK Integration
- Use `azure-mgmt-*` libraries for operations that benefit from native Python:
  - Resource listing with filtering
  - Bulk operations
  - Complex conditionals
  - Async operations via pollers
- Fallback to `az` CLI for operations not covered by SDK

### 4.6 FR-006: User Experience
- Rich terminal UI with colors and formatting
- Hierarchical menus (never more than 4 levels deep)
- Favorites / recent commands
- Command history
- Search/filter commands
- Tab completion simulation
- Help text for every command

## 5. Non-Functional Requirements

| # | Requirement | Specification |
|---|-------------|---------------|
| NFR-1 | Performance | Menu navigation < 500ms; Command execution as fast as native az |
| NFR-2 | Cross-platform | Windows, Linux (Ubuntu/Debian/RHEL), macOS |
| NFR-3 | Security | No secrets stored; Leverages az native auth; Token refresh handled by az |
| NFR-4 | Reliability | Graceful error handling; Connection retry; Logging |
| NFR-5 | Maintainability | Modular design; Each command group in separate concern |
| NFR-6 | Extensibility | Plugin architecture for custom commands; JSON definition files |

## 6. Command Definition Format

Commands are defined as JSON-compatible Python dictionaries:

```python
COMMAND_GROUPS = {
    "compute": {
        "name": "Compute",
        "description": "Virtual machines, VMSS, disks, and compute resources",
        "icon": "🖥",
        "subgroups": {
            "vm": {
                "name": "Virtual Machines",
                "commands": [
                    {
                        "cmd": "az vm list",
                        "description": "List all VMs",
                        "params": ["--resource-group", "--show-details"],
                        "sdk_method": "compute_client.virtual_machines.list()"
                    },
                    {
                        "cmd": "az vm create",
                        "description": "Create a VM",
                        "mandatory_params": ["--name", "--resource-group", "--image"],
                        "optional_params": ["--size", "--admin-username", "--authentication-type"]
                    }
                ]
            }
        }
    }
}
```

## 7. Menu Structure (Maximum Depth = 4)

```
Level 0: Main Menu (Categories)
Level 1: Category Menu (Sub-categories / Service Groups)
Level 2: Service Menu (Specific az command groups)
Level 3: Command Menu (Specific commands with parameters)
Level 4: Parameter Input (Interactive parameter prompts)
```

## 8. Error Handling Strategy

| Error Type | Handling |
|------------|----------|
| Azure CLI not installed | Prompt to install; Offer automatic installation |
| Not authenticated | Run `az login` automatically |
| Command syntax error | Show help with `az <cmd> --help` |
| Network error | Retry with exponential backoff |
| Permission error | Suggest RBAC role assignment |
| SDK error | Fallback to az CLI subprocess |

## 9. File Structure

```
azureadmin/
├── spec.md                         # This specification document
├── requirements.txt                # Python dependencies
├── setup.py                        # Package setup
├── skills/
│   └── azure-admin.md              # OpenCode skill definition
├── src/
│   ├── __init__.py                 # Package init
│   ├── main.py                     # Application entry point
│   ├── menu.py                     # Interactive menu system
│   ├── installer.py                # Azure CLI cross-platform installer
│   ├── executor.py                 # Command execution engine
│   ├── commands.py                 # Comprehensive command definitions
│   ├── config.py                   # Configuration management
│   ├── azure_sdk.py                # Python SDK wrapper
│   └── utils.py                    # Utility functions
```

## 10. Testing Strategy

- Unit tests for command parser and executor
- Integration tests with actual Azure subscription (optional)
- Mock tests for menu system
- CI/CD pipeline ready

## 11. Security Considerations

- All authentication delegated to `az login` / Azure Identity library
- No storage of credentials in app
- Support for managed identities in Azure environments
- Token caching handled by Azure Identity library
- Audit logging of all executed commands

## 12. Deployment

```bash
# Install from source
git clone <repo>
cd azureadmin
pip install -r requirements.txt
python src/main.py

# Or install as package
pip install -e .
azureadmin
```

## 13. Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-07-20 | Initial release - All Azure CLI command groups |
