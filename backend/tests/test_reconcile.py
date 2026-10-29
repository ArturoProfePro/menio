"""E-05: сверка суммы, валюты и повторной оплаты."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from app.payments.reconcile import (
    DuplicatePayment,
    InMemoryAlertSink,
    PaymentReconciler,
    ReconcileError,
)

ORDER_ID = uuid.UUID("f1000000-0000-4000-8000-000000000001")


def _reconciler() -> tuple[PaymentReconciler, InMemoryAlertSink]:
    alerts = InMemoryAlertSink()
    return PaymentReconciler(alerts), alerts


async def test_matching_payment_passes_without_alert() -> None:
    reconciler, alerts = _reconciler()
    await reconciler.check(
        order_id=ORDER_ID,
        order_amount=Decimal("100.00"),
        order_currency="KZT",
        payment_amount=Decimal("100.00"),
        payment_currency="KZT",
        already_paid=False,
    )
    assert alerts.messages == []


async def test_amount_mismatch_is_rejected_with_alert() -> None:
    reconciler, alerts = _reconciler()

    with pytest.raises(ReconcileError) as exc:
        await reconciler.check(
            order_id=ORDER_ID,
            order_amount=Decimal("100.00"),
            order_currency="KZT",
            payment_amount=Decimal("1.00"),
            payment_currency="KZT",
            already_paid=False,
        )

    assert exc.value.reason == "amount_mismatch"
    assert len(alerts.messages) == 1


async def test_currency_mismatch_is_rejected() -> None:
    reconciler, alerts = _reconciler()

    with pytest.raises(ReconcileError) as exc:
        await reconciler.check(
            order_id=ORDER_ID,
            order_amount=Decimal("100.00"),
            order_currency="KZT",
            payment_amount=Decimal("100.00"),
            payment_currency="USD",
            already_paid=False,
        )

    assert exc.value.reason == "currency_mismatch"
    assert "currency mismatch" in alerts.messages[0]


async def test_duplicate_payment_is_rejected() -> None:
    reconciler, alerts = _reconciler()

    with pytest.raises(DuplicatePayment):
        await reconciler.check(
            order_id=ORDER_ID,
            order_amount=Decimal("100.00"),
            order_currency="KZT",
            payment_amount=Decimal("100.00"),
            payment_currency="KZT",
            already_paid=True,
        )

    assert "duplicate payment" in alerts.messages[0]
