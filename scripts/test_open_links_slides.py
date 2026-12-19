#!/usr/bin/env python3
"""Thank You slide is the last tab on a full office-hours Chrome open."""

from __future__ import annotations

from pathlib import Path

from open_links_in_chrome import (
    parse_raw_links_with_categories,
    with_thank_you_slide,
)

RAW = """
<HEADLINES>
https://example.com/a
</HEADLINES>

<GRAPHICS>
https://example.com/b
</GRAPHICS>
"""


def _slides(tmp_path: Path) -> Path:
    slides = tmp_path / "SLIDES"
    slides.mkdir()
    (slides / "Headlines.png").write_bytes(b"png")
    (slides / "Graphics.png").write_bytes(b"png")
    (slides / "Thank You.png").write_bytes(b"png")
    return slides


def _open(slides: Path, *, include_slides: bool, category: str | None = None):
    items, _topics = parse_raw_links_with_categories(
        RAW,
        category_filter=category,
        include_slides=include_slides,
        slides_dir=slides,
    )
    return with_thank_you_slide(
        items,
        include_slides=include_slides,
        category_filter=category,
        slides_dir=slides,
    )


def test_full_open_ends_with_thank_you(tmp_path: Path):
    items = _open(_slides(tmp_path), include_slides=True)
    assert items[-1][1] == "slide"
    assert items[-1][0].endswith("Thank%20You.png")
    # Section cards still lead their links; Thank You is not one of them.
    assert items[0][0].endswith("Headlines.png")
    assert items[1] == ("https://example.com/a", "url")
    assert items[-2] == ("https://example.com/b", "url")


def test_no_slides_skips_thank_you(tmp_path: Path):
    items = _open(_slides(tmp_path), include_slides=False)
    assert all(typ != "slide" for _, typ in items)
    assert items == [
        ("https://example.com/a", "url"),
        ("https://example.com/b", "url"),
    ]


def test_category_filter_skips_thank_you(tmp_path: Path):
    items = _open(_slides(tmp_path), include_slides=True, category="HEADLINES")
    assert items[-1] == ("https://example.com/a", "url")
    assert not any("Thank" in url for url, _typ in items)


def test_missing_thank_you_warns_and_keeps_links(tmp_path: Path, capsys):
    slides = _slides(tmp_path)
    (slides / "Thank You.png").unlink()
    items = _open(slides, include_slides=True)
    assert items[-1] == ("https://example.com/b", "url")
    err = capsys.readouterr().err
    assert "Thank You" in err
