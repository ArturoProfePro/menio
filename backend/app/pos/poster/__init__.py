"""Адаптер Poster. Только mock-pos, без реальных ключей и API."""

from app.pos.poster.adapter import PosterAdapter, PosterError, PosterRejected, PosUnavailable
from app.pos.poster.mapping import map_menu, map_order_result, map_order_status, map_stop_list

__all__ = [
    "PosUnavailable",
    "PosterAdapter",
    "PosterError",
    "PosterRejected",
    "map_menu",
    "map_order_result",
    "map_order_status",
    "map_stop_list",
]
