"""E-07: чек, услуга без НТИН, очередь при ошибке ОФД."""

from __future__ import annotations

import json
import uuid
from decimal import Decimal

import httpx
import pytest
from app.fiscal import (
    FiscalService,
    InMemoryFiscalQueue,
    Receipt,
    ReceiptLine,
    ReceiptRequest,
    WebkassaAdapter,
    WebkassaError,
)

ORDER_ID = uuid.UUID("f3000000-0000-4000-8000-000000000001")


class FakeProvider:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.requests: list[ReceiptRequest] = []

    async def create_receipt(self, request: ReceiptRequest) -> Receipt:
        if self.fail:
            raise WebkassaError("down")
        self.requests.append(request)
        return Receipt(receipt_id="r-1", url="https://ofd.test/r-1")


def _request() -> ReceiptRequest:
    return ReceiptRequest(
        order_id=ORDER_ID,
        amount=Decimal("100.00"),
        currency="KZT",
        idempotency_key="order-1",
        lines=[
            ReceiptLine(name="Плов", price="100.00", quantity=1, ntin="NTIN1"),
            ReceiptLine(name="Доставка", price="0.00", quantity=1),
        ],
    )


async def test_receipt_is_created_and_url_returned() -> None:
    service = FiscalService(InMemoryFiscalQueue())
    result = await service.create(uuid.uuid4(), _request(), FakeProvider())

    assert result.status == "created"
    assert result.receipt is not None
    assert result.receipt.url == "https://ofd.test/r-1"


async def test_missing_ntin_is_service() -> None:
    request = _request()
    assert request.lines[0].is_service is False
    assert request.lines[1].is_service is True


async def test_fiscal_error_queues_without_losing_order() -> None:
    queue = InMemoryFiscalQueue()
    service = FiscalService(queue)
    provider = FakeProvider(fail=True)

    result = await service.create(uuid.uuid4(), _request(), provider)

    assert result.status == "queued"
    assert result.order_id == ORDER_ID
    assert len(queue) == 1

    provider.fail = False
    assert await service.process_next(provider) is True
    assert len(queue) == 0


async def test_webkassa_payload_marks_service_positions() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        captured["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json={"id": "r-1", "url": "https://ofd.test/r-1"})

    adapter = WebkassaAdapter(
        base_url="https://sandbox.webkassa.test",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )
    receipt = await adapter.create_receipt(_request())

    assert receipt.receipt_id == "r-1"
    positions = captured["body"]["positions"]  # type: ignore[index]
    assert positions[0]["service"] is False
    assert positions[1]["service"] is True
    assert positions[1]["ntin"] is None
    assert captured["auth"] == "Bearer secret-token"


async def test_webkassa_error_hides_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    adapter = WebkassaAdapter(
        base_url="https://sandbox.webkassa.test",
        token="secret-token",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(WebkassaError) as exc:
        await adapter.create_receipt(_request())
    assert "secret-token" not in str(exc.value)
