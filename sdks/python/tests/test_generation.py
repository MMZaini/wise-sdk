import importlib
import json
import pkgutil
import re
from pathlib import Path

import httpx
import pytest
import wise_sdk.generated
from wise_sdk.generated import WiseClient
from wise_sdk.generated.environment import WiseClientEnvironment
from wise_sdk.generated.core.api_error import ApiError


def test_every_generated_module_imports():
    for module in pkgutil.walk_packages(wise_sdk.generated.__path__, wise_sdk.generated.__name__ + "."):
        importlib.import_module(module.name)


def test_client_can_be_constructed_with_custom_transport():
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=[]))) as transport:
        client = WiseClient(environment=WiseClientEnvironment.SANDBOX, access_token="test", httpx_client=transport)
        assert client.profiles.list() == []


def test_empty_error_body_is_not_a_successful_simulation():
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(403))) as transport:
        client = WiseClient(environment=WiseClientEnvironment.SANDBOX, access_token="test", httpx_client=transport)
        with pytest.raises(ApiError) as error:
            client.simulations.change_transfer_state(transfer_id=1, status="processing")
        assert error.value.status_code == 403

async def test_all_mapped_operations_have_sync_and_async_methods():
    from wise_sdk import WiseClient as SyncClient, AsyncWiseClient

    inventory = Path(__file__).resolve().parents[3] / "openapi" / "operations.json"
    operations = json.loads(inventory.read_text(encoding="utf-8"))
    with SyncClient(access_token=False) as sync_client:
        async with AsyncWiseClient(access_token=False) as async_client:
            for op in operations:
                group = op["group"]
                names = [group] if isinstance(group, str) else group
                for client in (sync_client, async_client):
                    obj = client
                    for name in [*names, op["name"]]:
                        obj = getattr(obj, re.sub("[A-Z]", lambda m: "_" + m[0].lower(), name))
                    assert callable(obj), op["operationId"]
