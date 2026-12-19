#!/usr/bin/env python3
"""Unit tests for scripts/week.py pure helpers (no clipboard, network, or Chrome)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from week import (
    build_week_steps,
    check_raw_file_writable,
    open_presenter_view,
    parse_date,
    paths_for_date,
    presenter_extension_url,
    read_presenter_extension_id,
    validate_raw_content,
)


SAMPLE_RAW = """
<HEADLINES>
https://example.com/one
https://example.com/two
"search topic"
"""


def test_parse_date_defaults_to_today():
    today = date(2026, 11, 5)
    assert parse_date(None, today=today) == today


def test_parse_date_parses_iso():
    assert parse_date("2026-11-05") == date(2026, 11, 5)


def test_parse_date_rejects_bad_format():
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        parse_date("11-05-2026")


def test_paths_for_date(tmp_path: Path):
    paths = paths_for_date(date(2026, 11, 5), repo_root=tmp_path)
    assert paths.date_str == "2026-11-05"
    assert paths.raw_file == tmp_path / "RAW_LINKS" / "2026-11-05"
    assert paths.weekly_file == tmp_path / "weekly-links" / "2026-11-05-links.md"


def test_validate_raw_content_counts_urls_and_searches():
    url_count, search_count = validate_raw_content(SAMPLE_RAW)
    assert url_count == 2
    assert search_count == 1


def test_validate_raw_content_refuses_empty():
    with pytest.raises(ValueError, match="No URLs"):
        validate_raw_content("just some notes\n\"topic only\"\n")


def test_check_raw_file_writable_refuses_existing(tmp_path: Path):
    raw = tmp_path / "2026-11-05"
    raw.write_text(SAMPLE_RAW, encoding="utf-8")
    with pytest.raises(FileExistsError, match="already exists"):
        check_raw_file_writable(raw, force=False)


def test_check_raw_file_writable_allows_force(tmp_path: Path):
    raw = tmp_path / "2026-11-05"
    raw.write_text(SAMPLE_RAW, encoding="utf-8")
    check_raw_file_writable(raw, force=True)


def test_check_raw_file_writable_allows_missing(tmp_path: Path):
    check_raw_file_writable(tmp_path / "missing", force=False)


def test_week_doc_describes_long_live_show():
    import week

    doc = week.__doc__ or ""
    assert "70" in doc and "90" in doc
    assert "SHOW" in doc


def test_build_week_steps_order_includes_brief_and_order(tmp_path: Path):
    paths = paths_for_date(date(2026, 12, 10), repo_root=tmp_path)
    steps = build_week_steps(
        paths,
        python="python",
        no_chrome=False,
        heuristic=True,
        refresh_order=True,
        script_dir=tmp_path / "scripts",
    )
    names = [Path(cmd[1]).name for cmd in steps]
    assert names == [
        "brief_week.py",
        "order_week.py",
        "build_presenter.py",
        "raw_links_to_weekly.py",
        "hybrid_workflow.py",
        "open_links_in_chrome.py",
    ]
    brief = steps[0]
    order = steps[1]
    chrome = steps[5]
    assert "--heuristic" in brief
    assert "--verbose" in brief
    assert "--heuristic" in order
    assert "--refresh-order" in order
    assert "--until-also" in chrome
    assert chrome[chrome.index("--delay") + 1 : chrome.index("--delay") + 3] == [
        "3",
        "8",
    ]


def test_build_week_steps_omits_chrome_when_requested(tmp_path: Path):
    paths = paths_for_date(date(2026, 12, 10), repo_root=tmp_path)
    steps = build_week_steps(
        paths,
        python="python",
        no_chrome=True,
        script_dir=tmp_path / "scripts",
    )
    names = [Path(cmd[1]).name for cmd in steps]
    assert "open_links_in_chrome.py" not in names
    assert names[0] == "brief_week.py"
    assert "--verbose" in steps[0]
    assert names[1] == "order_week.py"
    assert names[2] == "build_presenter.py"


def test_presenter_extension_url_and_config(tmp_path: Path):
    assert (
        presenter_extension_url("abcdef")
        == "chrome-extension://abcdef/presenter.html"
    )
    missing = tmp_path / ".presenter-extension-id"
    assert read_presenter_extension_id(missing) is None
    missing.write_text("  abc123  \n", encoding="utf-8")
    assert read_presenter_extension_id(missing) == "abc123"


def test_open_presenter_view_requires_extension_id(tmp_path: Path):
    ok, msg = open_presenter_view(
        date_str="2026-12-10",
        dry_run=True,
        config_path=tmp_path / "missing-id",
    )
    assert ok is False
    assert "office-hours-presenter" in msg
    assert "presenter-extension-id" in msg


def test_open_presenter_view_dry_run_with_id(tmp_path: Path):
    config = tmp_path / ".presenter-extension-id"
    config.write_text("extid123", encoding="utf-8")
    ok, msg = open_presenter_view(
        date_str="2026-12-10",
        dry_run=True,
        config_path=config,
    )
    assert ok is True
    assert "chrome-extension://extid123/presenter.html?date=2026-12-10" in msg
