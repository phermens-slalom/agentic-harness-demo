"""Redaction and size caps for free text that goes into an evidence record (CP2).

A record never holds a secret, a credential, a full issue body or a sensitive tool payload. Three layers:
1. Builders pass only identifiers, enums and numbers where they can, and free text only through `redact_text`.
2. `redact_text` masks secret-looking strings, masks anything copied from text the caller says is sensitive
   (`withhold`: an issue body, a tool payload), then caps the length.
3. `find_leaks` re-checks a finished record, and every ledger refuses a record that fails it.

This is pattern matching, so it narrows the risk and does not remove it. The patterns are the common token
shapes, not a complete list. `TODO(security)`: confirm the pattern set against the organisation's secret scanner.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from ...evidence import MAX_TEXT, EvidenceV1

MASK = "[redacted]"
_MIN_EXACT = 8  # a shorter withheld string (a one-word title) is too common to mask on its own
_SHINGLE = 24  # a run of this many characters copied from withheld text is treated as a copy

_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.DOTALL),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}\b"),
    re.compile(r"\bya29\.[0-9A-Za-z_\-]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"),  # a JWT
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/\-]{16,}=*"),
    re.compile(
        r"(?i)\b(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|credential)s?\b\s*[:=]\s*\S+"
    ),
)

# Looser patterns for free text only. A finished record holds legitimate hashes and commit SHAs, so
# `find_leaks` does not use these.
_LOOSE_PATTERNS = (
    re.compile(r"\b[A-Fa-f0-9]{40,}\b"),
    # A long unbroken token with both letters and digits (paths and snake_case names are not matched).
    re.compile(
        r"(?<![A-Za-z0-9+_\-])(?=[A-Za-z0-9+_\-]*\d)(?=[A-Za-z0-9+_\-]*[A-Za-z])[A-Za-z0-9+_\-]{40,}={0,2}"
    ),
)

# A key with one of these names carries content that never goes into a record, whatever its value looks like.
_SENSITIVE_KEYS = frozenset(
    {
        "body",
        "issue_body",
        "issue",
        "title",
        "prompt",
        "response",
        "payload",
        "tool_input",
        "tool_output",
        "tool_payload",
        "arguments",
        "args",
        "result",
        "diff",
        "content",
        "comment",
        "comments",
        "headers",
        "authorization",
        "password",
        "secret",
        "token",
        "credentials",
    }
)


def _shingles(text: str) -> set[str]:
    return {text[i : i + _SHINGLE] for i in range(max(len(text) - _SHINGLE + 1, 0))}


def _mask_copies(text: str, withhold: Iterable[str]) -> str:
    """Mask every stretch of `text` that is copied from one of the `withhold` strings."""
    spans: list[tuple[int, int]] = []
    for source in withhold:
        if len(source) < _SHINGLE:
            if len(source.strip()) >= _MIN_EXACT and source in text:
                spans.extend((m.start(), m.end()) for m in re.finditer(re.escape(source), text))
            continue
        grams = _shingles(source)
        spans.extend(
            (i, i + _SHINGLE) for i in range(len(text) - _SHINGLE + 1) if text[i : i + _SHINGLE] in grams
        )
    if not spans:
        return text
    spans.sort()
    merged: list[list[int]] = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    out, pos = [], 0
    for start, end in merged:
        out += [text[pos:start], MASK]
        pos = end
    out.append(text[pos:])
    return "".join(out)


def redact_text(text: str, *, withhold: Iterable[str] = (), cap: int = MAX_TEXT) -> str:
    """Mask secrets and copies of `withhold` text, then cap the length. The result is at most `cap` characters."""
    if not text:
        return ""
    text = _mask_copies(text, withhold)
    for pattern in (*_SECRET_PATTERNS, *_LOOSE_PATTERNS):
        text = pattern.sub(MASK, text)
    if len(text) <= cap:
        return text
    note = f"...[{len(text)} chars, cut]"
    return text[: max(cap - len(note), 0)] + note


def redact_value(value: Any, *, withhold: Iterable[str] = (), cap: int = MAX_TEXT) -> Any:
    """Redact every string inside a JSON-like value. A sensitive key's value is replaced by its size only."""
    held = tuple(withhold)
    if isinstance(value, str):
        return redact_text(value, withhold=held, cap=cap)
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for k, v in value.items():
            key = str(k)[:128]
            if key.lower() in _SENSITIVE_KEYS:
                out[key] = f"[withheld: {len(str(v))} chars]"
            else:
                out[key] = redact_value(v, withhold=held, cap=cap)
        return out
    if isinstance(value, list | tuple | set | frozenset):
        return [redact_value(v, withhold=held, cap=cap) for v in value]
    if value is None or isinstance(value, bool | int | float):
        return value
    return f"[withheld: {type(value).__name__}]"


def _strings(value: Any, path: str = "") -> Iterable[tuple[str, str]]:
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, Mapping):
        for k, v in value.items():
            if str(k).lower() in _SENSITIVE_KEYS and not str(v).startswith("[withheld"):
                yield f"{path}.{k}", str(v)
            else:
                yield from _strings(v, f"{path}.{k}")
    elif isinstance(value, list | tuple):
        for i, v in enumerate(value):
            yield from _strings(v, f"{path}[{i}]")


def find_leaks(record: EvidenceV1) -> list[str]:
    """Where in `record` a secret-looking string or sensitive key survived. Empty means clean. Never echoes the value."""
    body = record.model_dump(mode="json")
    found = []
    for path, text in _strings(body):
        if any(p.search(text) for p in _SECRET_PATTERNS):
            found.append(f"{path}: looks like a secret")
        elif path.split(".")[-1].lower() in _SENSITIVE_KEYS:
            found.append(f"{path}: a sensitive key holds content")
    return found
