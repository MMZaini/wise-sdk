import hashlib
import hmac
import json
from email import policy
from email.parser import BytesParser
from unittest.mock import Mock

import httpx
import pytest

from wise_sdk import ApiError, SettlementAllocationRequest, WiseClient, sign_settlement_allocation


def test_signature_covers_multipart_bytes_and_settlement_does_not_retry():
    command = SettlementAllocationRequest(payment_reference="páy-01", expected_total_amount=12.5, currency="GBP")
    file = b"id,amount\r\n1,12.50\r\n"
    secret = "test secret "
    calls = []
    logger = Mock()

    def respond(request):
        calls.append(request)
        assert request.url.path == "/2026Q4/settlement/allocations"
        assert request.headers["authorization"] == "Bearer partner"
        content_type = request.headers["content-type"].encode("ascii")
        message = BytesParser(policy=policy.default).parsebytes(b"Content-Type: " + content_type + b"\r\n\r\n" + request.content)
        parts = {part.get_param("name", header="content-disposition"): part.get_payload(decode=True)
                 for part in message.iter_parts()}
        assert parts["file"] == file
        assert json.loads(parts["command"]) == {"paymentReference": "páy-01", "expectedTotalAmount": 12.5, "currency": "GBP"}
        timestamp = request.headers["x-signature-timestamp"]
        assert timestamp.isdigit()
        hashes = [hashlib.sha256(parts[name]).hexdigest() for name in ("command", "file")]
        canonical = ".".join([timestamp, *hashes]).encode()
        assert request.headers["x-signature"] == hmac.new(secret.encode(), canonical, hashlib.sha256).hexdigest()
        return httpx.Response(503, json={})

    with pytest.raises(ValueError):
        sign_settlement_allocation("", command, file)
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        logging = {"logger": logger, "level": "debug", "silent": False}
        with WiseClient(access_token="partner", httpx_client=http, logging=logging) as client:
            signed = sign_settlement_allocation(secret, command, file)
            with pytest.raises(ApiError) as error:
                client.settlement.create_allocation(command=command, file=file, **signed)
            assert error.value.status_code == 503
    assert len(calls) == 1
    logs = str(logger.method_calls)
    assert "[REDACTED]" in logs
    assert signed["signature"] not in logs and signed["signature_timestamp"] not in logs
