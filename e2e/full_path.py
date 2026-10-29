#!/usr/bin/env python3
"""F-01: сквозной прогон без реальных POS/денег.

Гость (cart) → OrderService → mock-pos Poster → оплата (webhook) → ledger →
фискальный чек. Запуск: PYTHONPATH=backend:. uv run --project backend python e2e/full_path.py
"""

from __future__ import annotations

import asyncio
import json
import sys
import threading
import uuid
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mocks.server import build_server  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.tenancy.context import tenant_transaction  # noqa: E402
from app.fiscal import FiscalService, InMemoryFiscalQueue, Receipt, ReceiptLine, ReceiptRequest  # noqa: E402
from app.ordering.cart import CartLineRequest, CartRequest, CartService  # noqa: E402
from app.ordering.queue import InMemoryPosRetryQueue  # noqa: E402
from app.ordering.schemas import CreateOrderRequest  # noqa: E402
from app.ordering.service import OrderService  # noqa: E402
from app.payments.dto import (  # noqa: E402
    Invoice,
    InvoiceRequest,
    PaymentStatus,
    RefundRequest,
    RefundResult,
    WebhookEvent,
    WebhookRequest,
)
from app.payments.ledger import LedgerEntryInput, LedgerEntryType, LedgerService  # noqa: E402
from app.payments.reconcile import InMemoryAlertSink, PaymentReconciler  # noqa: E402
from app.payments.webhooks import InMemoryWebhookQueue, WebhookService  # noqa: E402
from app.pos.poster import PosterAdapter  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

TENANT_ID = uuid.UUID("f9000000-0000-4000-8000-000000000001")
VENUE_ID = uuid.UUID("f9000000-0000-4000-8000-000000000011")
ORDER_ID = uuid.UUID("f9000000-0000-4000-8000-000000000021")


class FakePaymentProvider:
    name = "fake-pay"

    async def create_invoice(self, request: InvoiceRequest) -> Invoice:
        raise NotImplementedError

    async def handle_webhook(self, request: WebhookRequest) -> WebhookEvent:
        return WebhookEvent(
            external_id="e2e-payment-1",
            amount=Decimal("5800.00"),
            currency="KZT",
            status=PaymentStatus.PAID,
            payload_hash="c" * 64,
        )

    async def refund(self, request: RefundRequest) -> RefundResult:
        raise NotImplementedError


class FakeFiscal:
    async def create_receipt(self, request: ReceiptRequest) -> Receipt:
        return Receipt(receipt_id="e2e-receipt-1", url="https://ofd.test/e2e")


async def seed(engine: object) -> None:
    async with engine.begin() as conn:  # type: ignore[attr-defined]
        await conn.execute(
            text("insert into tenant (id, slug, name) values (:id, 'e2e', 'E2E')"),
            {"id": TENANT_ID},
        )
        await conn.execute(
            text("insert into venue (id, tenant_id, name) values (:id, :t, 'E2E Точка')"),
            {"id": VENUE_ID, "t": TENANT_ID},
        )
        await conn.execute(
            text(
                """
                insert into menu_item
                  (tenant_id, venue_id, pos_id, name, price, currency)
                values (:t, :v, 'p-1', 'Плов', '2900.00', 'KZT')
                """
            ),
            {"t": TENANT_ID, "v": VENUE_ID},
        )


async def cleanup(engine: object) -> None:
    async with engine.begin() as conn:  # type: ignore[attr-defined]
        for statement in (
            "delete from ledger_entry where tenant_id = :t",
            "delete from processed_event where tenant_id = :t",
            "delete from order_item where tenant_id = :t",
            "delete from orders where tenant_id = :t",
            "delete from menu_item where tenant_id = :t",
            "delete from venue where tenant_id = :t",
            "delete from tenant where id = :t",
        ):
            await conn.execute(text(statement), {"t": TENANT_ID})


async def run() -> dict[str, object]:
    server = build_server(
        "127.0.0.1",
        0,
        fixtures_dir=ROOT / "mocks" / "fixtures",
        timeout_seconds=0.2,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
    try:
        await cleanup(engine)
        await seed(engine)

        order_service = OrderService(
            engine=engine,
            cart=CartService(engine),
            pos=PosterAdapter(base_url),
            queue=InMemoryPosRetryQueue(),
        )
        order = await order_service.create(
            TENANT_ID,
            CreateOrderRequest(
                client_order_id="e2e-tap-1",
                venue_id=VENUE_ID,
                table_label="7",
                cart=CartRequest(lines=[CartLineRequest(pos_id="p-1", quantity=2)]),
            ),
        )
        assert order.status == "accepted", order
        assert order.total == Decimal("5800.00")

        webhooks = WebhookService(engine, InMemoryWebhookQueue())
        result = await webhooks.handle(
            TENANT_ID,
            FakePaymentProvider(),
            WebhookRequest(raw_body=b"{}", signature="valid"),
        )
        assert result.status == "accepted"

        ledger = LedgerService(engine)
        fiscal = FiscalService(InMemoryFiscalQueue())
        reconciler = PaymentReconciler(InMemoryAlertSink())

        async def on_payment(tenant_id: uuid.UUID, event: WebhookEvent) -> None:
            await reconciler.check(
                order_id=order.id,
                order_amount=order.total,
                order_currency=order.currency,
                payment_amount=event.amount or Decimal("0"),
                payment_currency=event.currency or "",
                already_paid=False,
            )
            await ledger.append(
                tenant_id,
                LedgerEntryInput(
                    entry_type=LedgerEntryType.CREDIT,
                    amount=event.amount or Decimal("0"),
                    currency=event.currency or "KZT",
                    order_id=order.id,
                ),
            )
            await fiscal.create(
                tenant_id,
                ReceiptRequest(
                    order_id=order.id,
                    amount=order.total,
                    currency=order.currency,
                    idempotency_key=order.client_order_id,
                    lines=[
                        ReceiptLine(
                            name="Плов",
                            price=Decimal("2900.00"),
                            quantity=2,
                            ntin=None,
                        )
                    ],
                ),
                FakeFiscal(),
            )

        assert await webhooks.process_next(on_payment) is True
        balance = await ledger.balance(TENANT_ID, "KZT")
        assert balance == Decimal("5800.00")

        async with tenant_transaction(engine, TENANT_ID) as conn:
            orders = (await conn.execute(text("select count(*) from orders"))).scalar_one()
        assert orders == 1

        return {
            "order_id": str(order.id),
            "status": order.status,
            "pos_order_id": order.pos_order_id,
            "balance": str(balance),
            "receipt": "e2e-receipt-1",
            "orders": orders,
        }
    finally:
        await cleanup(engine)
        await engine.dispose()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def main() -> int:
    result = asyncio.run(run())
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
