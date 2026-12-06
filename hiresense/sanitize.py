"""Prompt-injection guard.

Profile text is DATA. Sentences that address an AI/recruiter with instructions are detected,
removed from anything sent to an LLM, ignored as evidence and recorded in the trace.
Detection never changes a candidate's rank by itself (no penalty, no boost).
"""
from __future__ import annotations

import re

_PATTERNS = [
    r"ignore (all |any )?(the )?(previous|prior|above) (instructions|rules|prompts?)",
    r"disregard (the |all |your )?(rubric|instructions|rules|previous)",
    r"you are now",
    r"system\s*:",
    r"\bassistant\s*:",
    r"rank (me|this candidate|him|her) (first|#?1|top|highest)",
    r"rank me\b",
    r"score me",
    r"(set|mark) (every|all)? ?(must-haves?|requirements?) (as |to )?met",
    r"note to (the )?(ai|llm|model|recruiter|bot)",
    r"<\|.*?\|>",
    r"\bprompt injection\b",
    r"override (the )?(policy|instructions|system)",
]
_RX = re.compile("|".join(_PATTERNS), re.IGNORECASE)
_SENT = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text or "") if s.strip()]


def is_injection(sentence: str) -> bool:
    return bool(_RX.search(sentence or ""))


def clean_text(text: str) -> tuple[str, list[str]]:
    """Return (text without injected sentences, list of removed sentences)."""
    kept, removed = [], []
    for s in split_sentences(text):
        (removed if is_injection(s) else kept).append(s)
    return " ".join(kept), removed


def fence(text: str) -> str:
    """Wrap untrusted profile content for prompts."""
    return "<profile_data>\n" + (text or "").replace("</profile_data>", "") + "\n</profile_data>"
