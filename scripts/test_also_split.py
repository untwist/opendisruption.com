#!/usr/bin/env python3
"""Tests for <<ALSO>> show/also split through RAW → weekly → format rewrite."""

from __future__ import annotations

from pathlib import Path

from format_urls import extract_show_and_also_urls_from_weekly, extract_urls_from_section
from open_links_in_chrome import content_until_also
from raw_links_to_weekly import (
    ALSO_SECTION_HEADER,
    SHOW_SECTION_HEADER,
    build_links_section,
    extract_show_and_also_urls,
    replace_links_section,
)
from brief_week import parse_brief_items


SAMPLE_TEMPLATE = """# Open Disruption — Weekly AI News Links
**Date:** December 03, 2026

---

## Links from Office Hours
*Presented in the order they were discussed during the episode*

- https://example.com/old

---

## Archive
You can find previous weeks here.
"""

RAW_WITH_ALSO = """
<HEADLINES>
https://example.com/show-a
https://example.com/show-b
</HEADLINES>

<<ALSO>>

<HEADLINES>
https://example.com/also-a
</HEADLINES>

<GRAPHICS>
https://example.com/also-b
</GRAPHICS>
"""

RAW_WITHOUT_ALSO = """
<HEADLINES>
https://example.com/one
https://example.com/two
</HEADLINES>
"""


def test_extract_show_and_also_urls_splits_on_sentinel():
    show, also = extract_show_and_also_urls(RAW_WITH_ALSO)
    assert show == [
        "https://example.com/show-a",
        "https://example.com/show-b",
    ]
    assert also == [
        "https://example.com/also-a",
        "https://example.com/also-b",
    ]


def test_extract_without_sentinel_keeps_single_list():
    show, also = extract_show_and_also_urls(RAW_WITHOUT_ALSO)
    assert show == ["https://example.com/one", "https://example.com/two"]
    assert also == []


def test_build_and_replace_emits_two_headings():
    section = build_links_section(
        ["https://example.com/show-a"],
        also_urls=["https://example.com/also-a"],
    )
    assert SHOW_SECTION_HEADER in section
    assert ALSO_SECTION_HEADER in section
    assert section.index(SHOW_SECTION_HEADER) < section.index(ALSO_SECTION_HEADER)

    result = replace_links_section(
        SAMPLE_TEMPLATE,
        ["https://example.com/show-a"],
        also_urls=["https://example.com/also-a"],
    )
    assert "## Also this week" in result
    assert "https://example.com/show-a" in result
    assert "https://example.com/also-a" in result
    assert "https://example.com/old" not in result
    # Archive still present after Also
    assert result.index("## Also this week") < result.index("## Archive")


def test_replace_without_also_stays_one_section():
    result = replace_links_section(
        SAMPLE_TEMPLATE,
        ["https://example.com/one", "https://example.com/two"],
    )
    assert "## Also this week" not in result
    assert "https://example.com/one" in result
    show, also = extract_show_and_also_urls_from_weekly(result)
    assert show == ["https://example.com/one", "https://example.com/two"]
    assert also == []


def test_weekly_extract_and_flat_list_survive_two_sections():
    weekly = build_links_section(
        ["https://example.com/show-a"],
        also_urls=["https://example.com/also-a"],
    )
    doc = SAMPLE_TEMPLATE.replace(
        "## Links from Office Hours\n*Presented in the order they were discussed during the episode*\n\n- https://example.com/old",
        weekly,
    )
    show, also = extract_show_and_also_urls_from_weekly(doc)
    assert show == ["https://example.com/show-a"]
    assert also == ["https://example.com/also-a"]
    assert extract_urls_from_section(doc) == [
        "https://example.com/show-a",
        "https://example.com/also-a",
    ]

    # Simulate hybrid rewrite: replace with formatted bullets, keep both headings
    rewritten = replace_links_section(
        doc,
        show,
        also_urls=also,
    )
    show2, also2 = extract_show_and_also_urls_from_weekly(rewritten)
    assert show2 == show
    assert also2 == also
    assert "## Also this week" in rewritten


def test_content_until_also_stops_at_sentinel():
    clipped = content_until_also(RAW_WITH_ALSO)
    assert "https://example.com/show-a" in clipped
    assert "https://example.com/also-a" not in clipped
    assert "<<ALSO>>" not in clipped


def test_parse_brief_items_ignores_also_sentinel():
    items = parse_brief_items(RAW_WITH_ALSO)
    urls = [i.url for i in items]
    assert "https://example.com/show-a" in urls
    assert "https://example.com/also-a" in urls
    # Sentinel must not become a curator note on the next URL
    also_item = next(i for i in items if i.url == "https://example.com/also-a")
    assert also_item.note is None


def test_weekly_line_prefers_href_over_title_urls():
    from format_urls import extract_urls_from_weekly_line

    line = (
        '- <a href="https://x.com/magiai_hq/status/1" target="_blank">'
        "MAGI-2 by https://t.co/klgfIeP01U is here</a>"
    )
    assert extract_urls_from_weekly_line(line) == [
        "https://x.com/magiai_hq/status/1"
    ]
