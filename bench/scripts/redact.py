#!/usr/bin/env python3
"""Redact PII (phone numbers) from raw benchmark data and exports.

Reproducible, inspectable scrub. Every real phone number is replaced with a
fixed, visibly fake placeholder in the 555-0100 range (reserved by the NANP for
fictional use). The mapping is deterministic and pairing preserving: the harness
leg and the agent leg get distinct placeholders, so leg-to-leg event pairing
survives redaction.

The real-number -> placeholder mapping is loaded from a local file
(``redact_map.json`` next to this script) that is intentionally NOT committed, so
the real numbers are never published. What is inspectable here is the scrub
logic; the numbers it removes are the thing being removed. On a checkout without
that file, this script only normalizes the earlier ``+1XXXXXXXXXX`` placeholder
and verifies that nothing real slipped through, which is enough to confirm the
committed data is clean.

Call control IDs and call session IDs are left intact: they are ephemeral and
needed for event pairing, and they are not account identifiers.

Usage:
    python bench/scripts/redact.py <file> [<file> ...]

Idempotent: re-running on already-scrubbed files is a no-op.
"""

from __future__ import annotations

import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_MAP_FILE = os.path.join(_HERE, "redact_map.json")  # gitignored: {real: placeholder}

# Normalize the placeholder left by the first (non-pairing) export pass so the
# exports match the scheme used for the raw data. Safe to publish (already fake).
_LEGACY = {"+1XXXXXXXXXX": "+15550100000"}

_E164 = re.compile(r"\+1\d{10}")


def _load_map() -> dict[str, str]:
    if os.path.exists(_MAP_FILE):
        with open(_MAP_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def redact_text(text: str, mapping: dict[str, str]) -> tuple[str, int]:
    """Return (redacted_text, replacement_count). Warns on any unmapped number."""
    count = 0
    for real, fake in {**mapping, **_LEGACY}.items():
        c = text.count(real)
        if c:
            text = text.replace(real, fake)
            count += c
    # Anything +1555xxxxxxx is a fictional-range placeholder or test fixture and
    # is left as-is. Anything else that looks like a real E.164 number is a miss.
    leftovers = sorted({m for m in _E164.findall(text) if not m.startswith("+1555")})
    if leftovers:
        print(f"  WARNING: unmapped E.164 numbers remain: {leftovers}",
              file=sys.stderr)
    return text, count


def main(paths: list[str]) -> int:
    mapping = _load_map()
    total = 0
    for path in paths:
        with open(path, encoding="utf-8") as f:
            original = f.read()
        redacted, n = redact_text(original, mapping)
        if redacted != original:
            with open(path, "w", encoding="utf-8") as f:
                f.write(redacted)
        print(f"  {path}: {n} replacements")
        total += n
    print(f"total replacements: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
