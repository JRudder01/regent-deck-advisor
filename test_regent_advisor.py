from regent_cards import CARD_DB, STARTING_DECK
from run_state import make_run_json, load_run_json, parse_pasted_deck
from scoring_engine import analyze_rewards, deck_health


def test_database_counts():
    assert len(CARD_DB) == 84
    assert int(CARD_DB["offerable"].sum()) == 80
    assert len(STARTING_DECK) == 10


def test_reward_analysis_runs():
    scored, meta = analyze_rewards(
        list(STARTING_DECK),
        [("Glow", False), ("The Smith", False), ("Gather Light", False)],
        act=1,
        forge_pref="Avoid primary Forge strategies",
    )
    assert len(scored) == 3
    assert meta["recommendation"] in {x["card"] for x in scored} | {"SKIP"}
    assert scored[0]["score"] >= scored[-1]["score"]


def test_save_load_round_trip():
    raw = make_run_json(STARTING_DECK, 2, 5, "Avoid primary Forge strategies")
    loaded = load_run_json(raw)
    assert loaded["deck"] == STARTING_DECK
    assert loaded["act"] == 2
    assert loaded["ascension"] == 5


def test_text_import():
    deck, failures = parse_pasted_deck("Glow+\nStrike x2\nGather Light")
    assert failures == []
    assert len(deck) == 4
    assert ("Glow", True) in deck


def test_health():
    out = deck_health(STARTING_DECK, 1)
    assert len(out["rows"]) == 6
