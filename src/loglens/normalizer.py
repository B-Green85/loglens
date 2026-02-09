import re

# Ordered list of (pattern, replacement) pairs applied to each log line.
# Order matters: more specific patterns (like timestamps) come before
# the generic numeric pattern to avoid partial matches.
NORMALIZATION_RULES: list[tuple[re.Pattern[str], str]] = [
    # ISO-8601 timestamps: 2024-01-15T10:30:45.123Z, 2024-01-15T10:30:45+00:00
    (re.compile(
        r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}"
        r"(?:\.\d+)?"
        r"(?:Z|[+-]\d{2}:?\d{2})?"
    ), "<TIMESTAMP>"),

    # Common syslog/Apache datetime: Jan 15 10:30:45, 15/Jan/2024:10:30:45
    (re.compile(
        r"(?:[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})"
        r"|(?:\d{1,2}/[A-Z][a-z]{2}/\d{4}:\d{2}:\d{2}:\d{2}(?:\s+[+-]\d{4})?)"
    ), "<TIMESTAMP>"),

    # Date-only formats: 2024-01-15, 01/15/2024
    (re.compile(
        r"\d{4}-\d{2}-\d{2}"
        r"|(?:\d{2}/\d{2}/\d{4})"
    ), "<DATE>"),

    # UUIDs: 550e8400-e29b-41d4-a716-446655440000
    (re.compile(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
    ), "<UUID>"),

    # Hex strings longer than 8 characters (with or without 0x prefix)
    (re.compile(r"\b0x[0-9a-fA-F]{9,}\b"), "<HEX>"),
    (re.compile(r"\b[0-9a-fA-F]{9,}\b"), "<HEX>"),

    # Numeric IDs / numbers: sequences of digits
    (re.compile(r"\b\d+\b"), "<NUM>"),
]


def normalize_line(line: str) -> str:
    """Apply all normalization rules to a log line, replacing variable
    tokens with fixed placeholders."""
    result = line
    for pattern, replacement in NORMALIZATION_RULES:
        result = pattern.sub(replacement, result)
    return result
