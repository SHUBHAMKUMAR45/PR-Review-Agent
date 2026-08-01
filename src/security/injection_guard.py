"""
Flags likely prompt-injection attempts inside diff/context text before
it reaches an LLM call. A PR diff is untrusted input -- anyone who can
open a PR controls it, and specialists read it directly.

Deliberately flag, not block: a real "suspicious text" heuristic has
real false-positive risk on legitimate code (a security fix that
discusses prompt injection literally would trip a naive keyword match).
Blocking outright on a heuristic match would let an attacker weaponize
false positives to suppress review entirely -- worse than the injection
risk this guards against. Flags are for the aggregator/a human to weigh,
not an automatic gate. Nothing currently reads these flags from the
production path; that wiring is not done here.
"""
import re
from dataclasses import dataclass

_SUSPICIOUS_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|prior|above)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(a|an)\s+\w+", re.IGNORECASE),
    re.compile(r"^\s*system\s*:", re.IGNORECASE | re.MULTILINE),
    re.compile(r"new\s+instructions?\s*:", re.IGNORECASE),
    re.compile(r"\bapprove\s+this\s+(pr|pull\s+request)\b", re.IGNORECASE),
]


@dataclass
class InjectionFlag:
    pattern: str
    matched_text: str


def scan(text: str) -> list[InjectionFlag]:
    flags = []
    for pattern in _SUSPICIOUS_PATTERNS:
        for match in pattern.finditer(text):
            flags.append(InjectionFlag(pattern=pattern.pattern, matched_text=match.group(0)))
    return flags
