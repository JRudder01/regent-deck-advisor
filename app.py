from collections import Counter
from datetime import datetime

import pandas as pd
import streamlit as st

from regent_cards import CARD_DB, STARTING_DECK
from run_state import deck_label, load_run_json, make_run_json, parse_pasted_deck
from scoring_engine import (
    FORGE_PENALTIES,
    analyze_rewards,
    deck_health,
    score_bar,
)

st.set_page_config(
    page_title="Regent Deck Advisor",
    page_icon="👑",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1500px;}
    .small-note {font-size: 0.84rem; opacity: 0.75;}
    .score-box {border: 1px solid rgba(128,128,128,.25); border-radius: 12px; padding: 14px 16px; margin-bottom: 12px;}
    .best-pick {border-width: 2px;}
    div[data-testid="stMetric"] {border: 1px solid rgba(128,128,128,.18); padding: 10px; border-radius: 10px;}
    </style>
    """,
    unsafe_allow_html=True,
)


def init_state():
    defaults = {
        "deck": list(STARTING_DECK),
        "act": 1,
        "ascension": 0,
        "forge_pref": "Avoid primary Forge strategies",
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


def add_to_deck(name, upgraded=False, qty=1):
    st.session_state.deck.extend([(name, bool(upgraded))] * int(qty))
    invalidate_analysis(f"Added {deck_label(name, upgraded)} x{qty}.")


def remove_one(name, upgraded):
    target = (name, upgraded)
    if target in st.session_state.deck:
        st.session_state.deck.remove(target)
        invalidate_analysis(f"Removed one {deck_label(name, upgraded)}.")


def reward_signature(rewards, act, forge_pref):
    return (tuple(rewards), int(act), forge_pref, tuple(st.session_state.deck))


def card_rows_for_display(deck):
    counts = Counter(deck)
    rows = []
    for (name, upgraded), qty in sorted(counts.items(), key=lambda x: (x[0][0], x[0][1])):
        rows.append({
            "Card": deck_label(name, upgraded),
            "Qty": qty,
            "Type": CARD_DB.at[name, "type"],
            "Rarity": CARD_DB.at[name, "rarity"],
        })
    return rows


def render_health(deck, act):
    health = deck_health(deck, act)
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

    table = pd.DataFrame([
        {
            "Deck attribute": r["label"],
            "Status": "🔴 Low" if r["status"] == "Low" else ("🟢 Good" if r["status"] == "Good" else "🔵 High"),
            "Relative coverage": min(180, round(r["ratio"] * 100)),
        }
        for r in health["rows"]
    ])
    st.dataframe(
        table,
        hide_index=True,
        use_container_width=True,
        column_config={"Relative coverage": st.column_config.ProgressColumn("Relative coverage", min_value=0, max_value=180, format="%d%%")},
    )


def render_analysis(scored, meta):
    rec = meta["recommendation"]
    if rec == "SKIP":
        st.warning(f"### Recommendation: SKIP\nBest offer did not clear the current skip threshold of **{meta['skip_threshold']}**.")
    else:
        top = next(x for x in scored if x["card"] == rec)
        up = "+" if top["upgraded"] else ""
        st.success(f"### Recommendation: {rec}{up}\n**{top['score']}/100** · skip threshold {meta['skip_threshold']}")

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
                            st.markdown(f"- **+{value:.1f}** — {text}")
                with nc:
                    if negatives:
                        st.markdown("**What holds it back**")
                        for value, text in negatives:
                            st.markdown(f"- **{value:.1f}** — {text}")

            with st.expander("Score breakdown"):
                breakdown = pd.DataFrame([
                    ("Standalone", item["base"]),
                    ("Deck needs", item["need"]),
                    ("Generic synergy", item["generic_synergy"]),
                    ("Direct pair synergy", item["pair_synergy"]),
                    ("Upgrade", item["upgrade"]),
                    ("Duplicate penalty", -item["duplicate_penalty"]),
                    ("Forge preference", -item["forge_penalty"]),
                    ("Deck-size pressure", -item["size_penalty"]),
                ], columns=["Component", "Contribution"])
                st.dataframe(breakdown, hide_index=True, use_container_width=True)


init_state()
reward_names = sorted(CARD_DB[CARD_DB["offerable"]].index.tolist())
all_names = sorted(CARD_DB.index.tolist())

# ----- Sidebar: persistence + run settings -----
with st.sidebar:
    st.header("Save / load")
    run_json = make_run_json(st.session_state.deck, st.session_state.act, st.session_state.ascension, st.session_state.forge_pref)
    st.download_button(
        "⬇️ Save run",
        data=run_json,
        file_name=f"Regent_Run_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
        mime="application/json",
        use_container_width=True,
    )
    uploaded = st.file_uploader("Load run file", type=["json"])
    if st.button("Load uploaded run", use_container_width=True, disabled=uploaded is None):
        try:
            loaded = load_run_json(uploaded.getvalue())
            st.session_state.deck = loaded["deck"]
            st.session_state.act = loaded["act"]
            st.session_state.ascension = loaded["ascension"]
            if loaded["forge_preference"] in FORGE_PENALTIES:
                st.session_state.forge_pref = loaded["forge_preference"]
            invalidate_analysis("Run loaded successfully.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not load run: {exc}")

    st.divider()
    st.header("Current run")
    st.segmented_control("Act", [1, 2, 3], key="act")
    st.slider(
        "Ascension", 0, 10, key="ascension",
        help="Saved with the run. v2 keeps the proven Colab scoring unchanged, so Ascension is not yet a numerical scoring input.",
    )
    st.selectbox("Forge preference", list(FORGE_PENALTIES.keys()), key="forge_pref")
    st.caption("Ascension is recorded for convenience; the current scoring engine is the same one used in the successful Colab runs.")

    st.divider()
    st.caption("Regent-only v2 · 84 standard single-player cards · Colorless and other-class cards intentionally excluded.")

# ----- Main -----
st.title("👑 Regent Deck Advisor")
st.caption("Build the current Regent deck, enter a reward screen, and rank the options by deck fit — including SKIP.")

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

    with st.form("add_card_form", clear_on_submit=False):
        c1, c2, c3 = st.columns([3, 1, 1])
        add_name = c1.selectbox("Card", all_names)
        add_qty = c2.number_input("Qty", min_value=1, max_value=10, value=1, step=1)
        add_upgraded = c3.checkbox("Upgraded")
        submitted = st.form_submit_button("➕ Add to deck", use_container_width=True)
        if submitted:
            add_to_deck(add_name, add_upgraded, add_qty)
            st.rerun()

    rows = card_rows_for_display(st.session_state.deck)
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=min(420, 65 + 35 * len(rows)))

        counts = Counter(st.session_state.deck)
        remove_options = [(f"{deck_label(n,u)} x{q}", (n,u)) for (n,u), q in sorted(counts.items(), key=lambda x: x[0][0])]
        labels = [x[0] for x in remove_options]
        lookup = {label: val for label, val in remove_options}
        rc1, rc2 = st.columns([3, 1])
        remove_label = rc1.selectbox("Remove a card", labels)
        if rc2.button("Remove one", use_container_width=True):
            n, u = lookup[remove_label]
            remove_one(n, u)
            st.rerun()
    else:
        st.info("Deck is empty. Load the starting deck or add cards manually.")

    with st.expander("Bulk import deck text"):
        paste = st.text_area("One card per line", value=st.session_state.paste_text, placeholder="Glow\nGather Light+\nStrike x2\nDefend+ x3", height=130)
        if st.button("Import pasted cards"):
            imported, failures = parse_pasted_deck(paste)
            st.session_state.paste_text = paste
            st.session_state.deck.extend(imported)
            invalidate_analysis(f"Imported {len(imported)} card(s).")
            if failures:
                st.warning("Could not match: " + ", ".join(failures))
            st.rerun()

    st.subheader("Deck health")
    render_health(st.session_state.deck, st.session_state.act)

with right:
    st.header("2. Current reward screen")
    reward_values = []
    for i in range(1, 4):
        a, b = st.columns([4, 1])
        name = a.selectbox(f"Reward {i}", ["—"] + reward_names, key=f"reward_{i}")
        upgraded = b.checkbox("Upgraded", key=f"reward_{i}_upg")
        if name != "—":
            reward_values.append((name, upgraded))

    current_sig = reward_signature(reward_values, st.session_state.act, st.session_state.forge_pref)
    if st.button("🔎 Analyze rewards", type="primary", use_container_width=True):
        scored, meta = analyze_rewards(
            st.session_state.deck,
            reward_values,
            st.session_state.act,
            st.session_state.forge_pref,
        )
        st.session_state.analysis = (scored, meta)
        st.session_state.analysis_signature = current_sig

    if st.session_state.analysis and st.session_state.analysis_signature == current_sig:
        scored, meta = st.session_state.analysis
        if not scored:
            st.info("Enter at least one reward card.")
        else:
            render_analysis(scored, meta)
            rec = meta["recommendation"]
            if rec != "SKIP":
                top = next(x for x in scored if x["card"] == rec)
                label = rec + ("+" if top["upgraded"] else "")
                if st.button(f"✅ Add {label} to deck", use_container_width=True):
                    add_to_deck(rec, top["upgraded"], 1)
                    st.rerun()
    elif st.session_state.analysis:
        st.info("Reward/deck settings changed. Click **Analyze rewards** again to refresh the recommendation.")
    else:
        st.info("Enter the cards shown on the reward screen and click **Analyze rewards**.")

st.divider()
with st.expander("Card database / scoring notes"):
    st.write(
        "This dashboard intentionally preserves the Colab v1 card database and scoring weights. "
        "Forge-heavy cards are penalized according to the selected preference, but incidental Forge on otherwise useful cards is not banned."
    )
    db_view = CARD_DB.reset_index()[["name", "type", "rarity", "energy_cost", "base_quality", "forge_dependency", "summary"]].rename(columns={
        "name": "Card", "type": "Type", "rarity": "Rarity", "energy_cost": "Cost", "base_quality": "Base quality", "forge_dependency": "Forge dependence", "summary": "Evaluation note"
    })
    st.dataframe(db_view, hide_index=True, use_container_width=True)
