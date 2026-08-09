"""Serialization and deck-text helpers for Regent Deck Advisor."""

import json
import re
from datetime import datetime, timezone

from regent_cards import CARD_DB

RUN_FILE_VERSION = 2


def deck_label(name, upgraded=False):
    return name + ("+" if upgraded else "")


def parse_pasted_line(line):
    """Accept formats such as Glow+, Glow x2, Glow+ x2, or Glow x 2."""
    line = line.strip()
    if not line:
        return None
    m = re.match(r"^(.*?)(\+)?(?:\s+x\s*(\d+)|\s+x(\d+))?$", line, flags=re.I)
    if not m:
        return None
    name = m.group(1).strip()
    upgraded = bool(m.group(2))
    qty = int(m.group(3) or m.group(4) or 1)
    lookup = {n.lower(): n for n in CARD_DB.index}
    name = lookup.get(name.lower(), name)
    if name not in CARD_DB.index:
        return None
    return name, upgraded, qty


def parse_pasted_deck(text):
    deck, failures = [], []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        parsed = parse_pasted_line(raw)
        if parsed is None:
            failures.append(raw.strip())
            continue
        name, upgraded, qty = parsed
        deck.extend([(name, upgraded)] * qty)
    return deck, failures


def make_run_json(deck, act, ascension, forge_pref):
    payload = {
        "format": "regent-deck-advisor-run",
        "version": RUN_FILE_VERSION,
        "saved_at_utc": datetime.now(timezone.utc).isoformat(),
        "act": int(act),
        "ascension": int(ascension),
        "forge_preference": forge_pref,
        "deck": [{"name": name, "upgraded": bool(upg)} for name, upg in deck],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def load_run_json(data):
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    payload = json.loads(data)
    if payload.get("format") != "regent-deck-advisor-run":
        raise ValueError("This is not a Regent Deck Advisor run file.")
    deck = []
    for item in payload.get("deck", []):
        name = item.get("name")
        if name not in CARD_DB.index:
            raise ValueError(f"Unknown Regent card in run file: {name}")
        deck.append((name, bool(item.get("upgraded", False))))
    return {
        "deck": deck,
        "act": int(payload.get("act", 1)),
        "ascension": int(payload.get("ascension", 0)),
        "forge_preference": payload.get("forge_preference", "Avoid primary Forge strategies"),
    }
