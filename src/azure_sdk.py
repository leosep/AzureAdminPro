from azure.identity import DefaultAzureCredential, AzureCliCredential
from azure.mgmt.resource.resources import ResourceManagementClient
from azure.mgmt.compute import ComputeManagementClient
from azure.mgmt.network import NetworkManagementClient
from azure.mgmt.storage import StorageManagementClient
from azure.mgmt.containerservice import ContainerServiceClient
from azure.mgmt.web import WebSiteManagementClient
from azure.mgmt.sql import SqlManagementClient
from azure.mgmt.cosmosdb import CosmosDBManagementClient
from azure.mgmt.keyvault import KeyVaultManagementClient
from azure.mgmt.monitor import MonitorManagementClient
from azure.mgmt.redis import RedisManagementClient

SUBSCRIPTION_ID = None


def _get_credential():
    try:
        return DefaultAzureCredential()
    except Exception:
        return AzureCliCredential()


def _get_subscription():
    global SUBSCRIPTION_ID
    if SUBSCRIPTION_ID:
        return SUBSCRIPTION_ID
    import subprocess, json
    from src.utils import get_az_cmd
    try:
        result = subprocess.run(
            [get_az_cmd(), "account", "show", "--query", "id", "--output", "tsv"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            SUBSCRIPTION_ID = result.stdout.strip()
            return SUBSCRIPTION_ID
    except Exception:
        pass
    return None


def get_client(client_class):
    sub = _get_subscription()
    if not sub:
        return None
    cred = _get_credential()
    return client_class(credential=cred, subscription_id=sub)


def list_resource_groups():
    client = get_client(ResourceManagementClient)
    if not client:
        return []
    return list(client.resource_groups.list())


def list_vms(resource_group=None):
    client = get_client(ComputeManagementClient)
    if not client:
        return []
    if resource_group:
        return list(client.virtual_machines.list(resource_group))
    result = []
    for rg in list_resource_groups():
        try:
            result.extend(client.virtual_machines.list(rg.name))
        except Exception:
            continue
    return result


def list_storage_accounts(resource_group=None):
    client = get_client(StorageManagementClient)
    if not client:
        return []
    if resource_group:
        return list(client.storage_accounts.list_by_resource_group(resource_group))
    return list(client.storage_accounts.list())


def list_aks_clusters(resource_group=None):
    client = get_client(ContainerServiceClient)
    if not client:
        return []
    if resource_group:
        return list(client.managed_clusters.list_by_resource_group(resource_group))
    result = []
    for rg in list_resource_groups():
        try:
            result.extend(client.managed_clusters.list_by_resource_group(rg.name))
        except Exception:
            continue
    return result


def list_web_apps(resource_group=None):
    client = get_client(WebSiteManagementClient)
    if not client:
        return []
    if resource_group:
        return list(client.web_apps.list_by_resource_group(resource_group))
    return list(client.web_apps.list())


def list_sql_servers(resource_group=None):
    client = get_client(SqlManagementClient)
    if not client:
        return []
    if resource_group:
        return list(client.servers.list_by_resource_group(resource_group))
    result = []
    for rg in list_resource_groups():
        try:
            result.extend(client.servers.list_by_resource_group(rg.name))
        except Exception:
            continue
    return result
