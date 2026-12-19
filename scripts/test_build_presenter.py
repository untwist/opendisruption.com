#!/usr/bin/env python3
"""Tests for presenter.json builder and rundown section/thank-you scripts."""

from __future__ import annotations

from pathlib import Path

from brief_week import parse_rundown, render_rundown, BriefResult
from build_presenter import build_presenter_deck, write_presenter_json
from presenter_templates import section_intro_script, thank_you_script


SAMPLE_SCRIPT = (
    "This is a spoken script long enough for the office hours rundown "
    "teleprompter copy used in unit tests."
)


def _brief(item_id: str, url: str, section: str) -> BriefResult:
    return BriefResult(
        id=item_id,
        url=url,
        section=section,
        status="ok",
        headline=f"Headline for {item_id}",
        script=SAMPLE_SCRIPT,
        note=None,
    )


def test_render_rundown_includes_templated_section_and_thank_you_scripts():
    markdown = render_rundown(
        [
            _brief("a1", "https://example.com/a", "HEADLINES"),
            _brief("b1", "https://example.com/b", "LLMS"),
        ],
        date_str="2026-12-10",
    )
    records = parse_rundown(markdown)
    sections = [r for r in records if r.kind == "section"]
    assert len(sections) == 2
    assert sections[0].script == section_intro_script("HEADLINES")
    assert sections[1].script == section_intro_script("LLMS")
    thank = [r for r in records if r.kind == "thankyou"]
    assert len(thank) == 1
    assert thank[0].id == "thank-you"
    assert thank[0].script == thank_you_script()


def test_parse_rundown_preserves_hand_edited_section_script():
    markdown = render_rundown(
        [_brief("a1", "https://example.com/a", "HEADLINES")],
        date_str="2026-12-10",
    )
    edited = markdown.replace(
        section_intro_script("HEADLINES"),
        "Custom intro for headlines on air.",
    )
    records = parse_rundown(edited)
    section = next(r for r in records if r.kind == "section")
    assert section.script == "Custom intro for headlines on air."


def test_render_rundown_keeps_provided_section_scripts():
    markdown = render_rundown(
        [_brief("a1", "https://example.com/a", "HEADLINES")],
        date_str="2026-12-10",
        section_scripts={"HEADLINES": "Keep this custom intro."},
        thank_you_script_text="Custom closer.",
    )
    records = parse_rundown(markdown)
    assert next(r for r in records if r.kind == "section").script == (
        "Keep this custom intro."
    )
    assert next(r for r in records if r.kind == "thankyou").script == "Custom closer."


def test_build_presenter_deck_matches_show_order_with_slides(tmp_path: Path):
    slides = tmp_path / "SLIDES"
    slides.mkdir()
    (slides / "Headlines.png").write_bytes(b"png")
    (slides / "LLMs and Models.png").write_bytes(b"png")
    (slides / "Thank You.png").write_bytes(b"png")

    raw = """<HEADLINES>
https://example.com/a
</HEADLINES>
<LLMs>
https://example.com/b
</LLMs>
"""
    rundown = render_rundown(
        [
            _brief("a1", "https://example.com/a", "HEADLINES"),
            _brief("b1", "https://example.com/b", "LLMs"),
        ],
        date_str="2026-12-10",
    )
    deck = build_presenter_deck(
        raw_content=raw,
        rundown_markdown=rundown,
        date_str="2026-12-10",
        slides_dir=slides,
        until_also=True,
    )
    assert deck["date"] == "2026-12-10"
    assert deck["version"] == 1
    kinds = [item["kind"] for item in deck["items"]]
    assert kinds == ["section", "link", "section", "link", "thankyou"]
    assert deck["items"][0]["title"] == "HEADLINES"
    assert deck["items"][0]["url"].startswith("file://")
    assert "Headlines" in deck["items"][0]["url"]
    assert deck["items"][1]["url"] == "https://example.com/a"
    assert deck["items"][1]["script"] == SAMPLE_SCRIPT
    assert deck["items"][-1]["id"] == "thank-you"
    assert deck["items"][-1]["script"] == thank_you_script()


def test_section_slide_label_follows_png_not_rundown_section_order(tmp_path: Path):
    """Rundown may list OTHER before GRAPHICS; Chrome still opens Graphics.png for GRAPHICS."""
    slides = tmp_path / "SLIDES"
    slides.mkdir()
    (slides / "Headlines.png").write_bytes(b"png")
    (slides / "Graphics.png").write_bytes(b"png")
    (slides / "Other Stuff.png").write_bytes(b"png")
    (slides / "Thank You.png").write_bytes(b"png")

    raw = """<HEADLINES>
https://example.com/a
</HEADLINES>
<GRAPHICS>
https://example.com/g
</GRAPHICS>
<OTHER>
https://example.com/o
</OTHER>
"""
    # Deliberately different section order than RAW (OTHER before GRAPHICS).
    rundown = render_rundown(
        [
            _brief("a1", "https://example.com/a", "HEADLINES"),
            _brief("o1", "https://example.com/o", "OTHER"),
            _brief("g1", "https://example.com/g", "GRAPHICS"),
        ],
        date_str="2026-12-10",
    )
    deck = build_presenter_deck(
        raw_content=raw,
        rundown_markdown=rundown,
        date_str="2026-12-10",
        slides_dir=slides,
        until_also=True,
    )
    section_items = [item for item in deck["items"] if item["kind"] == "section"]
    assert [item["title"] for item in section_items] == [
        "HEADLINES",
        "GRAPHICS",
        "OTHER",
    ]
    assert "Graphics" in section_items[1]["url"]
    assert "Other" in section_items[2]["url"]


def test_build_presenter_deck_skips_also_block(tmp_path: Path):
    slides = tmp_path / "SLIDES"
    slides.mkdir()
    (slides / "Headlines.png").write_bytes(b"png")
    (slides / "Thank You.png").write_bytes(b"png")

    raw = """<HEADLINES>
https://example.com/show
</HEADLINES>
<<ALSO>>
<HEADLINES>
https://example.com/also
</HEADLINES>
"""
    rundown = render_rundown(
        [
            _brief("show1", "https://example.com/show", "HEADLINES"),
            _brief("also1", "https://example.com/also", "HEADLINES"),
        ],
        date_str="2026-12-10",
    )
    deck = build_presenter_deck(
        raw_content=raw,
        rundown_markdown=rundown,
        date_str="2026-12-10",
        slides_dir=slides,
        until_also=True,
    )
    urls = [item["url"] for item in deck["items"] if item["kind"] == "link"]
    assert urls == ["https://example.com/show"]


def test_write_presenter_json(tmp_path: Path):
    slides = tmp_path / "SLIDES"
    slides.mkdir()
    (slides / "Headlines.png").write_bytes(b"png")
    (slides / "Thank You.png").write_bytes(b"png")
    weekly = tmp_path / "weekly-links"
    weekly.mkdir()
    raw = "<HEADLINES>\nhttps://example.com/a\n</HEADLINES>\n"
    rundown = render_rundown(
        [_brief("a1", "https://example.com/a", "HEADLINES")],
        date_str="2026-12-10",
    )
    path = write_presenter_json(
        weekly_dir=weekly,
        date_str="2026-12-10",
        raw_content=raw,
        rundown_markdown=rundown,
        slides_dir=slides,
    )
    assert path == weekly / "2026-12-10-presenter.json"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert '"version": 1' in text
    assert "https://example.com/a" in text
