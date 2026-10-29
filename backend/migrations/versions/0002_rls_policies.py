"""RLS: FORCE + политики тенанта + роль приложения.

Правила, которые обеспечивает эта миграция:
- ни одна доменная таблица не читается без app.tenant_id (политика падает в false);
- роль приложения не суперпользователь и не обходит RLS;
- ledger_entry и audit_log — append-only (UPDATE/DELETE отозваны).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_rls_policies"
down_revision: str | None = "b805a35d2c58"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "menio_app"

# tenant проверяется по id, остальные — по tenant_id.
DOMAIN_TABLES = (
    "venue",
    "staff",
    "pos_connection",
    "menu_category",
    "menu_item",
    "orders",
    "order_item",
    "payment",
    "ledger_entry",
    "processed_event",
    "audit_log",
    "theme",
)

APPEND_ONLY_TABLES = ("ledger_entry", "audit_log")

TENANT_PREDICATE = "nullif(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute(f"CREATE ROLE {APP_ROLE} NOLOGIN NOSUPERUSER NOBYPASSRLS")
    # Neon/managed Postgres: owner не суперпользователь, поэтому без membership
    # нельзя выполнить SET LOCAL ROLE menio_app в tenant_transaction.
    op.execute(f"GRANT {APP_ROLE} TO CURRENT_USER")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {APP_ROLE}")
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {APP_ROLE}"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {APP_ROLE}"
    )

    op.execute("ALTER TABLE tenant ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY tenant_isolation ON tenant
        USING (id = {TENANT_PREDICATE})
        WITH CHECK (id = {TENANT_PREDICATE})
        """
    )

    for table in DOMAIN_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (tenant_id = {TENANT_PREDICATE})
            WITH CHECK (tenant_id = {TENANT_PREDICATE})
            """
        )

    for table in APPEND_ONLY_TABLES:
        op.execute(f"REVOKE UPDATE, DELETE ON {table} FROM {APP_ROLE}")


def downgrade() -> None:
    for table in APPEND_ONLY_TABLES:
        op.execute(
            f"GRANT UPDATE, DELETE ON {table} TO {APP_ROLE}"
        )

    for table in DOMAIN_TABLES:
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.execute("DROP POLICY tenant_isolation ON tenant")
    op.execute("ALTER TABLE tenant NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant DISABLE ROW LEVEL SECURITY")

    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        f"REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM {APP_ROLE}"
    )
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {APP_ROLE}")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {APP_ROLE}")
    op.execute(f"REVOKE {APP_ROLE} FROM CURRENT_USER")
    op.execute(f"DROP ROLE {APP_ROLE}")
