"""Аудит изменений меню, заказов и тем.

Доменные сервисы обязаны оборачивать изменения в ``audited_change`` (или
вызывать ``record`` в той же транзакции). ``audit_log`` append-only на уровне
БД: UPDATE/DELETE запрещены триггером, даже владельцу таблицы.
"""

from app.core.audit.service import AuditEvent, audited_change, record

__all__ = ["AuditEvent", "audited_change", "record"]
