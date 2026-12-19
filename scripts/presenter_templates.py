#!/usr/bin/env python3
"""Default speaking-copy templates for section cards and Thank You."""

from __future__ import annotations

THANK_YOU_ID = "thank-you"
THANK_YOU_TITLE = "Thank You"


def section_intro_script(section: str) -> str:
    """Default teleprompter line when entering a section title card."""
    name = (section or "this section").strip() or "this section"
    return (
        f"We're moving into {name}. "
        "Here's the title card — a quick beat, then the first story."
    )


def thank_you_script() -> str:
    """Default teleprompter closer for the Thank You slide."""
    return (
        "That's the show for this week. Thanks for joining Open Disruption "
        "office hours — see you next time."
    )
