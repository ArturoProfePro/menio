"""D-09: санитайзер custom CSS."""

from __future__ import annotations

import pytest
from app.tenancy.css_sanitizer import CssSanitizerError, sanitize_css


def test_valid_css_is_wrapped_in_tenant_layer() -> None:
    result = sanitize_css(".dish-price { letter-spacing: .02em; }")

    assert result.startswith("@layer tenant {")
    assert ".dish-price" in result
    assert result.rstrip().endswith("}")


@pytest.mark.parametrize(
    "css",
    [
        ".x { background: url(https://evil.test/a.png); }",
        "@import 'https://evil.test/a.css';",
        ".x { position: fixed; top: 0; }",
        ".x { width: expression(alert(1)); }",
        ".x { background: URL( 'x' ); }",
        ".x { POSITION : FIXED; }",
        ".x { behavior: url(x); }",
        ".x { -moz-binding: url(x); }",
        "<script>alert(1)</script>",
        "</style><script>alert(1)</script>",
    ],
)
def test_forbidden_constructs_are_rejected(css: str) -> None:
    with pytest.raises(CssSanitizerError):
        sanitize_css(css)


def test_comment_cannot_hide_forbidden_css() -> None:
    with pytest.raises(CssSanitizerError):
        sanitize_css(".x { /* comment */ background: url(x); }")


def test_size_limit_is_4kb() -> None:
    with pytest.raises(CssSanitizerError, match="4 КБ"):
        sanitize_css(".x { color: red; }" + " " * 4096)


def test_empty_css_is_rejected() -> None:
    with pytest.raises(CssSanitizerError):
        sanitize_css("   /* only comment */ ")
