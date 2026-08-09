from collections import Counter
from datetime import datetime

import pandas as pd
import streamlit as st

from regent_cards import CARD_DB as REGENT_CARD_DB, STARTING_DECK as REGENT_STARTING_DECK
from scoring_engine import (
    FORGE_PENALTIES,
    analyze_rewards as analyze_regent_rewards,
    deck_health as regent_deck_health,
)
from silent_cards import CARD_DB as SILENT_CARD_DB, STARTING_DECK as SILENT_STARTING_DECK
from silent_scoring_engine import (
    FOCUS_OPTIONS,
    analyze_rewards as analyze_silent_rewards,
    deck_health as silent_deck_health,
    engine_priorities as silent_engine_priorities,
)
from run_state import deck_label, load_run_json, make_run_json, parse_pasted_deck

st.set_page_config(
    page_title="Slay the Spire 2 Deck Advisor",
    page_icon="🃏",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1500px;}
    .small-note {font-size: 0.84rem; opacity: 0.75;}
    div[data-testid="stMetric"] {border: 1px solid rgba(128,128,128,.18); padding: 10px; border-radius: 10px;}
    </style>
    """,
    unsafe_allow_html=True,
)

CHARACTERS = ["The Regent", "The Silent"]


def resources(character):
    if character == "The Silent":
        return {
            "db": SILENT_CARD_DB,
            "starting_deck": SILENT_STARTING_DECK,
            "icon": "🗡️",
            "short": "Silent",
        }
    return {
        "db": REGENT_CARD_DB,
        "starting_deck": REGENT_STARTING_DECK,
        "icon": "👑",
        "short": "Regent",
    }


def init_state():
    defaults = {
        "character": "The Regent",
        "character_picker": "The Regent",
        "deck": list(REGENT_STARTING_DECK),
        "act": 1,
        "ascension": 0,
        "forge_pref": "Avoid primary Forge strategies",
        "silent_focus": "Flexible / Auto",
        "analysis": None,
        "analysis_signature": None,
        "last_message": "",
        "paste_text": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def invalidate_analysis(message=""):
    st.session_state.analysis = None
    st.session_state.analysis_signature = None
    if message:
        st.session_state.last_message = message


def switch_character(character):
    info = resources(character)
    st.session_state.character = character
    st.session_state.deck = list(info["starting_deck"])
    st.session_state.paste_text = ""
    invalidate_analysis(f"Switched to {character}; starting deck loaded.")


def add_to_deck(name, upgraded=False, qty=1):
    st.session_state.deck.extend([(name, bool(upgraded))] * int(qty))
    invalidate_analysis(f"Added {deck_label(name, upgraded)} x{qty}.")


def remove_one(name, upgraded):
    target = (name, upgraded)
    if target in st.session_state.deck:
        st.session_state.deck.remove(target)
        invalidate_analysis(f"Removed one {deck_label(name, upgraded)}.")


def active_preference():
    if st.session_state.character == "The Silent":
        return st.session_state.silent_focus
    return st.session_state.forge_pref


def reward_signature(rewards):
    return (
        st.session_state.character,
        tuple(rewards),
        int(st.session_state.act),
        active_preference(),
        tuple(st.session_state.deck),
    )


def card_rows_for_display(deck, card_db):
    counts = Counter(deck)
    rows = []
    for (name, upgraded), qty in sorted(counts.items(), key=lambda x: (x[0][0], x[0][1])):
        rows.append({
            "Card": deck_label(name, upgraded),
            "Qty": qty,
            "Type": card_db.at[name, "type"],
            "Rarity": card_db.at[name, "rarity"],
        })
    return rows


def health_table(rows):
    return pd.DataFrame([
        {
            "Deck attribute": r["label"],
            "Status": "🔴 Low" if r["status"] == "Low" else ("🟢 Good" if r["status"] == "Good" else "🔵 High"),
            "Relative coverage": min(180, round(r["ratio"] * 100)),
        }
        for r in rows
    ])


def render_regent_health(deck, act):
    health = regent_deck_health(deck, act)
    m = health["metrics"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Deck size", m["size"])
    c2.metric("Star supply hint", f"{m['star_gen']:.1f}")
    c3.metric("Star demand hint", f"{m['star_demand']:.1f}")
    c4.metric("Forge pieces", m["forge_cards"])

    st.caption(f"**Star economy:** {health['star_label']}")

    priority_labels = [p["label"] for p in health["priorities"]]
    star_label = health["star_label"]
    if star_label in {"Star-starved", "Star generation somewhat light"}:
        priority_labels.insert(0, "Star Generation")
    elif star_label in {"Star-rich / needs payoff", "Star-rich / can support more payoff"}:
        priority_labels.insert(0, "Star Payoff")
    priority_labels = list(dict.fromkeys(priority_labels))[:3]
    if priority_labels:
        st.info("Current priorities: **" + " > ".join(priority_labels) + "**")
    else:
        st.success("No major role deficit detected for the current act.")

    st.dataframe(
        health_table(health["rows"]),
        hide_index=True,
        use_container_width=True,
        column_config={"Relative coverage": st.column_config.ProgressColumn("Relative coverage", min_value=0, max_value=180, format="%d%%")},
    )


def render_silent_health(deck, act, focus):
    health = silent_deck_health(deck, act)
    m = health["metrics"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Deck size", m["size"])
    c2.metric("Poison supply", f"{m['poison_sources']:.1f}")
    c3.metric("Discard access", f"{m['discard_outlets']:.1f}")
    c4.metric("Shiv supply", f"{m['shiv_generation']:.1f}")

    selected = focus if focus != "Flexible / Auto" else f"Auto → {health['inferred_focus']}"
    st.caption(f"**Selected direction:** {selected}")

    e1, e2, e3 = st.columns(3)
    e1.caption("**Poison:** " + health["engine_labels"]["Poison"])
    e2.caption("**Sly:** " + health["engine_labels"]["Sly"])
    e3.caption("**Shiv:** " + health["engine_labels"]["Shiv"])

    priority_labels = silent_engine_priorities(deck, focus) + [p["label"] for p in health["priorities"]]
    priority_labels = list(dict.fromkeys(priority_labels))[:3]
    if priority_labels:
        st.info("Current priorities: **" + " > ".join(priority_labels) + "**")
    else:
        st.success("No major role or engine imbalance detected for the current act.")

    st.dataframe(
        health_table(health["rows"]),
        hide_index=True,
        use_container_width=True,
        column_config={"Relative coverage": st.column_config.ProgressColumn("Relative coverage", min_value=0, max_value=180, format="%d%%")},
    )


def render_analysis(scored, meta, character):
    rec = meta["recommendation"]
    if rec == "SKIP":
        st.warning(f"### Recommendation: SKIP\nBest offer did not clear the current skip threshold of **{meta['skip_threshold']}**.")
    else:
        top = next(x for x in scored if x["card"] == rec)
        up = "+" if top["upgraded"] else ""
        st.success(f"### Recommendation: {rec}{up}\n**{top['score']}/100** · skip threshold {meta['skip_threshold']}")

    if character == "The Silent" and meta.get("focus"):
        detected = meta.get("inferred_focus", "Undeveloped")
        st.caption(f"Silent direction used for scoring: **{meta['focus']}** · current deck reads as **{detected}**")

    for rank, item in enumerate(scored, 1):
        name = item["card"] + ("+" if item["upgraded"] else "")
        with st.container(border=True):
            st.markdown(f"#### {rank}. {name} — {item['score']}/100")
            st.progress(int(round(item["score"])))
            st.caption(item["summary"])

            positives = [(v, t) for v, t in item["details"] if v >= 1.5][:5]
            negatives = [(v, t) for v, t in item["details"] if v <= -1.5][:4]
            if positives or negatives:
                pc, nc = st.columns(2)
                with pc:
                    if positives:
                        st.markdown("**Why it fits**")
                        for value, text in positives:
                            st.markdown(f"- **+{float(value):.1f}** — {text}")
                with nc:
                    if negatives:
                        st.markdown("**What holds it back**")
                        for value, text in negatives:
                            st.markdown(f"- **{float(value):.1f}** — {text}")

            with st.expander("Score breakdown"):
                if character == "The Silent":
                    parts = [
                        ("Standalone", item["base"]),
                        ("Deck needs", item["need"]),
                        ("Engine synergy", item["generic_synergy"]),
                        ("Direct pair synergy", item["pair_synergy"]),
                        ("Selected-direction bias", item["focus_bonus"]),
                        ("Upgrade", item["upgrade"]),
                        ("Duplicate penalty", -item["duplicate_penalty"]),
                        ("Deck-size pressure", -item["size_penalty"]),
                    ]
                else:
                    parts = [
                        ("Standalone", item["base"]),
                        ("Deck needs", item["need"]),
                        ("Generic synergy", item["generic_synergy"]),
                        ("Direct pair synergy", item["pair_synergy"]),
                        ("Upgrade", item["upgrade"]),
                        ("Duplicate penalty", -item["duplicate_penalty"]),
                        ("Forge preference", -item["forge_penalty"]),
                        ("Deck-size pressure", -item["size_penalty"]),
                    ]
                st.dataframe(pd.DataFrame(parts, columns=["Component", "Contribution"]), hide_index=True, use_container_width=True)


init_state()

# ----- Sidebar: persistence + run settings -----
with st.sidebar:
    st.header("Save / load")
    run_json = make_run_json(
        st.session_state.deck,
        st.session_state.act,
        st.session_state.ascension,
        character=st.session_state.character,
        forge_pref=st.session_state.forge_pref,
        silent_focus=st.session_state.silent_focus,
    )
    short = resources(st.session_state.character)["short"]
    st.download_button(
        "⬇️ Download run",
        data=run_json,
        file_name=f"{short}_Run_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
        mime="application/json",
        use_container_width=True,
    )
    uploaded = st.file_uploader("Load run file", type=["json"])
    if st.button("Load uploaded run", use_container_width=True, disabled=uploaded is None):
        try:
            loaded = load_run_json(uploaded.getvalue())
            st.session_state.character = loaded["character"]
            st.session_state.character_picker = loaded["character"]
            st.session_state.deck = loaded["deck"]
            st.session_state.act = loaded["act"]
            st.session_state.ascension = loaded["ascension"]
            if loaded["forge_preference"] in FORGE_PENALTIES:
                st.session_state.forge_pref = loaded["forge_preference"]
            if loaded["silent_focus"] in FOCUS_OPTIONS:
                st.session_state.silent_focus = loaded["silent_focus"]
            invalidate_analysis("Run loaded successfully.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not load run: {exc}")

    st.divider()
    st.header("Current run")
    st.selectbox("Character", CHARACTERS, key="character_picker")
    if st.session_state.character_picker != st.session_state.character:
        switch_character(st.session_state.character_picker)
        st.rerun()

    st.segmented_control("Act", [1, 2, 3], key="act")
    st.slider(
        "Ascension", 0, 10, key="ascension",
        help="Saved with the run. Ascension is not yet a direct numerical scoring input.",
    )

    if st.session_state.character == "The Regent":
        st.selectbox("Forge preference", list(FORGE_PENALTIES.keys()), key="forge_pref")
        st.caption("Regent keeps the original proven Colab/Streamlit scoring logic unchanged.")
    else:
        st.selectbox(
            "Deck direction",
            FOCUS_OPTIONS,
            key="silent_focus",
            help="A soft bias, not a hard lock. The advisor can still choose an off-direction card when it solves a major deck need.",
        )
        st.caption("Poison, Sly, and Shiv are steering preferences. Engine balance and survival needs still matter more than blindly matching a tag.")

    st.divider()
    if st.session_state.character == "The Regent":
        st.caption("Regent · 84 standard single-player cards · Colorless, multiplayer-only, and special cards excluded.")
    else:
        st.caption("Silent · 84 standard single-player cards (80 rewards + 4 Basics) · Colorless, multiplayer-only, and Ancient cards excluded.")

character = st.session_state.character
info = resources(character)
CARD_DB = info["db"]
STARTING_DECK = info["starting_deck"]
reward_names = sorted(CARD_DB[CARD_DB["offerable"]].index.tolist())
all_names = sorted(CARD_DB.index.tolist())

# ----- Main -----
st.title(f"{info['icon']} {character} Deck Advisor")
if character == "The Regent":
    st.caption("Build the current Regent deck, enter a reward screen, and rank the options by deck fit — including SKIP.")
else:
    st.caption("Build the current Silent deck and steer recommendations toward Poison, Sly, or Shiv without ignoring critical deck needs.")

if st.session_state.last_message:
    st.toast(st.session_state.last_message)
    st.session_state.last_message = ""

left, right = st.columns([1.02, 0.98], gap="large")

with left:
    st.header("1. Current deck")
    b1, b2 = st.columns(2)
    if b1.button("Load starting deck", type="primary", use_container_width=True):
        st.session_state.deck = list(STARTING_DECK)
        invalidate_analysis("Starting deck loaded.")
        st.rerun()
    if b2.button("Clear deck", use_container_width=True):
        st.session_state.deck = []
        invalidate_analysis("Deck cleared.")
        st.rerun()

    with st.form(f"add_card_form_{info['short'].lower()}", clear_on_submit=False):
        c1, c2, c3 = st.columns([3, 1, 1])
        add_name = c1.selectbox("Card", ["— Select a card —"] + all_names)
        add_qty = c2.number_input("Qty", min_value=1, max_value=10, value=1, step=1)
        add_upgraded = c3.checkbox("Upgraded")
        submitted = st.form_submit_button("➕ Add to deck", use_container_width=True)
        if submitted and add_name != "— Select a card —":
            add_to_deck(add_name, add_upgraded, add_qty)
            st.rerun()

    rows = card_rows_for_display(st.session_state.deck, CARD_DB)
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=min(420, 65 + 35 * len(rows)))

        counts = Counter(st.session_state.deck)
        remove_options = [(f"{deck_label(n,u)} x{q}", (n,u)) for (n,u), q in sorted(counts.items(), key=lambda x: x[0][0])]
        labels = [x[0] for x in remove_options]
        lookup = {label: val for label, val in remove_options}
        rc1, rc2 = st.columns([3, 1])
        remove_label = rc1.selectbox("Remove a card", labels, key=f"remove_{info['short']}")
        if rc2.button("Remove one", use_container_width=True, key=f"remove_btn_{info['short']}"):
            n, u = lookup[remove_label]
            remove_one(n, u)
            st.rerun()
    else:
        st.info("Deck is empty. Load the starting deck or add cards manually.")

    with st.expander("Bulk import deck text"):
        placeholder = "Glow\nGather Light+\nStrike x2" if character == "The Regent" else "Acrobatics\nFlick-Flack+\nDefend x2"
        paste = st.text_area("One card per line", value=st.session_state.paste_text, placeholder=placeholder, height=130, key=f"paste_{info['short']}")
        if st.button("Import pasted cards", key=f"import_{info['short']}"):
            imported, failures = parse_pasted_deck(paste, character)
            st.session_state.paste_text = paste
            st.session_state.deck.extend(imported)
            invalidate_analysis(f"Imported {len(imported)} card(s).")
            if failures:
                st.warning("Could not match: " + ", ".join(failures))
            st.rerun()

    st.subheader("Deck health")
    if character == "The Regent":
        render_regent_health(st.session_state.deck, st.session_state.act)
    else:
        render_silent_health(st.session_state.deck, st.session_state.act, st.session_state.silent_focus)

with right:
    st.header("2. Current reward screen")
    reward_values = []
    slug = info["short"].lower()
    for i in range(1, 4):
        a, b = st.columns([4, 1])
        name = a.selectbox(f"Reward {i}", ["—"] + reward_names, key=f"reward_{slug}_{i}")
        upgraded = b.checkbox("Upgraded", key=f"reward_{slug}_{i}_upg")
        if name != "—":
            reward_values.append((name, upgraded))

    current_sig = reward_signature(reward_values)
    if st.button("🔎 Analyze rewards", type="primary", use_container_width=True, key=f"analyze_{slug}"):
        if character == "The Regent":
            scored, meta = analyze_regent_rewards(
                st.session_state.deck,
                reward_values,
                st.session_state.act,
                st.session_state.forge_pref,
            )
        else:
            scored, meta = analyze_silent_rewards(
                st.session_state.deck,
                reward_values,
                st.session_state.act,
                st.session_state.silent_focus,
            )
        st.session_state.analysis = (scored, meta)
        st.session_state.analysis_signature = current_sig

    if st.session_state.analysis and st.session_state.analysis_signature == current_sig:
        scored, meta = st.session_state.analysis
        if not scored:
            st.info("Enter at least one reward card.")
        else:
            render_analysis(scored, meta, character)
            rec = meta["recommendation"]
            if rec != "SKIP":
                top = next(x for x in scored if x["card"] == rec)
                label = rec + ("+" if top["upgraded"] else "")
                if st.button(f"✅ Add {label} to deck", use_container_width=True, key=f"add_rec_{slug}"):
                    add_to_deck(rec, top["upgraded"], 1)
                    st.rerun()
    elif st.session_state.analysis:
        st.info("Reward/deck settings changed. Click **Analyze rewards** again to refresh the recommendation.")
    else:
        st.info("Enter the cards shown on the reward screen and click **Analyze rewards**.")

st.divider()
with st.expander("Card database / scoring notes"):
    if character == "The Regent":
        st.write(
            "Regent uses the original v2 scoring engine unchanged. Forge-heavy cards are penalized according to the selected preference, "
            "while incidental Forge on otherwise useful cards is not banned."
        )
        db_view = CARD_DB.reset_index()[["name", "type", "rarity", "energy_cost", "base_quality", "forge_dependency", "summary"]].rename(columns={
            "name": "Card", "type": "Type", "rarity": "Rarity", "energy_cost": "Cost", "base_quality": "Base quality", "forge_dependency": "Forge dependence", "summary": "Evaluation note"
        })
    else:
        st.write(
            "Silent scoring balances general deck needs with three engine systems: Poison source/payoff balance, Sly card/discard-outlet balance, "
            "and Shiv generator/payoff balance. The chosen direction is deliberately a soft bias so the advisor can still plug major weaknesses."
        )
        db_view = CARD_DB.reset_index()[["name", "type", "rarity", "energy_cost", "base_quality", "tags", "summary"]].rename(columns={
            "name": "Card", "type": "Type", "rarity": "Rarity", "energy_cost": "Cost", "base_quality": "Base quality", "tags": "Scoring tags", "summary": "Evaluation note"
        })
    st.dataframe(db_view, hide_index=True, use_container_width=True)
