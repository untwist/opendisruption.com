#!/usr/bin/env python3
"""Triage and sort a weekly rundown: SHOW vs ALSO, story clusters, same-link dedupe."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, unquote_plus, urlparse

from brief_week import (
    ApiAuthError,
    BriefResult,
    _load_env_file,
    api_auth_reminder,
    briefs_from_rundown,
    is_api_auth_failure,
    parse_brief_items,
    parse_rundown,
    preflight_api_auth,
    render_rundown,
    section_scripts_from_rundown,
    strip_tracking_params,
    thank_you_script_from_rundown,
    x_status_id,
)
from open_links_in_chrome import ALSO_SENTINEL
from raw_links_to_weekly import extract_show_and_also_urls

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
DEFAULT_SHOW_TARGET = 80
MIN_SHOW_TARGET = 70
MAX_SHOW_TARGET = 90
ALSO_DIVIDER = "## [also] Also this week {#also-this-week}"
ALSO_DIVIDER_BLURB = "*In the pile, not covered live*"


@dataclass(frozen=True)
class OrderLink:
    """One link from the rundown after same-link collapse."""

    id: str
    section: str
    url: str
    headline: str
    script: str
    status: str
    note: str | None = None
    kind: str = "url"  # url | search
    collapsed_from: tuple[str, ...] = ()


@dataclass(frozen=True)
class OrderDecision:
    """Placement for one link after triage."""

    id: str
    bucket: str  # SHOW | ALSO
    cluster: str
    role: str = "keep"  # keep | pair
    note: str = ""
    rank: int | None = None


@dataclass
class OrderResult:
    """Outputs from a triage/sort pass."""

    show: list[OrderLink]
    also: list[OrderLink]
    decisions: list[OrderDecision]
    collapsed: list[tuple[str, str]]  # (kept_url, dropped_url)
    skipped_triage: bool = False
    summary_line: str = ""


def canonical_url_key(url: str) -> str:
    """Stable key for same-link detection (X status id, else stripped URL)."""
    status = x_status_id(url)
    if status:
        return f"x:{status}"
    return strip_tracking_params(url)


def resolve_show_target(n: int, target: int = DEFAULT_SHOW_TARGET) -> int:
    """How many SHOW slots for a pile of n links."""
    if n <= 0:
        return 0
    if n <= MAX_SHOW_TARGET:
        return n
    capped = max(MIN_SHOW_TARGET, min(MAX_SHOW_TARGET, target))
    return min(n, capped)


def _script_len(script: str) -> int:
    return len(script or "")


def dedupe_links(links: list[OrderLink]) -> tuple[list[OrderLink], list[tuple[str, str]]]:
    """Collapse same-link duplicates; survivor keeps the longer script."""
    by_key: dict[str, OrderLink] = {}
    order: list[str] = []
    collapsed: list[tuple[str, str]] = []

    for link in links:
        key = canonical_url_key(link.url)
        existing = by_key.get(key)
        if existing is None:
            by_key[key] = link
            order.append(key)
            continue
        collapsed.append((existing.url, link.url))
        if _script_len(link.script) > _script_len(existing.script):
            by_key[key] = OrderLink(
                id=link.id,
                section=existing.section or link.section,
                url=link.url,
                headline=link.headline or existing.headline,
                script=link.script,
                status=link.status,
                note=link.note or existing.note,
                kind=link.kind,
                collapsed_from=existing.collapsed_from + (existing.url,),
            )
        else:
            by_key[key] = OrderLink(
                id=existing.id,
                section=existing.section,
                url=existing.url,
                headline=existing.headline or link.headline,
                script=existing.script,
                status=existing.status,
                note=existing.note or link.note,
                kind=existing.kind,
                collapsed_from=existing.collapsed_from + (link.url,),
            )

    return [by_key[k] for k in order], collapsed


def links_from_rundown(
    markdown: str,
    *,
    notes_by_key: dict[str, str] | None = None,
    kinds_by_key: dict[str, str] | None = None,
) -> list[OrderLink]:
    """Build ordered links from rundown markdown."""
    notes_by_key = notes_by_key or {}
    kinds_by_key = kinds_by_key or {}
    links: list[OrderLink] = []
    for record in parse_rundown(markdown):
        if record.kind != "link" or not record.url:
            continue
        key = canonical_url_key(record.url)
        links.append(
            OrderLink(
                id=record.id,
                section=record.section or "OTHER",
                url=record.url,
                headline=record.headline,
                script=record.script,
                status=record.status,
                note=notes_by_key.get(key),
                kind=kinds_by_key.get(key, "url"),
            )
        )
    return links


def notes_and_kinds_from_raw(content: str) -> tuple[dict[str, str], dict[str, str]]:
    """Map canonical URL keys to curator notes and kind from RAW_LINKS."""
    notes: dict[str, str] = {}
    kinds: dict[str, str] = {}
    for item in parse_brief_items(content):
        key = canonical_url_key(item.url)
        kinds[key] = item.kind
        if item.note:
            notes[key] = item.note
    return notes, kinds


def section_order_from_links(links: list[OrderLink]) -> list[str]:
    """Preserve first-seen section order."""
    seen: list[str] = []
    for link in links:
        if link.section not in seen:
            seen.append(link.section)
    return seen


def heuristic_decisions(
    links: list[OrderLink],
    *,
    show_target: int,
) -> list[OrderDecision]:
    """
    Offline / model-down triage: keep Keep order and put every link in SHOW.

    Do not invent an ALSO cut without the model — a first-N slice drops whole
    sections from Chrome. show_target is accepted for call-site compatibility
    but unused here.
    """
    del show_target  # intentional: no silent cut without the model
    return [
        OrderDecision(
            id=link.id,
            bucket="SHOW",
            cluster="Unsorted",
            role="keep",
            note="heuristic — triage skipped; all SHOW",
        )
        for link in links
    ]


def _trim_script(script: str, max_chars: int = 280) -> str:
    text = (script or "").strip()
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def build_order_prompt(links: list[OrderLink], *, show_target: int) -> str:
    """Prompt for one-shot SHOW/ALSO + cluster ordering."""
    target = resolve_show_target(len(links), show_target)
    by_section: dict[str, list[OrderLink]] = {}
    for link in links:
        by_section.setdefault(link.section, []).append(link)

    pile = len(links)
    if pile <= MAX_SHOW_TARGET:
        cut_rule = (
            f"This pile has {pile} unique links, so put every item in SHOW."
        )
    else:
        cut_rule = (
            f"This pile has {pile} unique links. Pick {target} SHOW items "
            f"(allowed live band: {MIN_SHOW_TARGET}-{MAX_SHOW_TARGET} news links)."
        )
    parts = [
        "You are ordering the live Open Disruption office-hours show.",
        "Audience: students, live viewers, and the Open Disruption community.",
        cut_rule,
        "SHOW is for the most important and compelling items: launches, "
        "capability jumps, safety and risk, labor, and stories people will "
        "argue about live.",
        "Everything else is ALSO (publish on the site, do not open in Chrome).",
        "ALSO keeps weaker repeats, thin commentary, unread leftovers, and "
        "secondary pairs.",
        "Do not move items across sections. Do not invent ids or urls.",
        "Every non-empty section must keep at least one SHOW item when the "
        "pile is large enough — never wipe a whole section into ALSO.",
        "Within each section, group one-story clusters. Biggest story first.",
        "Inside a cluster order: breaker report → primary document → "
        "official response → commentary.",
        "Same story with different URLs: keep both; mark role as pair on the "
        "secondary item. Never drop a distinct URL.",
        "Give each item a rank: 1 is the strongest live item.",
        "Return JSON only with this shape:",
        '{"items":[{"id":"...","bucket":"SHOW"|"ALSO","cluster":"...","role":"keep"|"pair","rank":1,"note":""}]}',
        "Every input id must appear exactly once.",
        "",
        "Items:",
    ]
    for section, section_links in by_section.items():
        parts.append(f"\n## {section}")
        for link in section_links:
            parts.append(
                f"- id={link.id} | {link.url}\n"
                f"  headline: {link.headline or link.id}\n"
                f"  script: {_trim_script(link.script)}"
            )
    return "\n".join(parts)


def parse_order_response(
    payload: dict | list,
    links: list[OrderLink],
) -> list[OrderDecision]:
    """Validate model JSON into decisions; fill any missing ids as ALSO."""
    by_id = {link.id: link for link in links}
    raw_items: list[dict]
    if isinstance(payload, list):
        raw_items = payload
    elif isinstance(payload, dict):
        raw_items = payload.get("items") or payload.get("links") or []
    else:
        raw_items = []

    decisions: list[OrderDecision] = []
    seen: set[str] = set()
    for row in raw_items:
        if not isinstance(row, dict):
            continue
        item_id = str(row.get("id") or "").strip()
        if not item_id or item_id not in by_id or item_id in seen:
            continue
        bucket = str(row.get("bucket") or "ALSO").strip().upper()
        if bucket not in {"SHOW", "ALSO"}:
            bucket = "ALSO"
        role = str(row.get("role") or "keep").strip().lower()
        if role not in {"keep", "pair"}:
            role = "keep"
        cluster = str(row.get("cluster") or "Story").strip() or "Story"
        note = str(row.get("note") or "").strip()
        rank_raw = row.get("rank")
        rank: int | None
        try:
            rank = int(rank_raw) if rank_raw is not None and str(rank_raw).strip() else None
        except (TypeError, ValueError):
            rank = None
        decisions.append(
            OrderDecision(
                id=item_id,
                bucket=bucket,
                cluster=cluster,
                role=role,
                note=note,
                rank=rank,
            )
        )
        seen.add(item_id)

    for link in links:
        if link.id not in seen:
            decisions.append(
                OrderDecision(
                    id=link.id,
                    bucket="ALSO",
                    cluster="Unassigned",
                    role="keep",
                    note="missing from model reply",
                )
            )
    return decisions


def call_order_model(prompt: str) -> dict:
    """One LLM call returning a JSON object. Raises on missing key / HTTP errors."""
    import requests

    _load_env_file()
    api_key = (
        os.environ.get("BRIEF_WEEK_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or os.environ.get("ANTHROPIC_API_KEY")
    )
    if not api_key:
        raise RuntimeError("missing API key")

    use_anthropic = bool(
        os.environ.get("ANTHROPIC_API_KEY") and not os.environ.get("OPENAI_API_KEY")
    )
    provider = "anthropic" if use_anthropic else "openai"
    preflight_api_auth(api_key, provider=provider)

    if use_anthropic:
        model_name = os.environ.get("BRIEF_WEEK_ANTHROPIC_MODEL", "claude-haiku-5-5")
        # Haiku 5.5 rejects `temperature`; match brief_week (thinking disabled).
        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": model_name,
                "max_tokens": 16384,
                "thinking": {"type": "disabled"},
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=120,
        )
        body_text = (response.text or "").strip()
        if is_api_auth_failure(response.status_code, body_text):
            raise ApiAuthError(
                api_auth_reminder(
                    "anthropic",
                    detail=body_text[:240] or f"HTTP {response.status_code}",
                )
            )
        if not response.ok:
            raise RuntimeError(
                f"Anthropic order API {response.status_code}: {body_text[:500]}"
            )
        payload = response.json()
        blocks = payload.get("content") or []
        text = "\n".join(
            b.get("text", "")
            for b in blocks
            if isinstance(b, dict) and b.get("type") == "text"
        )
    else:
        model_name = os.environ.get("BRIEF_WEEK_OPENAI_MODEL", "gpt-4o-mini")
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model_name,
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You triage and order news-hour links. "
                            "Return JSON with an items array."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=120,
        )
        body_text = (response.text or "").strip()
        if is_api_auth_failure(response.status_code, body_text):
            raise ApiAuthError(
                api_auth_reminder(
                    "openai",
                    detail=body_text[:240] or f"HTTP {response.status_code}",
                )
            )
        response.raise_for_status()
        text = response.json()["choices"][0]["message"]["content"]

    fence = re.search(r"\{.*\}", text, re.S)
    body = fence.group(0) if fence else text
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("order model did not return a JSON object")
    return data


def _decision_strength(
    decision: OrderDecision,
    link: OrderLink | None,
    index: int,
) -> tuple[int, int, int, int]:
    """Lower tuple is stronger for the live show."""
    unread = 1 if link is not None and link.status == "unread" else 0
    pair = 1 if decision.role == "pair" else 0
    rank = decision.rank if decision.rank is not None else 10_000
    return (unread, pair, rank, index)


def enforce_show_band(
    links: list[OrderLink],
    decisions: list[OrderDecision],
    *,
    show_target: int = DEFAULT_SHOW_TARGET,
) -> list[OrderDecision]:
    """Force SHOW into the live band after the model reply."""
    by_link = {link.id: link for link in links}
    desired = resolve_show_target(len(links), show_target)
    indexed = list(enumerate(decisions))

    def with_bucket(decision: OrderDecision, bucket: str) -> OrderDecision:
        return OrderDecision(
            id=decision.id,
            bucket=bucket,
            cluster=decision.cluster,
            role=decision.role,
            note=decision.note,
            rank=decision.rank,
        )

    if len(links) <= MAX_SHOW_TARGET:
        return [with_bucket(decision, "SHOW") for decision in decisions]

    show_count = sum(1 for decision in decisions if decision.bucket == "SHOW")
    if MIN_SHOW_TARGET <= show_count <= MAX_SHOW_TARGET:
        return decisions

    updated = {decision.id: decision for decision in decisions}

    def current_show_ids() -> list[str]:
        return [decision.id for decision in decisions if updated[decision.id].bucket == "SHOW"]

    if show_count < MIN_SHOW_TARGET:
        promote = [
            (index, decision)
            for index, decision in indexed
            if updated[decision.id].bucket != "SHOW"
        ]
        promote.sort(
            key=lambda item: _decision_strength(
                item[1], by_link.get(item[1].id), item[0]
            )
        )
        for _, decision in promote:
            if len(current_show_ids()) >= desired:
                break
            updated[decision.id] = with_bucket(decision, "SHOW")
    elif show_count > MAX_SHOW_TARGET:
        section_show_counts: dict[str, int] = {}
        for decision in decisions:
            if updated[decision.id].bucket != "SHOW":
                continue
            section = (by_link.get(decision.id).section if by_link.get(decision.id) else "") or "OTHER"
            section_show_counts[section] = section_show_counts.get(section, 0) + 1
        demote = [
            (index, decision)
            for index, decision in indexed
            if updated[decision.id].bucket == "SHOW"
        ]
        demote.sort(
            key=lambda item: _decision_strength(
                item[1], by_link.get(item[1].id), item[0]
            ),
            reverse=True,
        )
        for _, decision in demote:
            if len(current_show_ids()) <= MAX_SHOW_TARGET:
                break
            link = by_link.get(decision.id)
            section = (link.section if link else "") or "OTHER"
            if section_show_counts.get(section, 0) <= 1:
                continue
            updated[decision.id] = with_bucket(decision, "ALSO")
            section_show_counts[section] = section_show_counts.get(section, 1) - 1

    return [updated[decision.id] for decision in decisions]


def apply_decisions(
    links: list[OrderLink],
    decisions: list[OrderDecision],
) -> tuple[list[OrderLink], list[OrderLink], list[OrderDecision]]:
    """Split links into SHOW/ALSO lists in decision order, preserving sections."""
    by_id = {link.id: link for link in links}
    show: list[OrderLink] = []
    also: list[OrderLink] = []
    used: set[str] = set()
    for decision in decisions:
        link = by_id.get(decision.id)
        if link is None or decision.id in used:
            continue
        used.add(decision.id)
        if decision.bucket == "SHOW":
            show.append(link)
        else:
            also.append(link)
    for link in links:
        if link.id not in used:
            also.append(link)
    return show, also, decisions


def render_order_markdown(
    *,
    date_str: str,
    show: list[OrderLink],
    also: list[OrderLink],
    decisions: list[OrderDecision],
    collapsed: list[tuple[str, str]],
    skipped_triage: bool,
) -> str:
    """Human-readable log of triage and sort."""
    by_id = {d.id: d for d in decisions}
    lines = [
        "# Open Disruption — Order",
        f"**Date:** {date_str}",
        "",
        f"**Counts:** {len(show)} SHOW · {len(also)} ALSO · "
        f"{len(show) + len(also)} unique after same-link collapse",
        "",
    ]
    if skipped_triage:
        lines.append(
            "*Triage used heuristic mode (no model cut). "
            "Same-link duplicates were still collapsed.*"
        )
        lines.append("")

    def emit_bucket(title: str, bucket_links: list[OrderLink]) -> None:
        lines.append(f"## {title}")
        lines.append("")
        current_section: str | None = None
        current_cluster: str | None = None
        for link in bucket_links:
            decision = by_id.get(link.id)
            section = link.section
            cluster = decision.cluster if decision else "Story"
            if section != current_section:
                lines.append(f"### {section}")
                lines.append("")
                current_section = section
                current_cluster = None
            if cluster != current_cluster:
                lines.append(f"#### {cluster}")
                lines.append("")
                current_cluster = cluster
            role = decision.role if decision else "keep"
            note = decision.note if decision else ""
            headline = link.headline or link.id
            lines.append(f"- {role} | {link.id} | {link.url}")
            lines.append(f"  {headline}")
            if note:
                lines.append(f"  _{note}_")
            lines.append("")

    emit_bucket("SHOW", show)
    emit_bucket("ALSO", also)

    if collapsed:
        lines.append("## Same link")
        lines.append("")
        for kept, dropped in collapsed:
            lines.append(f"- kept {kept}")
            lines.append(f"  collapsed {dropped}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def raw_line_for_link(link: OrderLink) -> str:
    """URL line or quoted search term for RAW_LINKS rewrite."""
    if link.kind == "search":
        term = parse_qs(urlparse(link.url).query).get("q", [""])[0]
        return f'"{unquote_plus(term)}"'
    return link.url


def _emit_sections(links: list[OrderLink], section_order: list[str]) -> list[str]:
    lines: list[str] = []
    by_section: dict[str, list[OrderLink]] = {s: [] for s in section_order}
    for link in links:
        by_section.setdefault(link.section, []).append(link)
    for section in section_order:
        section_links = by_section.get(section) or []
        if not section_links:
            continue
        lines.append(f"<{section}>")
        lines.append("")
        for link in section_links:
            if link.note:
                lines.append(link.note)
            lines.append(raw_line_for_link(link))
            lines.append("")
        lines.append(f"</{section}>")
        lines.append("")
    return lines


def rewrite_raw_links(
    show: list[OrderLink],
    also: list[OrderLink],
    *,
    section_order: list[str],
) -> str:
    """Build RAW_LINKS text with SHOW sections, <<ALSO>>, then ALSO sections."""
    lines = _emit_sections(show, section_order)
    lines.append(ALSO_SENTINEL)
    lines.append("")
    lines.extend(_emit_sections(also, section_order))
    return "\n".join(lines).rstrip() + "\n"


def rewrite_show_only(show: list[OrderLink], *, section_order: list[str]) -> str:
    """Show-only RAW_LINKS content (no <<ALSO>> block)."""
    return "\n".join(_emit_sections(show, section_order)).rstrip() + "\n"


def group_links_by_section(
    links: list[OrderLink],
    section_order: list[str],
) -> list[OrderLink]:
    """Keep model order inside each section, then emit sections in Keep order."""
    by_section: dict[str, list[OrderLink]] = {section: [] for section in section_order}
    for link in links:
        by_section.setdefault(link.section, []).append(link)
    grouped: list[OrderLink] = []
    seen = set(section_order)
    for section in section_order:
        grouped.extend(by_section.get(section) or [])
    for section, section_links in by_section.items():
        if section not in seen:
            grouped.extend(section_links)
    return grouped


def _brief_for_link(link: OrderLink, by_url: dict[str, BriefResult]) -> BriefResult:
    brief = by_url.get(canonical_url_key(link.url)) or by_url.get(link.url)
    if brief is None:
        return BriefResult(
            id=link.id,
            url=link.url,
            section=link.section,
            status=link.status,
            headline=link.headline,
            script=link.script,
            note=link.note,
        )
    return BriefResult(
        id=link.id or brief.id,
        url=link.url or brief.url,
        section=link.section,
        status=link.status or brief.status,
        headline=link.headline or brief.headline,
        script=link.script or brief.script,
        note=link.note or brief.note,
    )


def reorder_rundown(
    markdown: str,
    *,
    show: list[OrderLink],
    also: list[OrderLink],
    date_str: str,
) -> str:
    """Reorder rundown link blocks to SHOW then ALSO without regenerating scripts."""
    by_url: dict[str, BriefResult] = {}
    for brief in briefs_from_rundown(markdown):
        key = canonical_url_key(brief.url)
        existing = by_url.get(key)
        if existing is None or _script_len(brief.script) > _script_len(existing.script):
            by_url[key] = brief
        by_url[brief.url] = by_url[key]

    section_order = section_order_from_links(show + also)
    grouped_show = group_links_by_section(show, section_order)
    grouped_also = group_links_by_section(also, section_order)
    ordered = [_brief_for_link(link, by_url) for link in grouped_show + grouped_also]
    return render_rundown(
        ordered,
        date_str=date_str,
        section_scripts=section_scripts_from_rundown(markdown),
        thank_you_script_text=thank_you_script_from_rundown(markdown),
        also_from=len(grouped_show),
    )


def should_skip_order(
    raw_content: str,
    order_path: Path,
    *,
    refresh: bool,
) -> bool:
    """Skip when order.md exists and RAW_LINKS already has <<ALSO>>."""
    if refresh:
        return False
    if not order_path.is_file():
        return False
    return ALSO_SENTINEL in raw_content


def backup_full(raw_path: Path) -> Path:
    """Copy RAW_LINKS to YYYY-MM-DD.full, keeping the original pile on refresh."""
    full_path = raw_path.parent / f"{raw_path.name}.full"
    raw_content = raw_path.read_text(encoding="utf-8")
    if full_path.is_file() and ALSO_SENTINEL in raw_content:
        return full_path
    shutil.copyfile(raw_path, full_path)
    return full_path


def run_order(
    *,
    raw_path: Path,
    weekly_dir: Path,
    date_str: str,
    heuristic: bool = False,
    refresh: bool = False,
    show_target: int = DEFAULT_SHOW_TARGET,
) -> OrderResult:
    """Triage/sort in place: backup, rewrite RAW_LINKS + rundown, write order.md."""
    weekly_dir.mkdir(parents=True, exist_ok=True)
    order_path = weekly_dir / f"{date_str}-order.md"
    rundown_path = weekly_dir / f"{date_str}-rundown.md"
    raw_content = raw_path.read_text(encoding="utf-8")

    if should_skip_order(raw_content, order_path, refresh=refresh):
        show_urls, also_urls = extract_show_and_also_urls(raw_content)
        return OrderResult(
            show=[],
            also=[],
            decisions=[],
            collapsed=[],
            skipped_triage=False,
            summary_line=(
                f"Skipped order (already triaged): "
                f"{len(show_urls)} SHOW · {len(also_urls)} ALSO · "
                f"see {order_path.name}"
            ),
        )

    if not rundown_path.is_file():
        raise FileNotFoundError(f"Rundown not found: {rundown_path}")

    notes, kinds = notes_and_kinds_from_raw(raw_content)
    rundown_md = rundown_path.read_text(encoding="utf-8")
    links = links_from_rundown(rundown_md, notes_by_key=notes, kinds_by_key=kinds)
    links, collapsed = dedupe_links(links)
    section_order = section_order_from_links(links)

    resolved_target = resolve_show_target(len(links), show_target)
    link_word = "link" if len(links) == 1 else "links"
    print(f"Ordering {len(links)} {link_word} (SHOW target {resolved_target})…")

    skipped = False
    if heuristic:
        print("Using heuristic order (no model).")
        decisions = heuristic_decisions(links, show_target=show_target)
        skipped = True
    else:
        print("Calling order model…")
        try:
            payload = call_order_model(
                build_order_prompt(links, show_target=show_target)
            )
            decisions = parse_order_response(payload, links)
            decisions = enforce_show_band(
                links, decisions, show_target=show_target
            )
        except Exception as exc:
            print(
                f"Order model unavailable ({exc}); falling back to heuristic.",
                file=sys.stderr,
            )
            decisions = heuristic_decisions(links, show_target=show_target)
            skipped = True

    show, also, decisions = apply_decisions(links, decisions)

    # Prefer original section order; append any new section names at the end.
    for link in show + also:
        if link.section not in section_order:
            section_order.append(link.section)

    full_path = backup_full(raw_path)
    new_raw = rewrite_raw_links(show, also, section_order=section_order)
    show_only = rewrite_show_only(show, section_order=section_order)
    show_path = raw_path.parent / f"{raw_path.name}.show"
    raw_path.write_text(new_raw, encoding="utf-8")
    show_path.write_text(show_only, encoding="utf-8")

    new_rundown = reorder_rundown(
        rundown_md, show=show, also=also, date_str=date_str
    )
    rundown_path.write_text(new_rundown, encoding="utf-8")

    order_md = render_order_markdown(
        date_str=date_str,
        show=show,
        also=also,
        decisions=decisions,
        collapsed=collapsed,
        skipped_triage=skipped,
    )
    order_path.write_text(order_md, encoding="utf-8")

    summary = (
        f"Order: {len(show)} SHOW · {len(also)} ALSO · "
        f"{len(collapsed)} same-link collapse(s) · "
        f"backup {full_path.name} · log {order_path.name}"
    )
    return OrderResult(
        show=show,
        also=also,
        decisions=decisions,
        collapsed=collapsed,
        skipped_triage=skipped,
        summary_line=summary,
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Triage SHOW/ALSO and sort sections after the rundown exists."
    )
    parser.add_argument("--date", help="YYYY-MM-DD (default: today)")
    parser.add_argument(
        "--input",
        type=Path,
        help="RAW_LINKS file (default: RAW_LINKS/<date>)",
    )
    parser.add_argument(
        "--weekly-dir",
        type=Path,
        default=None,
        help="weekly-links directory (default: repo weekly-links/)",
    )
    parser.add_argument(
        "--heuristic",
        action="store_true",
        help="Skip the model: keep order, collapse same-link only",
    )
    parser.add_argument(
        "--refresh-order",
        action="store_true",
        help="Re-run triage even if order.md and <<ALSO>> already exist",
    )
    parser.add_argument(
        "--show-target",
        type=int,
        default=DEFAULT_SHOW_TARGET,
        help=(
            f"Preferred SHOW count (default {DEFAULT_SHOW_TARGET}, "
            f"band {MIN_SHOW_TARGET}–{MAX_SHOW_TARGET}; piles of "
            f"{MAX_SHOW_TARGET} or fewer stay all SHOW)"
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    from datetime import date

    args = parse_args(argv)
    date_str = args.date or date.today().strftime("%Y-%m-%d")
    weekly_dir = args.weekly_dir or (REPO_ROOT / "weekly-links")
    raw_path = args.input or (REPO_ROOT / "RAW_LINKS" / date_str)
    if not raw_path.exists():
        print(f"RAW_LINKS file not found: {raw_path}", file=sys.stderr)
        return 1

    try:
        result = run_order(
            raw_path=raw_path,
            weekly_dir=weekly_dir,
            date_str=date_str,
            heuristic=args.heuristic,
            refresh=args.refresh_order,
            show_target=args.show_target,
        )
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(result.summary_line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
