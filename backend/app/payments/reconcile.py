"""Сверка платежа с заказом перед зачислением.

Любое расхождение — отказ и алерт. Повторная оплата того же заказа — тоже
отказ, а не второй credit в ledger.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Protocol


class ReconcileError(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"платёж не прошёл сверку: {reason}")


class DuplicatePayment(ReconcileError):
    def __init__(self) -> None:
        super().__init__("order_already_paid")


class AlertSink(Protocol):
    async def alert(self, message: str) -> None: ...


class InMemoryAlertSink:
    def __init__(self) -> None:
        self.messages: list[str] = []

    async def alert(self, message: str) -> None:
        self.messages.append(message)


class PaymentReconciler:
    def __init__(self, alerts: AlertSink) -> None:
        self._alerts = alerts

    async def check(
        self,
        *,
        order_id: uuid.UUID,
        order_amount: Decimal,
        order_currency: str,
        payment_amount: Decimal,
        payment_currency: str,
        already_paid: bool,
    ) -> None:
        if payment_amount != order_amount:
            await self._alerts.alert(f"amount mismatch for order {order_id}")
            raise ReconcileError("amount_mismatch")

        if payment_currency != order_currency:
            await self._alerts.alert(f"currency mismatch for order {order_id}")
            raise ReconcileError("currency_mismatch")

        if already_paid:
            await self._alerts.alert(f"duplicate payment for order {order_id}")
            raise DuplicatePayment()
