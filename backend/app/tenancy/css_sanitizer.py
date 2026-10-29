"""Санитайзер custom CSS тенанта.

Правила из архитектуры: без ``url()``, ``@import``, ``position:fixed`` и
``expression``; лимит 4 КБ; результат живёт внутри ``@layer tenant``.
Комментарии вырезаются до проверки, чтобы ими нельзя было спрятать запрет.
"""

from __future__ import annotations

import re

MAX_BYTES = 4096
LAYER = "@layer tenant"

_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_FORBIDDEN = (
    (re.compile(r"url\s*\(", re.IGNORECASE), "url()"),
    (re.compile(r"@import", re.IGNORECASE), "@import"),
    (re.compile(r"position\s*:\s*fixed", re.IGNORECASE), "position:fixed"),
    (re.compile(r"expression\s*\(", re.IGNORECASE), "expression()"),
    (re.compile(r"javascript\s*:", re.IGNORECASE), "javascript:"),
    (re.compile(r"behavior\s*:", re.IGNORECASE), "behavior:"),
    (re.compile(r"-moz-binding", re.IGNORECASE), "-moz-binding"),
    (re.compile(r"<script", re.IGNORECASE), "<script"),
    (re.compile(r"</style", re.IGNORECASE), "</style"),
)


class CssSanitizerError(ValueError):
    pass


def sanitize_css(css: str) -> str:
    if len(css.encode("utf-8")) > MAX_BYTES:
        raise CssSanitizerError("custom CSS больше 4 КБ")

    cleaned = _COMMENT.sub("", css)

    for pattern, label in _FORBIDDEN:
        if pattern.search(cleaned):
            raise CssSanitizerError(f"custom CSS содержит запрещённое: {label}")

    body = cleaned.strip()
    if not body:
        raise CssSanitizerError("custom CSS пустой")

    return f"{LAYER} {{\n{body}\n}}"
