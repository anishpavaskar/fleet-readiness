"""Small helpers for deterministic version comparisons in validators."""

from __future__ import annotations


def parse_version(version: str) -> tuple[int, int, int]:
    """Parse a dotted version string into a comparable integer tuple."""

    parts = version.split(".")
    normalized = [int(part) if part.isdigit() else 0 for part in parts[:3]]
    while len(normalized) < 3:
        normalized.append(0)
    return tuple(normalized)


def format_version(version: tuple[int, int, int]) -> str:
    """Format a version tuple for human-readable responses."""

    return ".".join(str(part) for part in version)
