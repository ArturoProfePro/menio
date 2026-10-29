"""Адаптер iiko. Только mock-pos, без реальных ключей."""

from app.pos.iiko.adapter import IikoAdapter, IikoError

__all__ = ["IikoAdapter", "IikoError"]
