"""Serialization and deck-text helpers for the multi-character STS2 Deck Advisor."""

import json
import re
from datetime import datetime, timezone

RUN_FILE_VERSION = 3
CHARACTERS = ("The Regent", "The Silent")


def get_card_db(character):
    if character == "The Silent":
        from silent_cards import CARD_DB
        return CARD_DB
    from regent_cards import CARD_DB
    return CARD_DB


def deck_label(name, upgraded=False):
    return name + ("+" if upgraded else "")


def parse_pasted_line(line, character="The Regent"):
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
    card_db = get_card_db(character)
    lookup = {n.lower(): n for n in card_db.index}
    name = lookup.get(name.lower(), name)
    if name not in card_db.index:
        return None
    return name, upgraded, qty


def parse_pasted_deck(text, character="The Regent"):
    deck, failures = [], []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        parsed = parse_pasted_line(raw, character)
        if parsed is None:
            failures.append(raw.strip())
            continue
        name, upgraded, qty = parsed
        deck.extend([(name, upgraded)] * qty)
    return deck, failures


def make_run_json(deck, act, ascension, forge_pref="Avoid primary Forge strategies", character="The Regent", silent_focus="Flexible / Auto"):
    payload = {
        "format": "sts2-deck-advisor-run",
        "version": RUN_FILE_VERSION,
        "saved_at_utc": datetime.now(timezone.utc).isoformat(),
        "character": character,
        "act": int(act),
        "ascension": int(ascension),
        "forge_preference": forge_pref,
        "silent_focus": silent_focus,
        "deck": [{"name": name, "upgraded": bool(upg)} for name, upg in deck],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def load_run_json(data):
    """Load v3 run files and remain backward-compatible with Regent v2 saves."""
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    payload = json.loads(data)

    file_format = payload.get("format")
    if file_format == "regent-deck-advisor-run":
        # v2 compatibility
        character = "The Regent"
    elif file_format == "sts2-deck-advisor-run":
        character = payload.get("character", "The Regent")
    else:
        raise ValueError("This is not a recognized STS2 Deck Advisor run file.")

    if character not in CHARACTERS:
        raise ValueError(f"Unsupported character in run file: {character}")

    card_db = get_card_db(character)
    deck = []
    for item in payload.get("deck", []):
        name = item.get("name")
        if name not in card_db.index:
            raise ValueError(f"Unknown {character} card in run file: {name}")
        deck.append((name, bool(item.get("upgraded", False))))

    return {
        "character": character,
        "deck": deck,
        "act": int(payload.get("act", 1)),
        "ascension": int(payload.get("ascension", 0)),
        "forge_preference": payload.get("forge_preference", "Avoid primary Forge strategies"),
        "silent_focus": payload.get("silent_focus", "Flexible / Auto"),
    }
