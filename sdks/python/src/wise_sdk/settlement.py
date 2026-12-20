"""Sign the exact multipart fields used by the generated settlement clients."""

import hashlib
import hmac
import json
import time
from typing import TypedDict

from .generated.core.jsonable_encoder import jsonable_encoder
from .generated.types.settlement_allocation_request import SettlementAllocationRequest


class SettlementSignature(TypedDict):
    signature: str
    signature_timestamp: str


def sign_settlement_allocation(secret: str, command: SettlementAllocationRequest, file: bytes) -> SettlementSignature:
    """Return keyword arguments for settlement.create_allocation using the same command and file."""
    if not secret:
        raise ValueError("A settlement signing secret is required")
    timestamp = str(int(time.time()))
    command_bytes = json.dumps(jsonable_encoder(command), allow_nan=False).encode("utf-8")
    command_hash = hashlib.sha256(command_bytes).hexdigest()
    file_hash = hashlib.sha256(file).hexdigest()
    canonical = f"{timestamp}.{command_hash}.{file_hash}".encode("ascii")
    signature = hmac.new(secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
    return {"signature": signature, "signature_timestamp": timestamp}
