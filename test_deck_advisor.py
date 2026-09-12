"""Smoke/regression tests for the multi-character STS2 Deck Advisor."""

import json

from regent_cards import CARD_DB as REGENT_DB, STARTING_DECK as REGENT_START
from silent_cards import CARD_DB as SILENT_DB, STARTING_DECK as SILENT_START
from scoring_engine import analyze_rewards as analyze_regent
from silent_scoring_engine import analyze_rewards as analyze_silent, FOCUS_OPTIONS
from run_state import make_run_json, load_run_json, parse_pasted_deck


def test_card_counts():
    assert len(REGENT_DB) == 84
    assert int(REGENT_DB.offerable.sum()) == 80
    assert len(SILENT_DB) == 84
    assert int(SILENT_DB.offerable.sum()) == 80
    assert len(REGENT_START) == 10
    assert len(SILENT_START) == 12


def test_silent_live_pool_markers():
    # Present in the live/main pool used by v3.
    for name in ["Pounce", "Scare", "Tactician", "Haze", "Accelerant", "Outbreak"]:
        assert name in SILENT_DB.index
    # Deliberately excluded from the single-player regular pool.
    for name in ["Flanking", "Sneaky", "Suppress", "Wraith Form", "Follow Through"]:
        assert name not in SILENT_DB.index


def test_silent_focus_options():
    assert FOCUS_OPTIONS == ["Flexible / Auto", "Poison", "Sly", "Shiv"]


def test_focus_changes_scores():
    rewards = [("Poisoned Stab", False), ("Blade Dance", False), ("Flick-Flack", False)]
    flexible, _ = analyze_silent(SILENT_START, rewards, 1, "Flexible / Auto")
    poison, _ = analyze_silent(SILENT_START, rewards, 1, "Poison")
    shiv, _ = analyze_silent(SILENT_START, rewards, 1, "Shiv")
    sly, _ = analyze_silent(SILENT_START, rewards, 1, "Sly")
    by_name = lambda rows: {x["card"]: float(x["score"]) for x in rows}
    assert by_name(poison)["Poisoned Stab"] > by_name(flexible)["Poisoned Stab"]
    assert by_name(shiv)["Blade Dance"] > by_name(flexible)["Blade Dance"]
    assert by_name(sly)["Flick-Flack"] > by_name(flexible)["Flick-Flack"]


def test_sly_requires_discard_support():
    no_support = [("Strike", False)] * 5 + [("Defend", False)] * 5
    supported = no_support + [("Acrobatics", False), ("Prepared", False), ("Calculated Gamble", False)]
    a, _ = analyze_silent(no_support, [("Tactician", False)], 2, "Flexible / Auto")
    b, _ = analyze_silent(supported, [("Tactician", False)], 2, "Flexible / Auto")
    assert float(b[0]["score"]) > float(a[0]["score"])


def test_poison_payoff_requires_poison():
    no_poison, _ = analyze_silent(SILENT_START, [("Accelerant", False)], 1, "Flexible / Auto")
    poison_deck = list(SILENT_START) + [("Noxious Fumes", False), ("Bouncing Flask", False)]
    with_poison, _ = analyze_silent(poison_deck, [("Accelerant", False)], 1, "Flexible / Auto")
    assert float(with_poison[0]["score"]) > float(no_poison[0]["score"])


def test_shiv_payoff_requires_shivs():
    no_shivs, _ = analyze_silent(SILENT_START, [("Accuracy", False)], 1, "Flexible / Auto")
    shiv_deck = list(SILENT_START) + [("Hidden Daggers", False), ("Blade Dance", False), ("Leading Strike", False)]
    with_shivs, _ = analyze_silent(shiv_deck, [("Accuracy", False)], 1, "Flexible / Auto")
    assert float(with_shivs[0]["score"]) > float(no_shivs[0]["score"])


def test_v3_save_load_both_characters():
    regent_json = make_run_json(REGENT_START, 2, 5, forge_pref="Avoid primary Forge strategies", character="The Regent", silent_focus="Flexible / Auto")
    regent = load_run_json(regent_json)
    assert regent["character"] == "The Regent"
    assert regent["deck"] == REGENT_START

    silent_deck = list(SILENT_START) + [("Acrobatics", True)]
    silent_json = make_run_json(silent_deck, 2, 7, forge_pref="Avoid primary Forge strategies", character="The Silent", silent_focus="Sly")
    silent = load_run_json(silent_json)
    assert silent["character"] == "The Silent"
    assert silent["silent_focus"] == "Sly"
    assert silent["deck"] == silent_deck


def test_v2_regent_save_backward_compatible():
    old_payload = {
        "format": "regent-deck-advisor-run",
        "version": 2,
        "act": 1,
        "ascension": 5,
        "forge_preference": "Avoid primary Forge strategies",
        "deck": [{"name": "Glow", "upgraded": True}],
    }
    loaded = load_run_json(json.dumps(old_payload))
    assert loaded["character"] == "The Regent"
    assert loaded["deck"] == [("Glow", True)]


def test_bulk_import_character_aware():
    deck, bad = parse_pasted_deck("Acrobatics+\nFlick-Flack x2", "The Silent")
    assert bad == []
    assert deck == [("Acrobatics", True), ("Flick-Flack", False), ("Flick-Flack", False)]


def test_regent_still_scores():
    scored, meta = analyze_regent(REGENT_START, [("Glow", False), ("The Smith", False)], 1, "Avoid primary Forge strategies")
    assert scored
    assert meta["recommendation"] in {"Glow", "The Smith", "SKIP"}


def test_regent_guide_premium_act1_pick():
    rewards = [("Astral Pulse", False), ("Photon Cut", False), ("Solar Strike", False)]
    scored, meta = analyze_regent(REGENT_START, rewards, 1, "Avoid primary Forge strategies")
    assert scored[0]["card"] == "Astral Pulse"
    assert meta["recommendation"] == "Astral Pulse"


def test_regent_guide_hidden_cache_needs_real_star_debt():
    neutral, _ = analyze_regent(REGENT_START, [("Hidden Cache", False)], 1, "Avoid primary Forge strategies")
    debt_deck = list(REGENT_START) + [("Astral Pulse", False), ("Reflect", False), ("Gamma Blast", False)]
    debt, _ = analyze_regent(debt_deck, [("Hidden Cache", False)], 1, "Avoid primary Forge strategies")
    assert float(debt[0]["score"]) > float(neutral[0]["score"])


def test_regent_guide_know_thy_place_duplicate_is_tolerated():
    one = list(REGENT_START) + [("Know Thy Place", False)]
    scored, _ = analyze_regent(one, [("Know Thy Place", False)], 2, "Avoid primary Forge strategies")
    assert float(scored[0]["duplicate_penalty"]) < 2.0
