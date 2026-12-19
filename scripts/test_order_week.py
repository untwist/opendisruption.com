#!/usr/bin/env python3
"""Tests for scripts/order_week.py (no network)."""

from __future__ import annotations

from pathlib import Path

from brief_week import BriefResult, render_rundown
from brief_week import parse_rundown
from order_week import (
    ALSO_SENTINEL,
    OrderDecision,
    OrderLink,
    apply_decisions,
    backup_full,
    build_order_prompt,
    canonical_url_key,
    dedupe_links,
    enforce_show_band,
    heuristic_decisions,
    links_from_rundown,
    parse_order_response,
    reorder_rundown,
    resolve_show_target,
    rewrite_raw_links,
    rewrite_show_only,
    run_order,
    should_skip_order,
)


SAMPLE_SCRIPT = (
    "This is a spoken script long enough for the office hours rundown "
    "and covers the main facts from the source without inventing claims."
)


def _brief(
    *,
    item_id: str,
    url: str,
    section: str,
    headline: str,
    script: str = SAMPLE_SCRIPT,
) -> BriefResult:
    return BriefResult(
        id=item_id,
        url=url,
        section=section,
        status="ok",
        headline=headline,
        script=script,
    )


def test_canonical_url_key_collapses_x_tracking():
    a = "https://x.com/openai/status/111?s=20"
    b = "https://x.com/openai/status/111?a=abc&s=46"
    assert canonical_url_key(a) == canonical_url_key(b) == "x:111"


def test_dedupe_links_keeps_longer_script():
    short = OrderLink(
        id="x-111",
        section="HEADLINES",
        url="https://x.com/openai/status/111?s=20",
        headline="Short",
        script="short",
        status="ok",
    )
    long = OrderLink(
        id="x-111b",
        section="HEADLINES",
        url="https://x.com/openai/status/111?a=zz",
        headline="Longer headline",
        script=SAMPLE_SCRIPT,
        status="ok",
    )
    kept, collapsed = dedupe_links([short, long])
    assert len(kept) == 1
    assert kept[0].script == SAMPLE_SCRIPT
    assert kept[0].headline == "Longer headline"
    assert len(collapsed) == 1


def _link(item_id: str, section: str = "HEADLINES") -> OrderLink:
    return OrderLink(
        id=item_id,
        section=section,
        url=f"https://example.com/{item_id}",
        headline=item_id,
        script=SAMPLE_SCRIPT,
        status="ok",
    )


def test_resolve_show_target_small_pile_is_all_show():
    assert resolve_show_target(12) == 12
    assert resolve_show_target(50) == 50
    assert resolve_show_target(90) == 90
    assert resolve_show_target(97) == 80
    assert resolve_show_target(100, target=40) == 70
    assert resolve_show_target(100, target=95) == 90


def test_build_order_prompt_targets_community_show_band():
    links = [_link(f"item-{i}") for i in range(97)]
    prompt = build_order_prompt(links, show_target=80)
    assert "students" in prompt.lower()
    assert "Open Disruption community" in prompt
    assert "70" in prompt and "90" in prompt
    assert "80" in prompt
    assert '"rank"' in prompt


def test_enforce_show_band_lifts_short_model_cut():
    links = [_link(f"item-{i}", "HEADLINES" if i < 60 else "GRAPHICS") for i in range(97)]
    decisions = [
        OrderDecision(
            id=link.id,
            bucket="SHOW" if i < 22 else "ALSO",
            cluster="Story",
            rank=i + 1,
        )
        for i, link in enumerate(links)
    ]
    enforced = enforce_show_band(links, decisions, show_target=80)
    show_ids = [d.id for d in enforced if d.bucket == "SHOW"]
    assert 70 <= len(show_ids) <= 90
    assert len(show_ids) == 80
    # Strongest ALSO items are the ones promoted.
    assert "item-22" in show_ids
    assert "item-96" not in show_ids


def test_enforce_show_band_keeps_every_link_when_pile_fits():
    links = [_link(f"item-{i}") for i in range(85)]
    decisions = [
        OrderDecision(id=link.id, bucket="ALSO", cluster="Story", rank=i + 1)
        for i, link in enumerate(links)
    ]
    enforced = enforce_show_band(links, decisions)
    assert all(d.bucket == "SHOW" for d in enforced)


def test_parse_order_response_reads_rank():
    links = [_link("a"), _link("b")]
    decisions = parse_order_response(
        {
            "items": [
                {"id": "a", "bucket": "SHOW", "cluster": "Lead", "role": "keep", "rank": 1},
                {"id": "b", "bucket": "ALSO", "cluster": "Lead", "role": "pair", "rank": 40},
            ]
        },
        links,
    )
    by_id = {d.id: d for d in decisions}
    assert by_id["a"].rank == 1
    assert by_id["b"].rank == 40


def test_rewrite_raw_links_inserts_also_and_preserves_notes():
    show = [
        OrderLink(
            id="a",
            section="HEADLINES",
            url="https://example.com/a",
            headline="A",
            script=SAMPLE_SCRIPT,
            status="ok",
            note="Google AI paper released",
        ),
        OrderLink(
            id="b",
            section="GRAPHICS",
            url="https://example.com/b",
            headline="B",
            script=SAMPLE_SCRIPT,
            status="ok",
        ),
    ]
    also = [
        OrderLink(
            id="c",
            section="HEADLINES",
            url="https://example.com/c",
            headline="C",
            script=SAMPLE_SCRIPT,
            status="ok",
        ),
    ]
    text = rewrite_raw_links(show, also, section_order=["HEADLINES", "GRAPHICS"])
    assert ALSO_SENTINEL in text
    show_part, also_part = text.split(ALSO_SENTINEL, 1)
    assert "https://example.com/a" in show_part
    assert "Google AI paper released" in show_part
    assert "https://example.com/b" in show_part
    assert "https://example.com/c" in also_part
    assert "https://example.com/c" not in show_part
    show_only = rewrite_show_only(show, section_order=["HEADLINES", "GRAPHICS"])
    assert ALSO_SENTINEL not in show_only
    assert "https://example.com/a" in show_only


def test_reorder_rundown_follows_show_then_also():
    briefs = [
        _brief(
            item_id="item-1",
            url="https://example.com/one",
            section="HEADLINES",
            headline="One",
        ),
        _brief(
            item_id="item-2",
            url="https://example.com/two",
            section="HEADLINES",
            headline="Two",
        ),
        _brief(
            item_id="item-3",
            url="https://example.com/three",
            section="GRAPHICS",
            headline="Three",
        ),
    ]
    markdown = render_rundown(briefs, date_str="2026-12-10")
    show = [
        OrderLink(
            id="item-2",
            section="HEADLINES",
            url="https://example.com/two",
            headline="Two",
            script=SAMPLE_SCRIPT,
            status="ok",
        ),
        OrderLink(
            id="item-3",
            section="GRAPHICS",
            url="https://example.com/three",
            headline="Three",
            script=SAMPLE_SCRIPT,
            status="ok",
        ),
    ]
    also = [
        OrderLink(
            id="item-1",
            section="HEADLINES",
            url="https://example.com/one",
            headline="One",
            script=SAMPLE_SCRIPT,
            status="ok",
        ),
    ]
    reordered = reorder_rundown(
        markdown, show=show, also=also, date_str="2026-12-10"
    )
    # Link order in file: two, three, one
    positions = [
        reordered.index("https://example.com/two"),
        reordered.index("https://example.com/three"),
        reordered.index("https://example.com/one"),
    ]
    assert positions == sorted(positions)
    assert "Hand" not in reordered  # scripts preserved from original
    assert SAMPLE_SCRIPT in reordered
    assert "## [also] Also this week" in reordered
    records = parse_rundown(reordered)
    assert all(r.kind != "also" for r in records)
    assert [r.url for r in records if r.kind == "link"] == [
        "https://example.com/two",
        "https://example.com/three",
        "https://example.com/one",
    ]


def test_reorder_rundown_groups_also_by_section():
    briefs = [
        _brief(item_id="h1", url="https://example.com/h1", section="HEADLINES", headline="H1"),
        _brief(item_id="h2", url="https://example.com/h2", section="HEADLINES", headline="H2"),
        _brief(item_id="l1", url="https://example.com/l1", section="LLMs", headline="L1"),
        _brief(item_id="h3", url="https://example.com/h3", section="HEADLINES", headline="H3"),
    ]
    markdown = render_rundown(briefs, date_str="2026-12-19")
    show = [
        OrderLink(
            id="h1",
            section="HEADLINES",
            url="https://example.com/h1",
            headline="H1",
            script=SAMPLE_SCRIPT,
            status="ok",
        )
    ]
    also = [
        OrderLink(
            id="h2",
            section="HEADLINES",
            url="https://example.com/h2",
            headline="H2",
            script=SAMPLE_SCRIPT,
            status="ok",
        ),
        OrderLink(
            id="l1",
            section="LLMs",
            url="https://example.com/l1",
            headline="L1",
            script=SAMPLE_SCRIPT,
            status="ok",
        ),
        OrderLink(
            id="h3",
            section="HEADLINES",
            url="https://example.com/h3",
            headline="H3",
            script=SAMPLE_SCRIPT,
            status="ok",
        ),
    ]
    reordered = reorder_rundown(
        markdown, show=show, also=also, date_str="2026-12-19"
    )
    also_part = reordered.split("## [also] Also this week", 1)[1]
    also_sections = [
        line for line in also_part.splitlines() if line.startswith("## [section]")
    ]
    assert also_sections == [
        "## [section] HEADLINES {#section-headlines}",
        "## [section] LLMs {#section-llms}",
    ]
    assert also_part.index("https://example.com/h2") < also_part.index(
        "https://example.com/h3"
    )
    assert also_part.index("https://example.com/h3") < also_part.index(
        "https://example.com/l1"
    )


def test_parse_order_response_fills_missing_as_also():
    links = [
        OrderLink(
            id="a",
            section="HEADLINES",
            url="https://example.com/a",
            headline="A",
            script="x",
            status="ok",
        ),
        OrderLink(
            id="b",
            section="HEADLINES",
            url="https://example.com/b",
            headline="B",
            script="y",
            status="ok",
        ),
    ]
    decisions = parse_order_response(
        {"items": [{"id": "a", "bucket": "SHOW", "cluster": "Lead", "role": "keep"}]},
        links,
    )
    by_id = {d.id: d for d in decisions}
    assert by_id["a"].bucket == "SHOW"
    assert by_id["b"].bucket == "ALSO"


def test_apply_decisions_orders_show_before_also():
    links = [
        OrderLink(
            id="a",
            section="HEADLINES",
            url="https://example.com/a",
            headline="A",
            script="x",
            status="ok",
        ),
        OrderLink(
            id="b",
            section="HEADLINES",
            url="https://example.com/b",
            headline="B",
            script="y",
            status="ok",
        ),
    ]
    decisions = [
        OrderDecision(id="b", bucket="SHOW", cluster="Lead"),
        OrderDecision(id="a", bucket="ALSO", cluster="Lead"),
    ]
    show, also, _ = apply_decisions(links, decisions)
    assert [x.id for x in show] == ["b"]
    assert [x.id for x in also] == ["a"]


def test_should_skip_order_when_also_and_order_exist(tmp_path: Path):
    order = tmp_path / "2026-12-10-order.md"
    order.write_text("# order\n", encoding="utf-8")
    raw = f"<HEADLINES>\nhttps://example.com/a\n\n{ALSO_SENTINEL}\n"
    assert should_skip_order(raw, order, refresh=False) is True
    assert should_skip_order(raw, order, refresh=True) is False
    assert should_skip_order("<HEADLINES>\nhttps://example.com/a\n", order, refresh=False) is False


def test_run_order_heuristic_end_to_end(tmp_path: Path):
    raw_dir = tmp_path / "RAW_LINKS"
    weekly = tmp_path / "weekly-links"
    raw_dir.mkdir()
    weekly.mkdir()
    date_str = "2026-12-10"
    raw_path = raw_dir / date_str

    raw_path.write_text(
        """<HEADLINES>
note before a
https://x.com/openai/status/111?s=20
https://x.com/openai/status/111?a=dup
https://example.com/keep-me
</HEADLINES>

<GRAPHICS>
https://example.com/graphic
</GRAPHICS>
""",
        encoding="utf-8",
    )

    briefs = [
        _brief(
            item_id="x-111",
            url="https://x.com/openai/status/111?s=20",
            section="HEADLINES",
            headline="OpenAI post",
            script=SAMPLE_SCRIPT + " longer survivor script for the duplicate.",
        ),
        _brief(
            item_id="item-1-keep-me",
            url="https://example.com/keep-me",
            section="HEADLINES",
            headline="Keep me",
        ),
        _brief(
            item_id="item-2-graphic",
            url="https://example.com/graphic",
            section="GRAPHICS",
            headline="Graphic",
        ),
    ]
    # Rundown still has the duplicate as a separate block to exercise collapse.
    briefs_with_dup = briefs + [
        _brief(
            item_id="x-111-dup",
            url="https://x.com/openai/status/111?a=dup",
            section="HEADLINES",
            headline="Dup short",
            script="short",
        )
    ]
    (weekly / f"{date_str}-rundown.md").write_text(
        render_rundown(briefs_with_dup, date_str=date_str),
        encoding="utf-8",
    )

    result = run_order(
        raw_path=raw_path,
        weekly_dir=weekly,
        date_str=date_str,
        heuristic=True,
        show_target=30,
    )

    assert result.skipped_triage is True
    assert len(result.collapsed) == 1
    assert (raw_dir / f"{date_str}.full").is_file()
    assert (raw_dir / f"{date_str}.show").is_file()
    assert (weekly / f"{date_str}-order.md").is_file()

    new_raw = raw_path.read_text(encoding="utf-8")
    assert ALSO_SENTINEL in new_raw
    # Small pile → all SHOW; ALSO block may be empty of URLs but sentinel present.
    assert "https://example.com/keep-me" in new_raw
    assert "note before a" in new_raw
    # Duplicate tracking variant collapsed out of the rewrite.
    assert new_raw.count("status/111") == 1

    rundown = (weekly / f"{date_str}-rundown.md").read_text(encoding="utf-8")
    assert rundown.count("## [link]") == 3  # duplicate collapsed
    assert "longer survivor script" in rundown

    # Idempotent skip on second run without refresh.
    second = run_order(
        raw_path=raw_path,
        weekly_dir=weekly,
        date_str=date_str,
        heuristic=True,
    )
    assert "Skipped order" in second.summary_line


def test_run_order_prints_progress_before_triage(tmp_path: Path, capsys):
    raw_dir = tmp_path / "RAW_LINKS"
    weekly = tmp_path / "weekly-links"
    raw_dir.mkdir()
    weekly.mkdir()
    date_str = "2026-12-19"
    raw_path = raw_dir / date_str
    raw_path.write_text(
        "<HEADLINES>\nhttps://example.com/keep-me\n",
        encoding="utf-8",
    )
    (weekly / f"{date_str}-rundown.md").write_text(
        render_rundown(
            [
                _brief(
                    item_id="item-1-keep-me",
                    url="https://example.com/keep-me",
                    section="HEADLINES",
                    headline="Keep me",
                )
            ],
            date_str=date_str,
        ),
        encoding="utf-8",
    )

    run_order(
        raw_path=raw_path,
        weekly_dir=weekly,
        date_str=date_str,
        heuristic=True,
        show_target=30,
    )

    out = capsys.readouterr().out
    assert "Ordering" in out
    assert "1 link" in out
    assert "heuristic" in out.lower()


def test_backup_full_uses_name_not_suffix(tmp_path: Path):
    raw = tmp_path / "2026-12-10"
    raw.write_text("hello\n", encoding="utf-8")
    full = backup_full(raw)
    assert full.name == "2026-12-10.full"
    assert full.read_text(encoding="utf-8") == "hello\n"


def test_backup_full_keeps_original_pile_on_refresh(tmp_path: Path):
    raw = tmp_path / "2026-12-19"
    raw.write_text(f"<HEADLINES>\nhttps://example.com/a\n\n{ALSO_SENTINEL}\n", encoding="utf-8")
    full = tmp_path / "2026-12-19.full"
    full.write_text("<HEADLINES>\nhttps://example.com/original\n", encoding="utf-8")
    backup_full(raw)
    assert "original" in full.read_text(encoding="utf-8")
    assert ALSO_SENTINEL not in full.read_text(encoding="utf-8")


def test_links_from_rundown_and_heuristic_decisions():
    md = render_rundown(
        [
            _brief(
                item_id="a",
                url="https://example.com/a",
                section="HEADLINES",
                headline="A",
            )
        ],
        date_str="2026-12-10",
    )
    links = links_from_rundown(md)
    assert len(links) == 1
    decisions = heuristic_decisions(links, show_target=30)
    assert decisions[0].bucket == "SHOW"


def test_heuristic_decisions_keeps_every_section_in_show():
    """Model-down must not slice the first N links and wipe later sections."""
    links = [
        OrderLink(
            id=f"h-{i}",
            section="HEADLINES",
            url=f"https://example.com/h{i}",
            headline=f"H{i}",
            script="x",
            status="ok",
        )
        for i in range(25)
    ] + [
        OrderLink(
            id=f"g-{i}",
            section="GRAPHICS",
            url=f"https://example.com/g{i}",
            headline=f"G{i}",
            script="x",
            status="ok",
        )
        for i in range(10)
    ] + [
        OrderLink(
            id="labor-1",
            section="LABOR",
            url="https://example.com/labor",
            headline="Labor",
            script="x",
            status="ok",
        )
    ]
    decisions = heuristic_decisions(links, show_target=30)
    assert all(d.bucket == "SHOW" for d in decisions)
    assert len(decisions) == 36
