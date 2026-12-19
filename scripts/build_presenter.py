#!/usr/bin/env python3
"""Build weekly-links/YYYY-MM-DD-presenter.json from rundown + SHOW tab order."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from brief_week import parse_rundown, section_anchor_id, urls_match_for_presenter
from open_links_in_chrome import (
    SLIDES_DIR,
    categories_match,
    content_until_also,
    find_slide_for_category,
    parse_category_line,
    parse_raw_links_with_categories,
    thank_you_slide_uri,
    with_thank_you_slide,
)
from presenter_templates import (
    THANK_YOU_ID,
    THANK_YOU_TITLE,
    section_intro_script,
    thank_you_script,
)

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
WEEKLY_DIR = REPO_ROOT / "weekly-links"
RAW_LINKS_DIR = REPO_ROOT / "RAW_LINKS"


def _path_from_file_uri(uri: str) -> Path | None:
    parsed = urlparse(uri)
    if parsed.scheme != "file":
        return None
    return Path(unquote(parsed.path))


def _is_thank_you_uri(url: str, thank_you_uri: str | None) -> bool:
    if thank_you_uri and url == thank_you_uri:
        return True
    path = _path_from_file_uri(url)
    if path is None:
        return False
    stem = "".join(c for c in path.stem.lower() if c.isalnum())
    return stem.startswith("thankyou")


def _script_for_section(section_scripts: dict[str, str], section: str) -> str:
    for name, script in section_scripts.items():
        if categories_match(name, section):
            return script or section_intro_script(section)
    return section_intro_script(section)


def _link_record_for_url(link_records: list[Any], url: str):
    for record in link_records:
        if record.url and urls_match_for_presenter(record.url, url):
            return record
    return None


def _file_uris_match(a: str, b: str) -> bool:
    pa = _path_from_file_uri(a)
    pb = _path_from_file_uri(b)
    if pa is None or pb is None:
        return a == b
    try:
        return pa.resolve() == pb.resolve()
    except OSError:
        return pa == pb


def show_section_names(raw_content: str) -> list[str]:
    """Section tag names in SHOW RAW_LINKS order (sections that contain links)."""
    names: list[str] = []
    current: str | None = None
    has_items = False
    for line in raw_content.splitlines():
        line = line.strip()
        category_name, is_closing = parse_category_line(line)
        if category_name is not None:
            if is_closing:
                if current and categories_match(current, category_name) and has_items:
                    names.append(current)
                current = None
                has_items = False
                continue
            if current and has_items:
                names.append(current)
            current = category_name
            has_items = False
            continue
        if not line or line.lower() in ("xx", "---"):
            continue
        if (line.startswith("http://") or line.startswith("https://")) or (
            line.startswith('"') and line.endswith('"') and len(line) > 2
        ):
            has_items = True
    if current and has_items:
        names.append(current)
    return names


def section_name_for_slide_uri(
    url: str,
    *,
    section_names: list[str],
    slides_dir: Path,
) -> str | None:
    """Map a section title-card file:// URI back to its RAW_LINKS section name."""
    for name in section_names:
        path = find_slide_for_category(name, slides_dir)
        if path is not None and _file_uris_match(path.resolve().as_uri(), url):
            return name
    return None


def build_presenter_deck(
    *,
    raw_content: str,
    rundown_markdown: str,
    date_str: str,
    slides_dir: Path | None = None,
    until_also: bool = True,
) -> dict[str, Any]:
    """Build presenter JSON object matching SHOW Chrome tab order."""
    slides = slides_dir or SLIDES_DIR
    content = content_until_also(raw_content) if until_also else raw_content
    open_items, _ = parse_raw_links_with_categories(
        content,
        include_slides=True,
        slides_dir=slides,
    )
    open_items = with_thank_you_slide(
        open_items,
        include_slides=True,
        category_filter=None,
        slides_dir=slides,
    )
    thank_you_uri = thank_you_slide_uri(slides)
    raw_sections = show_section_names(content)

    records = parse_rundown(rundown_markdown)
    section_scripts = {
        r.section: r.script for r in records if r.kind == "section" and r.section
    }
    thank_record = next((r for r in records if r.kind == "thankyou"), None)
    thank_script = (
        thank_record.script
        if thank_record and thank_record.script
        else thank_you_script()
    )
    thank_title = (
        thank_record.headline
        if thank_record and thank_record.headline
        else THANK_YOU_TITLE
    )
    link_records = [r for r in records if r.kind == "link"]
    current_section: str | None = None

    items: list[dict[str, Any]] = []
    for url, typ in open_items:
        if typ == "slide":
            if _is_thank_you_uri(url, thank_you_uri):
                items.append(
                    {
                        "id": THANK_YOU_ID,
                        "kind": "thankyou",
                        "section": None,
                        "title": thank_title,
                        "url": url,
                        "script": thank_script,
                    }
                )
                continue

            section_name = section_name_for_slide_uri(
                url, section_names=raw_sections, slides_dir=slides
            )
            if section_name is None:
                # Fall back to PNG stem so the deck still advances.
                path = _path_from_file_uri(url)
                section_name = path.stem if path else "SECTION"
            current_section = section_name
            items.append(
                {
                    "id": section_anchor_id(section_name),
                    "kind": "section",
                    "section": section_name,
                    "title": section_name,
                    "url": url,
                    "script": _script_for_section(section_scripts, section_name),
                }
            )
            continue

        record = _link_record_for_url(link_records, url)
        section = record.section if record else current_section
        items.append(
            {
                "id": record.id if record else url,
                "kind": "link" if typ == "url" else "search",
                "section": section,
                "title": (record.headline if record and record.headline else url),
                "url": record.url if record and record.url else url,
                "script": record.script if record else "",
            }
        )

    if not any(item["kind"] == "thankyou" for item in items):
        items.append(
            {
                "id": THANK_YOU_ID,
                "kind": "thankyou",
                "section": None,
                "title": thank_title,
                "url": thank_you_uri or "",
                "script": thank_script,
            }
        )

    return {"date": date_str, "version": 1, "items": items}


def write_presenter_json(
    *,
    weekly_dir: Path,
    date_str: str,
    raw_content: str,
    rundown_markdown: str,
    slides_dir: Path | None = None,
    until_also: bool = True,
) -> Path:
    """Write presenter.json and return its path."""
    weekly_dir.mkdir(parents=True, exist_ok=True)
    deck = build_presenter_deck(
        raw_content=raw_content,
        rundown_markdown=rundown_markdown,
        date_str=date_str,
        slides_dir=slides_dir,
        until_also=until_also,
    )
    path = weekly_dir / f"{date_str}-presenter.json"
    path.write_text(
        json.dumps(deck, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build office-hours presenter.json from rundown + RAW_LINKS."
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="RAW_LINKS file (default: RAW_LINKS/<date>)",
    )
    parser.add_argument(
        "--date",
        type=str,
        help="YYYY-MM-DD (default: derived from --input name)",
    )
    parser.add_argument(
        "--weekly-dir",
        type=Path,
        default=WEEKLY_DIR,
        help="Directory for rundown + presenter.json",
    )
    parser.add_argument(
        "--slides-dir",
        type=Path,
        default=SLIDES_DIR,
        help="SLIDES directory for section/Thank You PNG URIs",
    )
    args = parser.parse_args(argv)

    if args.input is None and not args.date:
        print("Error: provide --input and/or --date", file=sys.stderr)
        return 1

    raw_path = args.input
    date_str = args.date
    if raw_path is None:
        raw_path = RAW_LINKS_DIR / date_str
    else:
        raw_path = raw_path.expanduser()
        if not raw_path.is_absolute():
            raw_path = (Path.cwd() / raw_path).resolve()
        if date_str is None:
            date_str = raw_path.name

    if not raw_path.is_file():
        print(f"Error: RAW_LINKS not found: {raw_path}", file=sys.stderr)
        return 1

    weekly_dir = args.weekly_dir
    if not weekly_dir.is_absolute():
        weekly_dir = (Path.cwd() / weekly_dir).resolve()
    rundown_path = weekly_dir / f"{date_str}-rundown.md"
    if not rundown_path.is_file():
        print(f"Error: rundown not found: {rundown_path}", file=sys.stderr)
        return 1

    path = write_presenter_json(
        weekly_dir=weekly_dir,
        date_str=date_str,
        raw_content=raw_path.read_text(encoding="utf-8"),
        rundown_markdown=rundown_path.read_text(encoding="utf-8"),
        slides_dir=args.slides_dir,
    )
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
