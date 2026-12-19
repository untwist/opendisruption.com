#!/usr/bin/env python3
"""
Convert RAW_LINKS to weekly-links markdown format

Parses RAW_LINKS format and outputs weekly-links/YYYY-MM-DD-links.md
with raw URLs in the "Links from Office Hours" section. Run hybrid_workflow.py
afterward to format URLs and generate HTML.

Usage:
    python raw_links_to_weekly.py --input RAW_LINKS/2026-01-29 --date 2026-01-29
    python raw_links_to_weekly.py --input RAW_LINKS/2026-01-29  # date from filename
"""

import argparse
from datetime import datetime
from pathlib import Path

# Import parsing from open_links_in_chrome
from open_links_in_chrome import parse_raw_links_with_categories

WEEKLY_DIR = Path("weekly-links")
TEMPLATE_FILE = WEEKLY_DIR / "template.md"
DATE_FMT_FILE = "%Y-%m-%d"
DATE_FMT_DISPLAY = "%B %d, %Y"
ALSO_SENTINEL = "<<ALSO>>"
SHOW_SECTION_HEADER = "## Links from Office Hours"
ALSO_SECTION_HEADER = "## Also this week"
SHOW_SECTION_BLURB = (
    "*Presented in the order they were discussed during the episode*"
)
ALSO_SECTION_BLURB = "*In the pile, not covered live*"

DEFAULT_TEMPLATE = """#  Open Disruption — Weekly AI News Links
**Date:** {DISPLAY_DATE}  
**Episode:** Weekly Office Hours

Welcome to this week's curated list of the most important stories, research papers, threads, and tools in AI.

> Watch on YouTube: <a href="https://www.youtube.com/@toddbrous" target="_blank" rel="noopener noreferrer">Open Disruption channel</a>

---

## Links from Office Hours
*Presented in the order they were discussed during the episode*

{LINKS_PLACEHOLDER}

---

## Archive
You can find **all previous weeks** of curated AI news here:  
[Open Disruption Link Archive](https://opendisruption.com/weekly-links/)

---

*Curated by Todd Brous for [Open Disruption](https://opendisruption.com/)*  
*Follow for weekly deep dives into the future of AI.*
"""


def parse_args():
    parser = argparse.ArgumentParser(
        description="Convert RAW_LINKS to weekly-links markdown"
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to RAW_LINKS file (e.g. RAW_LINKS/2026-01-29)",
    )
    parser.add_argument(
        "--date",
        type=str,
        help="Date in YYYY-MM-DD (default: inferred from input filename)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview output without writing",
    )
    return parser.parse_args()


def split_raw_on_also(content: str) -> tuple[str, str | None]:
    """Split RAW_LINKS on <<ALSO>>. Returns (show_content, also_content_or_None)."""
    lines = content.splitlines()
    show_lines: list[str] = []
    also_lines: list[str] = []
    in_also = False
    for line in lines:
        if line.strip() == ALSO_SENTINEL:
            in_also = True
            continue
        if in_also:
            also_lines.append(line)
        else:
            show_lines.append(line)
    if not in_also:
        return content, None
    return "\n".join(show_lines) + "\n", "\n".join(also_lines) + "\n"


def extract_urls_only(content: str) -> list[str]:
    """Parse RAW_LINKS and return URLs only (no search terms)."""
    items, search_topics = parse_raw_links_with_categories(content)
    urls = [url for url, typ in items if typ == "url"]
    if search_topics:
        print(f"Topics to research (excluded from output): {', '.join(search_topics)}")
    return urls


def extract_show_and_also_urls(content: str) -> tuple[list[str], list[str]]:
    """Return (show_urls, also_urls). also_urls is empty when no <<ALSO>> sentinel."""
    show_content, also_content = split_raw_on_also(content)
    show_urls = extract_urls_only(show_content)
    also_urls = extract_urls_only(also_content) if also_content is not None else []
    return show_urls, also_urls


def _bullets(urls: list[str]) -> str:
    return "\n".join("- " + url for url in urls)


def build_links_section(urls: list[str], also_urls: list[str] | None = None) -> str:
    """Build the Links from Office Hours section, plus Also this week when present."""
    header = f"""{SHOW_SECTION_HEADER}
{SHOW_SECTION_BLURB}

"""
    body = header + _bullets(urls)
    if also_urls:
        body += f"""

{ALSO_SECTION_HEADER}
{ALSO_SECTION_BLURB}

{_bullets(also_urls)}"""
    return body


def load_template() -> str:
    """Load template from file or use default."""
    if TEMPLATE_FILE.exists():
        return TEMPLATE_FILE.read_text(encoding="utf-8")
    return DEFAULT_TEMPLATE


def _is_links_start(line: str) -> bool:
    stripped = line.strip()
    return (
        stripped.startswith(SHOW_SECTION_HEADER)
        or stripped.startswith("## AI Industry News")
        or "## 📰" in stripped
    )


def replace_links_section(
    content: str, urls: list[str], also_urls: list[str] | None = None
) -> str:
    """Replace the Links from Office Hours section (and Also this week, if any)."""
    new_section = build_links_section(urls, also_urls=also_urls)

    lines = content.split("\n")
    new_lines = []
    skip_until_archive = False
    replaced = False

    for line in lines:
        if _is_links_start(line):
            skip_until_archive = True
            replaced = True
            new_lines.append(new_section)
            continue
        if skip_until_archive:
            stripped = line.strip()
            # Skip through Links and Also this week until Archive (or next non-links H2).
            if stripped.startswith("## Archive"):
                skip_until_archive = False
                new_lines.append(line)
            elif stripped.startswith("## ") and not (
                stripped.startswith(SHOW_SECTION_HEADER)
                or stripped.startswith(ALSO_SECTION_HEADER)
                or stripped.startswith("## AI Industry News")
                or "## 📰" in stripped
            ):
                skip_until_archive = False
                new_lines.append(line)
            continue
        new_lines.append(line)

    if not replaced:
        raise ValueError("Could not find 'Links from Office Hours' section to replace")

    return "\n".join(new_lines)


def main():
    args = parse_args()

    if not args.input.exists():
        print(f"Error: File not found: {args.input}")
        return 1

    # Determine date
    if args.date:
        try:
            date_obj = datetime.strptime(args.date, DATE_FMT_FILE)
        except ValueError:
            print(f"Error: --date must be YYYY-MM-DD (e.g. 2026-01-29)")
            return 1
    else:
        # Infer from filename (e.g. 2026-01-29 or RAW_LINKS/2026-01-29)
        name = args.input.name
        try:
            date_obj = datetime.strptime(name, DATE_FMT_FILE)
        except ValueError:
            print(
                f"Error: Could not infer date from filename '{name}'. Use --date YYYY-MM-DD"
            )
            return 1

    content = args.input.read_text(encoding="utf-8")
    show_urls, also_urls = extract_show_and_also_urls(content)

    if not show_urls and not also_urls:
        print("No URLs found in RAW_LINKS.")
        return 1

    display_date = date_obj.strftime(DATE_FMT_DISPLAY)
    out_file = WEEKLY_DIR / f"{date_obj.strftime(DATE_FMT_FILE)}-links.md"

    if out_file.exists():
        existing = out_file.read_text(encoding="utf-8")
        result = replace_links_section(existing, show_urls, also_urls=also_urls or None)
    else:
        WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
        tpl = load_template()
        tpl = tpl.replace("[Month Day, Year]", display_date).replace(
            "{DISPLAY_DATE}", display_date
        )
        result = replace_links_section(tpl, show_urls, also_urls=also_urls or None)

    if args.dry_run:
        print(f"\n--- {out_file} (preview) ---\n")
        print(result[:2000] + "..." if len(result) > 2000 else result)
        return 0

    out_file.write_text(result, encoding="utf-8")
    total = len(show_urls) + len(also_urls)
    if also_urls:
        print(
            f"Created/updated: {out_file} "
            f"({len(show_urls)} show + {len(also_urls)} also = {total} URLs)"
        )
    else:
        print(f"Created/updated: {out_file} ({total} URLs)")
    print("Next: python scripts/hybrid_workflow.py --input", str(out_file))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
