---
name: azure-admin
description: Complete Azure resource management via menu-driven CLI application. Manages VMs, networking, storage, containers, databases, identity, AI, DevOps, and all Azure services through an intuitive interface.
---

# Azure Admin Pro Skill

## Overview
Azure Admin Pro is a production-ready Python application that provides a comprehensive, menu-driven interface for managing all Azure resources. It wraps the Azure CLI (`az`) and Azure Python SDK into an easy-to-use tool.

## Capabilities

### 1. Azure CLI Management
- **Install Azure CLI**: Cross-platform installation (Windows: winget/MSI, Linux: apt/dnf, macOS: brew)
- **Upgrade Azure CLI**: Update to latest version
- **Verify Installation**: Check version and health
- **Login Management**: Interactive, device code, service principal login

### 2. Compute
- Virtual Machines: Create, list, start, stop, restart, delete, resize, capture, convert
- VM Scale Sets: Create, scale, update, upgrade, deallocate
- Disks: Create, attach, detach, snapshot, resize, change SKU
- Images: Create, list, share (Shared Image Gallery)
- Availability Sets, Dedicated Hosts, Proximity Placement Groups

### 3. Networking
- Virtual Networks: Create, peer, subnet management, DNS configuration
- Load Balancers: Public/Internal, rules, probes, backend pools
- Application Gateway: WAF, routing, SSL, autoscaling
- VPN Gateway: Site-to-Site, Point-to-Site, VNet-to-VNet
- Azure Firewall: Policies, rules, threat intelligence
- DNS: Zones, records, private DNS
- CDN / Front Door: Profiles, endpoints, rules, WAF policies
- Private Link: Endpoints, services, DNS integration
- Traffic Manager: Profiles, endpoints, routing methods
- Bastion: Host management, session management
- ExpressRoute: Circuits, gateways, peers, authorization

### 4. Storage
- Storage Accounts: Create, list, keys, network rules, policy
- Blob Containers: Create, list, set tier, immutability, legal hold
- File Shares: Create, list, snapshot, soft-delete
- Queues, Tables, Data Lake Gen2
- Backup: Recovery Services vaults, backup policies, restore
- Azure Files Sync: Sync groups, cloud endpoints, registered servers

### 5. Containers & Kubernetes
- AKS: Clusters (create, scale, upgrade), nodepools, credentials, monitoring
- ACR: Registries, repositories, images, tasks, webhooks, replication
- Container Instances: Groups, containers, logs, exec
- Container Apps: Environments, apps, revisions, secrets, ingress
- Fleet Manager: Fleets, members, update runs, clusters

### 6. Databases
- Azure SQL: Servers, databases, elastic pools, firewall rules, auditing
- PostgreSQL: Flexible servers, databases, firewall, backups
- MySQL: Flexible servers, databases, replication
- Cosmos DB: Accounts, databases, containers, SQL/Mongo/Cassandra/Gremlin API
- Redis Cache: Create, firewall, patch schedule, import/export
- Synapse Analytics: Workspaces, Spark pools, SQL pools, pipelines

### 7. App Services
- Web Apps: Create, deploy, configure, scale, backup, swap slots
- Function Apps: Create, config, keys, deployment
- Static Web Apps: Create, deploy, environment, functions
- Logic Apps: Workflows, triggers, actions, integration accounts
- Spring Apps: Services, apps, deployments, bindings

### 8. Identity & Security
- Microsoft Entra ID (Azure AD): Users, groups, apps, service principals
- RBAC: Role definitions, assignments, deny assignments
- Key Vault: Vaults, keys, secrets, certificates, access policies
- Microsoft Defender for Cloud: Alerts, assessments, regulatory compliance
- Microsoft Sentinel: Workspaces, analytics rules, incidents, watchlists
- Azure Policy: Definitions, assignments, exemptions, remediation
- Managed Identity: User-assigned, system-assigned, federated credentials

### 9. AI & Machine Learning
- Azure ML: Workspaces, compute, datasets, pipelines, endpoints
- Cognitive Services: Accounts, models, deployments
- AI Search: Services, indexes, indexers, skillsets
- Azure Bot Service: Bot registration, channels, direct line
- Azure Video Indexer: Accounts, videos, insights

### 10. Integration & Messaging
- Service Bus: Namespaces, queues, topics, subscriptions, rules
- Event Grid: Topics, event subscriptions, system topics, domains
- Event Hubs: Namespaces, event hubs, consumer groups, geo-recovery
- Azure Relay: Namespaces, hybrid connections, WCF relays
- SignalR / Web PubSub: Services, hubs, settings

### 11. DevOps & Developer Tools
- Azure DevOps: Organizations, projects, pipelines, repos, boards, artifacts
- Bicep: Build, decompile, publish, format
- Terraform: Export, validate, plan
- Deployment Stacks: Create, list, delete, export

### 12. Monitoring & Management
- Monitor: Metrics, logs, alerts, action groups, diagnostic settings
- Application Insights: Components, queries, usage, live metrics
- Log Analytics: Workspaces, queries, tables, saved searches
- Advisor: Recommendations, configuration, suppression
- Cost Management: Budgets, alerts, exports, query usage

### 13. Migration & Backup
- Azure Backup: Vaults, policies, backup items, restore, protection
- Site Recovery: Vaults, replication policies, failover, test failover
- Azure Migrate: Projects, appliances, assessments, groups
- Data Box: Orders, jobs, shipping, tracking
- Database Migration: Services, projects, migrations, assessments

### 14. Governance & Management
- Resource Groups: Create, list, export, delete, move resources
- Resources: Create, list, move, tag, invoke actions
- Tags: Create, update, list, apply to resources
- Blueprints: Definitions, assignments, versions
- Management Groups: Create, list, hierarchy, subscriptions
- Reservations: List, purchase, exchange, refund
- Cost Management: Budgets, alerts, exports, query

### 15. Hybrid & Edge
- Azure Arc: Connected machines, Kubernetes clusters, data services
- Azure Stack HCI: Clusters, hosts, workloads
- Azure Stack Edge: Devices, orders, shares, users
- Azure IoT: IoT Hubs, IoT Edge, DPS, Central

### 16. Advanced Features
- `az rest`: Custom REST API calls
- `az find`: AI-powered command suggestions
- `az interactive`: Interactive shell mode
- `az config`: CLI configuration management
- `az cloud`: Cloud registration (Azure Gov, China)
- `az bicep`: Bicep template management
- `az upgrade`: Self-upgrade CLI
- `az version`: Version information

## Usage

```bash
# Run the application
python src/main.py

# Or as installed package
azureadmin
```

## Context Variables
- `working_dir`: Current working directory
- `subscription_id`: Active Azure subscription
- `last_command`: Last executed command
- `last_output`: Last command output
- `favorites`: User's favorite commands
