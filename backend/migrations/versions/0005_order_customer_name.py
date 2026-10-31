"""Имя гостя в заказе (как в Додо: «Как вас зовут?»).

Имя нужно не для идентификации, а для выдачи: на экране готовности и на
кухне заказ «Алия · стол 7» понятнее, чем UUID. Поэтому nullable: старые
заказы и анонимные сценарии не ломаются.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_order_customer_name"
down_revision: str | None = "0004_audit_append_only"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("customer_name", sa.String(length=40), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "customer_name")
