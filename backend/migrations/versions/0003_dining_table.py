"""dining_table: столы заведения + RLS.

A-08 требует 20 столов, но в исходной схеме сущности стола не было. Таблица
минимальная: привязка к тенанту и точке, label, seats, is_active. QR-токен
добавит C-08 отдельной миграцией.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_dining_table"
down_revision: str | None = "0002_rls_policies"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "menio_app"
TENANT_PREDICATE = "nullif(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "dining_table",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("venue_id", sa.UUID(), nullable=False),
        sa.Column("label", sa.String(length=32), nullable=False),
        sa.Column("seats", sa.Integer(), server_default="4", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("seats > 0", name="ck_dining_table_seats_positive"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"]),
        sa.ForeignKeyConstraint(["venue_id"], ["venue.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "venue_id", "label", name="uq_dining_table_label"),
    )
    op.create_index(op.f("ix_dining_table_tenant_id"), "dining_table", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_dining_table_venue_id"), "dining_table", ["venue_id"], unique=False)

    op.execute("ALTER TABLE dining_table ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE dining_table FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY tenant_isolation ON dining_table
        USING (tenant_id = {TENANT_PREDICATE})
        WITH CHECK (tenant_id = {TENANT_PREDICATE})
        """
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON dining_table TO {APP_ROLE}")


def downgrade() -> None:
    op.execute(f"REVOKE ALL ON dining_table FROM {APP_ROLE}")
    op.execute("DROP POLICY tenant_isolation ON dining_table")
    op.execute("ALTER TABLE dining_table NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE dining_table DISABLE ROW LEVEL SECURITY")
    op.drop_index(op.f("ix_dining_table_venue_id"), table_name="dining_table")
    op.drop_index(op.f("ix_dining_table_tenant_id"), table_name="dining_table")
    op.drop_table("dining_table")
