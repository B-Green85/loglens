from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from loglens.normalizer import normalize_line


@dataclass
class Signature:
    """A group of log lines that share the same normalized pattern."""
    pattern: str
    count: int = 0
    sample: str = ""


def analyze_lines(lines: Iterable[str]) -> list[Signature]:
    """Group log lines by their normalized pattern.

    Returns a list of Signatures sorted by descending count,
    with ties broken by pattern string for deterministic ordering.
    """
    groups: dict[str, Signature] = {}

    for line in lines:
        stripped = line.rstrip("\n")
        if not stripped:
            continue
        pattern = normalize_line(stripped)
        if pattern not in groups:
            groups[pattern] = Signature(pattern=pattern, count=1, sample=stripped)
        else:
            groups[pattern].count += 1

    signatures = list(groups.values())
    signatures.sort(key=lambda s: (-s.count, s.pattern))
    return signatures
