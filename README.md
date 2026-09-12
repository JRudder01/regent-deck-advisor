# Slay the Spire 2 Deck Advisor — Regent + Silent (v3)

A Streamlit card-reward advisor for **The Regent** and **The Silent**.

## What changed in v3

- Keeps the original Regent scoring engine intact.
- Adds **The Silent** with 84 standard single-player cards (80 normal reward cards + 4 Basics).
- Adds a Silent **Deck direction** selector:
  - Flexible / Auto
  - Poison
  - Sly
  - Shiv
- The Silent direction is a **soft bias**, not a hard filter. The advisor still prioritizes major damage, block, AoE, draw, and scaling needs.
- Silent engine balance is modeled explicitly:
  - Poison application vs. Poison payoffs
  - Sly cards vs. discard outlets
  - Shiv generation vs. Shiv payoffs
- Save files now store the character and Silent direction.
- Old Regent v2 `.json` run files remain loadable.
- Add-card dropdown now begins on `Select a card...` instead of defaulting to the first card.

## Files

- `app.py` — Streamlit interface for both characters
- `regent_cards.py` — Regent card data (unchanged from v2)
- `scoring_engine.py` — Regent scorer (unchanged from v2)
- `silent_cards.py` — Silent card data and evaluation tags
- `silent_scoring_engine.py` — Poison/Sly/Shiv-aware Silent scorer
- `run_state.py` — multi-character save/load + bulk import
- `requirements.txt` — deployment dependencies
- `test_deck_advisor.py` — v3 smoke/regression tests
- `test_regent_advisor.py` — original Regent tests

## Update the existing Streamlit app

Your existing GitHub repository can be updated in place. Upload the v3 files to the **root** of the repo (where `app.py` currently lives). GitHub will ask whether to replace files with the same names; replace them.

Files that should be replaced:

- `app.py`
- `run_state.py`
- `README.md`

Files that should be added:

- `silent_cards.py`
- `silent_scoring_engine.py`
- `test_deck_advisor.py`

The following Regent files are included in the ZIP for completeness but are intentionally unchanged:

- `regent_cards.py`
- `scoring_engine.py`

After the commit, Streamlit Community Cloud should pick up the GitHub changes automatically.

## Run locally (optional)

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Scope

The app intentionally excludes Colorless cards, cards from other characters, multiplayer-only class cards, and special/Ancient cards for now.

## v3.1 Regent guide-informed scoring

The Regent scorer includes qualitative heuristics adapted from XecnaR's A10 Regent guide (guide title states patch 0.104.0). These rules are used as context modifiers rather than as hard replacements for current card data.

Key additions:
- Higher Act 1 value for premium frontload/engine cards such as Astral Pulse, Reflect, Bulwark, Crash Landing, Child of the Stars, Pillar of Creation, Spectrum Shift, Big Bang, and GUARDS!!!.
- More selective Act 1 skipping behavior so mediocre cards are less likely to enter the deck just because a reward exists.
- Practical Star economy: expensive Star payoffs receive extra draw-order/debt penalties unless supply supports them, while premium speculative payoffs receive smaller penalties.
- Glow and Convergence are favored as utility-rich Star generators; Hidden Cache rises mainly when the deck has real Star debt; Solar Strike/Shining Strike are discouraged as speculative generation.
- Reduced duplicate penalty for Know Thy Place and, to a lesser extent, Parry, reflecting cases where multiple copies can form a real plan.
- Existing user Forge preference remains active; strong incidental Forge cards can still overcome a mild Forge-preference penalty when they are independently efficient.

Because the guide is from patch 0.104.0, exact historical card numbers are not copied into the database. The scorer uses the guide's strategic principles and relative evaluations only.
