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

from pydantic import ValidationError

from ...evidence import MAX_TEXT, EvidenceV1
from ...models import AuditWriteError

MASK = "[redacted]"
_MIN_EXACT = 4  # a withheld string shorter than this is too common to mask on its own
_SHINGLE = 24  # a run of this many characters copied from withheld text is treated as a copy

# Boundaries are 'not next to a letter or digit' and not \b, because an underscore is a word character and
# a token inside `svc/cache_<token>.py` must still be found.
_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.DOTALL),
    re.compile(r"(?<![A-Za-z0-9])(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])github_pat_[A-Za-z0-9_]{20,}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_\-]{30,}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])ya29\.[0-9A-Za-z_\-]{20,}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_\-]{20,}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])xox[abprs]-[A-Za-z0-9\-]{10,}(?![A-Za-z0-9])"),
    re.compile(
        r"(?<![A-Za-z0-9])eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}(?![A-Za-z0-9])"
    ),  # a JWT
    re.compile(r"(?i)(?<![A-Za-z0-9])bearer\s+[A-Za-z0-9._~+/\-]{16,}=*"),
    # A credential name, an optional closing quote, `:` or `=`, then a quoted value (spaces and escaped quotes
    # allowed) or a bare one. No boundary before the name, so `accessToken` and `client_secret` are found too.
    re.compile(
        r"""(?i)(?:password|passwd|pwd|secret[_-]?key|secret|token|api[_-]?key|access[_-]?key|private[_-]?key"""
        r"""|credential)s?(?![A-Za-z0-9])["']?\s*[:=]\s*"""
        r"""(?:"(?:[^"\\]|\\.)*(?:"|\\?\Z)|'(?:[^'\\]|\\.)*(?:'|\\?\Z)|\S+)"""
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
        "credential",
        "api_key",
        "apikey",
        "access_key",
        "secret_key",
        "private_key",
        "client_secret",
        "access_token",
        "refresh_token",
        "id_token",
        "auth_token",
        "bearer",
        "auth",
        "cookie",
        "session",
        "passwd",
        "pwd",
    }
)


def _flat(key: str) -> str:
    """Lower case with every separator removed, so `api_key`, `api-key`, `API KEY` and `apiKey` compare equal."""
    return re.sub(r"[\s_\-.]", "", key).lower()


_SENSITIVE_FLAT = frozenset(_flat(k) for k in _SENSITIVE_KEYS)


def _is_sensitive_key(key: str) -> bool:
    return _flat(key) in _SENSITIVE_FLAT


_TOKEN_SOURCE_MAX = 5000
_WORK_MAX = 4000  # the most text `redact_text` searches
_DIGIT_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\-]{3,}")


def _copy_spans(text: str, withhold: Iterable[str]) -> list[tuple[int, int]]:
    """Spans of `text` copied from a `withhold` string. Searches the output text in the source, so nothing
    the size of a whole diff is indexed."""
    spans: list[tuple[int, int]] = []
    for source in withhold:
        if len(source.strip()) < _MIN_EXACT:
            continue
        if len(source) < _SHINGLE:  # a short source is masked only as a whole
            spans.extend((m.start(), m.end()) for m in re.finditer(re.escape(source), text))
        else:
            spans.extend(
                (i, i + _SHINGLE) for i in range(len(text) - _SHINGLE + 1) if text[i : i + _SHINGLE] in source
            )
        # An identifier-like token with a digit (an account or order number) is masked wherever it appears, even
        # when it is shorter than a whole-copy match.
        if len(source) > _TOKEN_SOURCE_MAX:
            # A long source (a diff, a long body): take the tokens from the bounded output text and look each up in
            # the source, so the work follows the output window and not the size of the source.
            for m in _DIGIT_TOKEN.finditer(text):
                tok = m.group().rstrip("._-")
                if len(tok) >= _MIN_EXACT and any(c.isdigit() for c in tok) and tok in source:
                    spans.append((m.start(), m.start() + len(tok)))
        else:
            # Trailing punctuation is not part of the identifier (`88231.` at the end of a sentence).
            toks = {
                m.group().rstrip("._-")
                for m in _DIGIT_TOKEN.finditer(source)
                if any(c.isdigit() for c in m.group())
            }
            for tok in (t for t in toks if len(t) >= _MIN_EXACT):
                spans.extend((m.start(), m.end()) for m in re.finditer(re.escape(tok), text))
    return spans


def _mask_spans(text: str, spans: list[tuple[int, int]]) -> str:
    if not spans:
        return text
    merged: list[list[int]] = []
    for start, end in sorted(spans):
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
    """Mask secrets and copies of `withhold` text, then cap the length. The result is at most `cap` characters.

    Every match is found on the original text and the spans are merged before anything is masked, so masking one
    thing (a withheld issue title that is the word `token`) cannot hide a secret from the next pattern.
    """
    if not text:
        return ""
    seen = len(text)
    # Only the front of the text can survive the cap, so only that much is searched: the work stays bounded however
    # long the text is. Anything past the window is dropped, never pulled forward by a mask.
    text = text[:_WORK_MAX]
    spans = _copy_spans(text, withhold)
    for pattern in (*_SECRET_PATTERNS, *_LOOSE_PATTERNS):
        spans.extend((m.start(), m.end()) for m in pattern.finditer(text))
    text = _mask_spans(text, spans)
    if len(text) <= cap and seen <= _WORK_MAX:
        return text
    note = f"...[{seen} chars, cut]"
    return text[: max(cap - len(note), 0)] + note


def redact_identifier(text: str, *, withhold: Iterable[str] = (), cap: int = MAX_TEXT) -> str:
    """For paths, check names, approver names and model IDs: mask secret shapes and long runs copied from `withhold`
    text, and cap. Ordinary names are left alone, so the strong prose patterns (`_LOOSE_PATTERNS`) are not used."""
    spans = _copy_spans(text, withhold)
    for pattern in _SECRET_PATTERNS:
        spans.extend((m.start(), m.end()) for m in pattern.finditer(text))
    text = _mask_spans(text, spans)
    return text if len(text) <= cap else text[: cap - 3] + "..."


def redact_value(value: Any, *, withhold: Iterable[str] = (), cap: int = MAX_TEXT) -> Any:
    """Redact every string inside a JSON-like value. A sensitive key's value is replaced by its size only."""
    held = tuple(withhold)
    if isinstance(value, str):
        return redact_text(value, withhold=held, cap=cap)
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for k, v in value.items():
            key = redact_identifier(str(k), cap=128)
            if _is_sensitive_key(key):
                out[key] = f"[withheld: {len(str(v))} chars]"
            else:
                out[key] = redact_value(v, withhold=held, cap=cap)
        return out
    if isinstance(value, list | tuple | set | frozenset):
        return [redact_value(v, withhold=held, cap=cap) for v in value]
    if value is None or isinstance(value, bool | int | float):
        return value
    return f"[withheld: {type(value).__name__}]"


_PLACEHOLDER = re.compile(
    r"^\[withheld: \d+ chars\]$"
)  # only the size `redact_value` writes for a sensitive key


def _scan(value: Any, path: str, found: list[str]) -> None:
    if isinstance(value, str):
        if any(p.search(value) for p in _SECRET_PATTERNS):
            found.append(f"{path}: looks like a secret")
    elif isinstance(value, Mapping):
        for i, (k, v) in enumerate(value.items()):
            slot = f"{path}.<key {i}>"
            key = str(k)
            if any(p.search(key) for p in _SECRET_PATTERNS):  # the key itself, never echoed
                found.append(f"{slot}: a key looks like a secret")
            if _is_sensitive_key(key):
                if not (isinstance(v, str) and _PLACEHOLDER.match(v)):
                    found.append(f"{path}.<key {i}>: a sensitive key holds content")
                continue  # a size-only placeholder is the redactor's own safe output
            _scan(v, slot, found)
    elif isinstance(value, list | tuple):
        for i, v in enumerate(value):
            _scan(v, f"{path}[{i}]", found)


def find_leaks(record: EvidenceV1) -> list[str]:
    """Where in `record` a secret-looking string or key, or a sensitive key holding content, survived.
    Empty means clean. Never echoes a value or a key."""
    found: list[str] = []
    _scan(record.model_dump(mode="json"), "", found)
    return found


def vet(record: EvidenceV1) -> EvidenceV1:
    """What every ledger runs before storing. Re-validates a fresh copy, because the nested dicts and lists of a
    frozen record can still be changed after it was built, and refuses a record that leaks.

    Raises `AuditWriteError` with a message that holds no record content.
    """
    try:
        fresh = EvidenceV1.model_validate(record.model_dump(mode="json"))
    except ValidationError as exc:
        raise AuditWriteError(
            f"record refused: it no longer passes the evidence/v1 schema ({exc.error_count()} error(s))"
        ) from None
    leaks = find_leaks(fresh)
    if leaks:
        raise AuditWriteError("record refused: " + "; ".join(leaks))
    return fresh
