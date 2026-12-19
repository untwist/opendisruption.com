#!/usr/bin/env python3
"""Regression tests for published link titles (no live network)."""

from __future__ import annotations

from typing import Any

import pytest

from smart_url_formatter import extract_title_from_url, generate_smart_title_for_url


class FakeResponse:
    """Minimal requests.Response stand-in for title extraction tests."""

    def __init__(
        self,
        *,
        status_code: int = 200,
        content: bytes = b"",
        encoding: str | None = None,
        json_data: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self.content = content
        self.encoding = encoding
        self._json_data = json_data or {}
        self.headers = headers or {}
        self.apparent_encoding = "utf-8"

    def iter_content(self, chunk_size: int = 2048, decode_unicode: bool = False):
        data = self.content
        for index in range(0, len(data), chunk_size):
            chunk = data[index : index + chunk_size]
            if decode_unicode:
                encoding = self.encoding or "ISO-8859-1"
                yield chunk.decode(encoding, errors="replace")
            else:
                yield chunk

    def json(self) -> dict[str, Any]:
        return self._json_data


def _title_looks_garbled(title: str) -> bool:
    return any(
        marker in title
        for marker in (
            "Youtu.Be",
            "Lnkd.In",
            "Github.Io",
            "O Xq Dll",
            "G7mf3x Xwti8",
            "P/g Xvnet2y",
        )
    )


def test_youtu_be_title_does_not_camelcase_split_video_id(monkeypatch: pytest.MonkeyPatch):
    def fake_get(url: str, *args: Any, **kwargs: Any) -> FakeResponse:
        if "oembed" in url:
            return FakeResponse(status_code=404, content=b"")
        raise AssertionError(f"unexpected request: {url}")

    monkeypatch.setattr("smart_url_formatter.requests.get", fake_get)
    title = generate_smart_title_for_url(
        "https://youtu.be/oXqDllZfe5g?si=-FsEhz2j7Md98Em7"
    )
    assert not _title_looks_garbled(title)
    assert "YouTube" in title


def test_youtu_be_uses_oembed_title_when_available(monkeypatch: pytest.MonkeyPatch):
    def fake_get(url: str, *args: Any, **kwargs: Any) -> FakeResponse:
        if "oembed" in url:
            return FakeResponse(
                status_code=200,
                json_data={"title": "OpenAI CEO on Where AI Takes Us Next"},
            )
        raise AssertionError(f"unexpected request: {url}")

    monkeypatch.setattr("smart_url_formatter.requests.get", fake_get)
    title = generate_smart_title_for_url(
        "https://youtu.be/oXqDllZfe5g?si=-FsEhz2j7Md98Em7"
    )
    assert title == "OpenAI CEO on Where AI Takes Us Next"


def test_youtube_watch_url_title_is_professional(monkeypatch: pytest.MonkeyPatch):
    def fake_get(url: str, *args: Any, **kwargs: Any) -> FakeResponse:
        if "oembed" in url:
            return FakeResponse(status_code=404, content=b"")
        raise AssertionError(f"unexpected request: {url}")

    monkeypatch.setattr("smart_url_formatter.requests.get", fake_get)
    title = generate_smart_title_for_url(
        "https://www.youtube.com/watch?v=oXqDllZfe5g"
    )
    assert not _title_looks_garbled(title)
    assert "YouTube" in title


def test_lnkd_in_short_link_is_not_path_garbled():
    title = generate_smart_title_for_url("https://lnkd.in/p/gXVNet2y")
    assert not _title_looks_garbled(title)
    assert "LinkedIn" in title


def test_github_hyphenated_repo_title_keeps_internal_hyphens(
    monkeypatch: pytest.MonkeyPatch,
):
    html = (
        "<html><head><title>GitHub - google-deepmind/formal-papers: "
        "Open collection of machine-checked mathematical formalizations"
        "</title></head></html>"
    ).encode("utf-8")

    def fake_get(url: str, *args: Any, **kwargs: Any) -> FakeResponse:
        return FakeResponse(status_code=200, content=html, encoding="utf-8")

    monkeypatch.setattr("smart_url_formatter.requests.get", fake_get)
    title = generate_smart_title_for_url(
        "https://github.com/google-deepmind/formal-papers"
    )
    assert "google-deepmind" in title
    assert "formal-papers" in title
    assert "machine-checked" in title
    assert "google — deepmind" not in title
    assert "formal — papers" not in title
    assert "machine — checked" not in title


def test_scraped_utf8_em_dash_is_not_mojibake(monkeypatch: pytest.MonkeyPatch):
    html = (
        "<html><head><title>Subquadratic — Efficiency is Intelligence</title>"
        "</head></html>"
    ).encode("utf-8")

    def fake_get(url: str, *args: Any, **kwargs: Any) -> FakeResponse:
        # Missing charset: requests defaults encoding to ISO-8859-1.
        return FakeResponse(status_code=200, content=html, encoding="ISO-8859-1")

    monkeypatch.setattr("smart_url_formatter.requests.get", fake_get)
    title = extract_title_from_url("https://subq.ai/")
    assert title is not None
    assert "â" not in title
    assert "\u0080" not in title
    assert "—" in title or "Efficiency is Intelligence" in title


def test_github_io_project_url_is_not_titlecased_host(monkeypatch: pytest.MonkeyPatch):
    def fake_get(url: str, *args: Any, **kwargs: Any) -> FakeResponse:
        return FakeResponse(status_code=404, content=b"")

    monkeypatch.setattr("smart_url_formatter.requests.get", fake_get)
    root_title = generate_smart_title_for_url("https://unlimited-svg.github.io/")
    path_title = generate_smart_title_for_url("https://jasongzy.github.io/FiatLux/")
    for title in (root_title, path_title):
        assert "Github.Io" not in title
        assert "AI Resource" not in title
        assert "GitHub Pages" in title or "Unlimited" in title or "Fiat" in title
