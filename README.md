# Regent Deck Advisor — Streamlit v2

A Streamlit migration of the working Colab Regent Deck Synergy Helper.

## What is included

- 84 standard single-player Regent cards (80 reward-pool cards + 4 starters)
- Existing Colab v1 scoring weights and direct synergy rules preserved
- Star supply/demand awareness
- Forge-primary preference penalty
- Deck-role health and current-priority panel
- Reward ranking with SKIP threshold
- One-click add of the recommended card
- Save/load a run as JSON
- Bulk deck-text import
- Ascension stored in the run file for convenience (not yet used as a scoring weight)

## Run locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Create a GitHub repository.
2. Upload all files from this folder to the repository root.
3. In Streamlit Community Cloud, create a new app from that repository.
4. Choose `app.py` as the entrypoint.
5. Deploy.

No secrets, API keys, or external database are required for this version.

## Run-file format

Use **Save run** in the sidebar to download a JSON snapshot. Use **Load run file** to resume it later, including deck, act, ascension, and Forge preference.

## Scope

This version intentionally excludes Colorless cards, other-class cards, special/Ancient cards, relics, potions, shops, and event decisions. Those can be layered on after the Regent-only card picker is validated further.
