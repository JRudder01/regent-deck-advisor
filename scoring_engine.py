"""Core Regent card reward scoring engine.

The numerical logic is preserved from the Colab v1 tool so the dashboard migration
does not silently change recommendations that were already working well.
"""

import math
from collections import Counter, defaultdict

from regent_cards import CARD_DB

#@title 3. Scoring engine

# -----------------------------
# Editable global scoring knobs
# -----------------------------
SCORING = {
    "base_center": 5.0,
    "base_scale": 5.2,
    "upgrade_bonus": 4.0,
    "exact_duplicate_penalty": 4.5,
    "third_copy_extra_penalty": 4.0,
    "deck_bloat_start": 22,
    "deck_bloat_per_card": 0.32,
    "skip_base_threshold": 55.0,
    "skip_size_threshold_per_card": 0.55,
}

FORGE_PENALTIES = {
    "No preference": 0.0,
    "Slightly avoid Forge": 5.0,
    "Avoid primary Forge strategies": 10.0,
    "Strongly avoid Forge": 17.0,
    "Never recommend Forge-centered picks": 35.0,
}

ACT_TARGETS = {
    1: {"damage": 0.34, "block": 0.22, "aoe": 0.05, "draw": 0.06, "scaling": 0.04, "debuff": 0.04},
    2: {"damage": 0.26, "block": 0.25, "aoe": 0.10, "draw": 0.10, "scaling": 0.08, "debuff": 0.05},
    3: {"damage": 0.21, "block": 0.27, "aoe": 0.08, "draw": 0.13, "scaling": 0.12, "debuff": 0.05},
}

ROLE_LABELS = {
    "damage": "Damage",
    "block": "Block",
    "aoe": "AoE",
    "draw": "Draw / Cycling",
    "scaling": "Scaling",
    "debuff": "Weak / Vulnerable / Mitigation",
}

# Explicit pair bonuses handle interactions that a tag-only model would undervalue.
# Pair weights are directional only for explanation; scoring applies the same relation either way.
PAIR_SYNERGIES = {
    frozenset(("Glow", "Radiate")): 8,
    frozenset(("Glow", "Black Hole")): 7,
    frozenset(("Glow", "Child of the Stars")): 7,
    frozenset(("Glow", "Stardust")): 7,
    frozenset(("Glow", "Gamma Blast")): 5,
    frozenset(("Hidden Cache", "Comet")): 8,
    frozenset(("Hidden Cache", "Seven Stars")): 8,
    frozenset(("Hidden Cache", "Stardust")): 8,
    frozenset(("Hidden Cache", "Particle Wall")): 6,
    frozenset(("Hidden Cache", "Reflect")): 6,
    frozenset(("Genesis", "Radiate")): 8,
    frozenset(("Genesis", "Black Hole")): 7,
    frozenset(("Genesis", "Stardust")): 8,
    frozenset(("Genesis", "Child of the Stars")): 7,
    frozenset(("Royal Gamble", "Radiate")): 9,
    frozenset(("Royal Gamble", "Black Hole")): 8,
    frozenset(("Royal Gamble", "Stardust")): 8,
    frozenset(("Convergence", "Decisions, Decisions")): 6,
    frozenset(("Convergence", "Comet")): 5,
    frozenset(("Decisions, Decisions", "Glow")): 5,
    frozenset(("Decisions, Decisions", "Gather Light")): 5,
    frozenset(("Decisions, Decisions", "Hidden Cache")): 4,
    frozenset(("Monarch's Gaze", "Celestial Might")): 5,
    frozenset(("Monarch's Gaze", "Seven Stars")): 7,
    frozenset(("Monarch's Gaze", "Astral Pulse")): 5,
    frozenset(("Monarch's Gaze", "Stardust")): 5,
    frozenset(("Pillar of Creation", "BEGONE!")): 5,
    frozenset(("Pillar of Creation", "CHARGE!!")): 5,
    frozenset(("Pillar of Creation", "GUARDS!!!")): 6,
    frozenset(("Arsenal", "BEGONE!")): 4,
    frozenset(("Arsenal", "CHARGE!!")): 4,
    frozenset(("Supermassive", "Spectrum Shift")): 4,
    frozenset(("Supermassive", "Bundle of Joy")): 4,
    frozenset(("Pale Blue Dot", "Make It So")): 4,
    frozenset(("Pale Blue Dot", "Glow")): 4,
    frozenset(("Photon Cut", "I Am Invincible")): 4,
    frozenset(("Cosmic Indifference", "I Am Invincible")): 4,
    frozenset(("Furnace", "Sword Sage")): 6,
    frozenset(("Furnace", "Parry")): 5,
    frozenset(("The Smith", "Sword Sage")): 8,
    frozenset(("The Smith", "Seeking Edge")): 7,
    frozenset(("Summon Forth", "Sword Sage")): 6,
    frozenset(("Bulwark", "Sword Sage")): 3,
}

# Star-cost severity allows the engine to avoid stuffing too many competing spenders into one deck.
STAR_COST_HINT = {
    "Falling Star": 2, "Astral Pulse": 3, "Cloak of Stars": 1, "Crescent Spear": 1,
    "Guiding Star": 2, "Alignment": 2, "Devastate": 4, "Gamma Blast": 3,
    "Particle Wall": 2, "Quasar": 2, "Reflect": 3, "Resonance": 3,
    "Royal Gamble": 5, "Stardust": 4, # X cost represented as a mid/high demand hint
    "Comet": 5, "Decisions, Decisions": 6, "Dying Star": 3, "Neutron Aegis": 5,
    "Seven Stars": 7, "The Smith": 4,
}

# Generation hint: approximate Star supply strength over normal play, not exact one-turn math.
STAR_GEN_HINT = {
    "Venerate": 2.0, "Glow": 1.4, "Gather Light": 1.0, "Hidden Cache": 2.6,
    "Genesis": 2.8, "Convergence": 1.0, "Solar Strike": 1.0, "Shining Strike": 1.8,
    "Knockout Blow": 0.7, "Big Bang": 1.0, "Royal Gamble": 1.5,
}

ROLE_STRENGTH = {
    "Strike": {"damage": 0.45},
    "Defend": {"block": 0.45},
    "Falling Star": {"damage": 0.7, "debuff": 0.8},
}

# Guide-informed Regent heuristics (XecnaR A10 guide, written for patch 0.104.0).
# These are intentionally modest context modifiers rather than replacements for the
# current card database.  That keeps later balance changes from being overwritten by
# old printed numbers while preserving the guide's deck-building philosophy.
GUIDE_ACT_MODIFIERS = {
    1: {
        "Astral Pulse": 9, "Reflect": 9, "Bulwark": 8, "Crash Landing": 8,
        "Big Bang": 8, "GUARDS!!!": 8, "Child of the Stars": 6,
        "Pillar of Creation": 6, "Spectrum Shift": 6, "Convergence": 6,
        "Glow": 5, "Quasar": 5, "Cloak of Stars": 5, "Collision Course": 4,
        "Refine Blade": 4, "Know Thy Place": 4, "Dying Star": 4,
        "Bundle of Joy": 3, "Radiate": 3, "Wrought in War": 2,
        "Gather Light": 2,
        "Conqueror": -10, "Neutron Aegis": -9, "Terraforming": -8,
        "Shining Strike": -8, "Resonance": -7, "Spoils of Battle": -6,
        "Monarch's Gaze": -6, "I Am Invincible": -6, "Seven Stars": -6,
        "Decisions, Decisions": -6, "Foregone Conclusion": -6,
        "Pale Blue Dot": -5, "Prophesize": -5, "Sword Sage": -5,
        "Devastate": -4, "The Smith": -4, "Photon Cut": -3,
        "Solar Strike": -3, "Furnace": -3,
    },
    2: {
        "Reflect": 8, "Bulwark": 7, "Crash Landing": 7, "Big Bang": 8,
        "GUARDS!!!": 8, "Child of the Stars": 7, "Pillar of Creation": 7,
        "Spectrum Shift": 7, "Convergence": 5, "Glow": 4, "Quasar": 5,
        "Astral Pulse": 5, "Know Thy Place": 4, "Dying Star": 5,
        "Bombardment": 3, "Tyranny": 3, "Genesis": 3,
        "Conqueror": -9, "Neutron Aegis": -8, "Terraforming": -7,
        "Shining Strike": -7, "Resonance": -6, "I Am Invincible": -5,
        "Foregone Conclusion": -3, "Sword Sage": -3,
    },
    3: {
        "Reflect": 6, "Bulwark": 6, "Big Bang": 7, "GUARDS!!!": 7,
        "Child of the Stars": 7, "Pillar of Creation": 7,
        "Spectrum Shift": 6, "Convergence": 4, "Glow": 3,
        "Bombardment": 4, "Tyranny": 4, "Genesis": 4, "Arsenal": 3,
        "Conqueror": -8, "Neutron Aegis": -7, "Terraforming": -6,
        "Shining Strike": -6, "Resonance": -4,
    },
}

# The guide explicitly tolerates multiples of these cards more than a generic
# duplicate penalty would imply.
GUIDE_DUPLICATE_MULTIPLIER = {
    "Know Thy Place": 0.30,
    "Parry": 0.65,
}

PREMIUM_SPECULATIVE_STAR_PAYOFFS = {"Astral Pulse", "Reflect", "Quasar", "Particle Wall"}
SECONDARY_SPECULATIVE_STAR_PAYOFFS = {"Gamma Blast"}
UTILITY_STAR_GENERATORS = {"Glow", "Convergence"}
PURE_STAR_GENERATORS = {"Hidden Cache"}
POOR_SPECULATIVE_STAR_GENERATORS = {"Solar Strike", "Shining Strike"}


def tags_of(name):
    return CARD_DB.at[name, "tagset"]


def deck_counter(deck):
    return Counter(name for name, upgraded in deck)


def deck_role_density(deck):
    if not deck:
        return {r: 0.0 for r in ROLE_LABELS}
    totals = defaultdict(float)
    for name, upgraded in deck:
        tags = tags_of(name)
        for role in ROLE_LABELS:
            if role in tags:
                totals[role] += ROLE_STRENGTH.get(name, {}).get(role, 1.0) * (1.08 if upgraded else 1.0)
    n = max(1, len(deck))
    return {r: totals[r] / n for r in ROLE_LABELS}


def deck_metrics(deck):
    c = deck_counter(deck)
    star_gen = sum(STAR_GEN_HINT.get(name, 0) * count for name, count in c.items())
    star_demand = sum(STAR_COST_HINT.get(name, 0) * count for name, count in c.items())
    star_spender_count = sum(count for name, count in c.items() if "star_spend" in tags_of(name))
    star_trigger_count = sum(count for name, count in c.items() if "star_trigger" in tags_of(name))
    forge_cards = sum(count for name, count in c.items() if "forge" in tags_of(name))
    forge_payoffs = sum(count for name, count in c.items() if "forge_payoff" in tags_of(name))
    create_cards = sum(count for name, count in c.items() if "card_create" in tags_of(name) or "minion" in tags_of(name))
    create_payoffs = sum(count for name, count in c.items() if "create_payoff" in tags_of(name))
    skill_combo = sum(count for name, count in c.items() if "skill_combo" in tags_of(name))
    multi_hit = sum(count for name, count in c.items() if "multi_hit" in tags_of(name))
    card_spam = sum(count for name, count in c.items() if "card_spam" in tags_of(name) or CARD_DB.at[name, "energy_cost"] == 0)
    topdeck = sum(count for name, count in c.items() if "topdeck" in tags_of(name) or "deck_control" in tags_of(name))
    return {
        "size": len(deck), "star_gen": star_gen, "star_demand": star_demand,
        "star_spenders": star_spender_count, "star_triggers": star_trigger_count,
        "forge_cards": forge_cards, "forge_payoffs": forge_payoffs,
        "create_cards": create_cards, "create_payoffs": create_payoffs,
        "skill_combo": skill_combo, "multi_hit": multi_hit,
        "card_spam": card_spam, "topdeck": topdeck,
        "roles": deck_role_density(deck),
    }


def star_balance_label(m):
    # Demand is intentionally discounted: Star-cost cards are not all played every cycle.
    effective_demand = m["star_demand"] * 0.58
    delta = m["star_gen"] - effective_demand
    if m["star_spenders"] == 0 and m["star_gen"] >= 3:
        return "Star-rich / needs payoff"
    if delta < -4:
        return "Star-starved"
    if delta < -1:
        return "Star generation somewhat light"
    if delta > 5:
        return "Star-rich / can support more payoff"
    return "Star economy roughly balanced"


def need_bonus(card_name, deck, act):
    tags = tags_of(card_name)
    density = deck_role_density(deck)
    target = ACT_TARGETS[act]
    weights = {"damage": 42, "block": 45, "aoe": 55, "draw": 52, "scaling": 55, "debuff": 34}
    bonus = 0.0
    reasons = []
    for role, tgt in target.items():
        if role not in tags:
            continue
        deficit = max(0.0, tgt - density.get(role, 0.0))
        add = min(10.0, deficit * weights[role])
        if add >= 1.5:
            bonus += add
            reasons.append((add, f"fills a current {ROLE_LABELS[role].lower()} need"))
    return bonus, reasons


def generic_synergy(card_name, deck):
    tags = tags_of(card_name)
    m = deck_metrics(deck)
    bonus = 0.0
    reasons = []

    # Star supply/demand relationship.
    if "star_gen" in tags:
        # Generators get better with real spenders, but less so if supply is already excessive.
        add = min(16.0, m["star_spenders"] * 2.4 + m["star_triggers"] * 1.8)
        if m["star_gen"] > m["star_demand"] * 0.8 + 5:
            add *= 0.45
        if add >= 2:
            bonus += add
            reasons.append((add, "supports existing Star-cost/payoff cards"))

    if "star_spend" in tags:
        add = min(15.0, m["star_gen"] * 1.35)
        # Spender competition: persistent Stars mean too many spenders compete for the same bank.
        spender_penalty = max(0.0, (m["star_spenders"] - 2) * 2.7)
        add -= spender_penalty
        if add > 1:
            bonus += add
            reasons.append((add, "has enough Star support to be playable consistently"))
        elif spender_penalty > 0:
            bonus += add
            reasons.append((add, "competes with several existing Star spenders"))

    if "star_trigger" in tags:
        add = min(17.0, m["star_gen"] * 1.0 + m["star_spenders"] * 2.0)
        if add >= 2:
            bonus += add
            reasons.append((add, "converts the deck's Star movement into additional value"))

    if "forge" in tags or "forge_payoff" in tags:
        add = min(12.0, m["forge_cards"] * 1.4 + m["forge_payoffs"] * 2.2)
        # Incidental Forge doesn't need an existing package to be useful.
        add *= max(0.4, CARD_DB.at[card_name, "forge_dependency"])
        if add >= 2:
            bonus += add
            reasons.append((add, "connects with existing Sovereign Blade / Forge pieces"))

    if "card_create" in tags or "minion" in tags:
        add = min(11.0, m["create_payoffs"] * 3.0)
        if add >= 2:
            bonus += add
            reasons.append((add, "feeds existing created-card payoffs"))

    if "create_payoff" in tags:
        add = min(12.0, m["create_cards"] * 2.4)
        if add >= 2:
            bonus += add
            reasons.append((add, "has enough card creation/minion support to scale"))

    if "skill_combo" in tags:
        skill_density = sum(1 for n, u in deck if CARD_DB.at[n, "type"] == "Skill") / max(1, len(deck))
        add = max(0, (skill_density - 0.35) * 22) + m["skill_combo"] * 1.5
        if add >= 2:
            bonus += min(10, add)
            reasons.append((min(10, add), "matches the deck's high Skill density"))

    if "multi_hit" in tags and "Monarch's Gaze" in deck_counter(deck):
        bonus += 4
        reasons.append((4, "multi-hit attacks repeatedly trigger Monarch's Gaze"))

    if "card_spam" in tags or CARD_DB.at[card_name, "energy_cost"] == 0:
        if "Pale Blue Dot" in deck_counter(deck):
            bonus += 3
            reasons.append((3, "helps reach Pale Blue Dot's card-count trigger"))
        if "Monologue" in deck_counter(deck):
            bonus += 2.5
            reasons.append((2.5, "adds another cheap Monologue trigger"))

    if "topdeck" in tags or "deck_control" in tags:
        add = min(7, m["topdeck"] * 1.4)
        if add >= 2:
            bonus += add
            reasons.append((add, "strengthens an existing draw/top-deck control package"))

    return bonus, reasons



def guide_adjustment(card_name, deck, act):
    """Context modifiers derived from the guide's qualitative Regent heuristics."""
    m = deck_metrics(deck)
    tags = tags_of(card_name)
    total = float(GUIDE_ACT_MODIFIERS.get(act, {}).get(card_name, 0.0))
    reasons = []
    if abs(total) >= 1:
        reasons.append((total, "guide-informed act/card valuation"))

    # The guide's central Star-economy idea is practical demand, not literal demand:
    # don't add mediocre generators just because every spender in the deck exists.
    practical_demand = m["star_demand"] * 0.58
    star_delta = m["star_gen"] - practical_demand

    if card_name in UTILITY_STAR_GENERATORS:
        # Glow/Convergence are preferred ways to move from neutral -> slight excess
        # because they do useful things without becoming dead draws.
        add = 4.0 if star_delta <= 1.5 else 1.0
        total += add
        reasons.append((add, "premium Star generation with useful non-Star utility"))

    if card_name in PURE_STAR_GENERATORS:
        # Hidden Cache is efficient but narrow; reward it only when there is real debt.
        add = min(7.0, max(-5.0, -star_delta * 1.3))
        total += add
        if abs(add) >= 1:
            reasons.append((add, "pure Star generation is valuable only when the deck truly needs it"))

    if card_name in POOR_SPECULATIVE_STAR_GENERATORS:
        # Avoid creating extra awkward draw orders unless the deck is already star-starved.
        add = 2.0 if star_delta < -4 else -4.0
        total += add
        reasons.append((add, "low-utility Star generation is usually a consistency cost"))

    if "star_spend" in tags:
        cost = STAR_COST_HINT.get(card_name, 0)
        projected_need = practical_demand + cost * 0.60
        shortage = max(0.0, projected_need - m["star_gen"])
        penalty = min(12.0, shortage * 1.6)
        if card_name in PREMIUM_SPECULATIVE_STAR_PAYOFFS:
            penalty *= 0.30
        elif card_name in SECONDARY_SPECULATIVE_STAR_PAYOFFS:
            penalty *= 0.60
        if penalty >= 1:
            total -= penalty
            reasons.append((-penalty, "adds practical Star debt / draw-order risk"))

        # The guide especially dislikes 4+ Star cards without established excess supply.
        if cost >= 4 and star_delta < 2:
            expensive_pen = min(7.0, (cost - 3) * 1.8)
            if card_name in PREMIUM_SPECULATIVE_STAR_PAYOFFS:
                expensive_pen *= 0.45
            total -= expensive_pen
            reasons.append((-expensive_pen, "expensive Star payoff is inconsistent without excess generation"))

    # Premium block/scaling powers are worth carrying before the package is complete.
    if act == 1 and card_name in {"Child of the Stars", "Pillar of Creation", "Spectrum Shift"}:
        total += 2.5
        reasons.append((2.5, "premium long-fight engine worth carrying speculatively"))

    return total, reasons

def pair_synergy(card_name, deck):
    c = deck_counter(deck)
    total = 0.0
    reasons = []
    for other, count in c.items():
        key = frozenset((card_name, other))
        if key in PAIR_SYNERGIES and other != card_name:
            value = PAIR_SYNERGIES[key] * min(count, 2)
            total += value
            reasons.append((value, f"direct synergy with {other}"))
    return min(total, 22.0), reasons


def score_card(card_name, upgraded, deck, act, forge_pref):
    row = CARD_DB.loc[card_name]
    count = deck_counter(deck)[card_name]
    details = []

    base = 50 + (row.base_quality - SCORING["base_center"]) * SCORING["base_scale"]
    details.append((base - 50, "standalone card quality"))

    needs, need_reasons = need_bonus(card_name, deck, act)
    gen, gen_reasons = generic_synergy(card_name, deck)
    pair, pair_reasons = pair_synergy(card_name, deck)
    guide, guide_reasons = guide_adjustment(card_name, deck, act)

    upgrade = SCORING["upgrade_bonus"] if upgraded else 0.0
    if upgraded:
        details.append((upgrade, "offered upgraded"))

    dup = count * SCORING["exact_duplicate_penalty"]
    if count >= 2:
        dup += (count - 1) * SCORING["third_copy_extra_penalty"]
    dup *= GUIDE_DUPLICATE_MULTIPLIER.get(card_name, 1.0)
    if dup:
        details.append((-dup, f"duplicate penalty ({count} already in deck)"))

    forge_pen = FORGE_PENALTIES[forge_pref] * float(row.forge_dependency)
    if forge_pref == "Never recommend Forge-centered picks" and row.forge_dependency >= 0.8:
        forge_pen += 20
    if forge_pen >= 1:
        details.append((-forge_pen, "Forge-primary preference penalty"))

    size_pen = max(0, len(deck) - SCORING["deck_bloat_start"]) * SCORING["deck_bloat_per_card"]
    if size_pen >= 1:
        details.append((-size_pen, "deck-size / bloat pressure"))

    score = base + needs + gen + pair + guide + upgrade - dup - forge_pen - size_pen
    score = max(0, min(100, score))

    details.extend(need_reasons)
    details.extend(gen_reasons)
    details.extend(pair_reasons)
    details.extend(guide_reasons)
    details = sorted(details, key=lambda x: abs(x[0]), reverse=True)

    return {
        "card": card_name,
        "upgraded": upgraded,
        "score": round(score, 1),
        "base": round(base, 1),
        "need": round(needs, 1),
        "generic_synergy": round(gen, 1),
        "pair_synergy": round(pair, 1),
        "guide_adjustment": round(guide, 1),
        "upgrade": round(upgrade, 1),
        "duplicate_penalty": round(dup, 1),
        "forge_penalty": round(forge_pen, 1),
        "size_penalty": round(size_pen, 1),
        "details": details,
        "summary": row.summary,
    }


def analyze_rewards(deck, rewards, act=1, forge_pref="Avoid primary Forge strategies"):
    valid = [(name, upg) for name, upg in rewards if name in CARD_DB.index and CARD_DB.at[name, "offerable"]]
    if not valid:
        return [], {"recommendation": "No reward cards entered", "skip_threshold": None}

    scored = [score_card(n, u, deck, act, forge_pref) for n, u in valid]
    scored.sort(key=lambda x: x["score"], reverse=True)

    # The guide is intentionally selective with Regent rewards, especially in Act 1.
    guide_skip_bonus = 2.5 if act == 1 else (1.0 if act == 2 else 0.0)
    threshold = SCORING["skip_base_threshold"] + guide_skip_bonus + max(0, len(deck) - 20) * SCORING["skip_size_threshold_per_card"]
    top = scored[0]
    recommendation = top["card"] if top["score"] >= threshold else "SKIP"
    return scored, {"recommendation": recommendation, "skip_threshold": round(threshold, 1)}


def profile_html(deck, act):
    m = deck_metrics(deck)
    density = m["roles"]
    targets = ACT_TARGETS[act]
    rows = []
    for role in ROLE_LABELS:
        pct = min(100, int((density[role] / max(targets[role], 0.01)) * 70))
        status = "LOW" if density[role] < targets[role] * 0.75 else ("OK" if density[role] < targets[role] * 1.4 else "HIGH")
        rows.append(
            f"<tr><td style='padding:4px 10px 4px 0'>{ROLE_LABELS[role]}</td>"
            f"<td style='width:220px'><div style='background:#ddd;border-radius:4px;height:12px'>"
            f"<div style='background:#555;width:{pct}%;height:12px;border-radius:4px'></div></div></td>"
            f"<td style='padding-left:10px'><b>{status}</b></td></tr>"
        )
    return f"""
    <div style='font-family:Arial;max-width:760px'>
      <h4 style='margin-bottom:4px'>Current deck profile</h4>
      <div><b>Deck size:</b> {m['size']} &nbsp; | &nbsp; <b>Star supply hint:</b> {m['star_gen']:.1f} &nbsp; | &nbsp;
      <b>Star-demand hint:</b> {m['star_demand']:.1f}</div>
      <div style='margin:4px 0 10px'><b>Star economy:</b> {star_balance_label(m)}</div>
      <table>{''.join(rows)}</table>
      <div style='margin-top:8px'><b>Forge pieces:</b> {m['forge_cards']} &nbsp; | &nbsp;
      <b>Forge payoffs:</b> {m['forge_payoffs']} &nbsp; | &nbsp;
      <b>Creation/minion sources:</b> {m['create_cards']}</div>
    </div>
    """


def score_bar(score):
    filled = max(0, min(20, round(score / 5)))
    return "█" * filled + "░" * (20 - filled)


def deck_health(deck, act=1):
    """Return normalized role health, priorities, and Star/Forge summary for UI use."""
    m = deck_metrics(deck)
    densities = m["roles"]
    targets = ACT_TARGETS[act]
    rows = []
    for role, label in ROLE_LABELS.items():
        target = max(targets.get(role, 0.01), 0.01)
        ratio = densities.get(role, 0.0) / target
        if ratio < 0.75:
            status = "Low"
        elif ratio < 1.40:
            status = "Good"
        else:
            status = "High"
        rows.append({
            "role": role,
            "label": label,
            "density": densities.get(role, 0.0),
            "target": target,
            "ratio": ratio,
            "status": status,
            "deficit": max(0.0, 1.0 - ratio),
        })
    priorities = [r for r in sorted(rows, key=lambda x: x["deficit"], reverse=True) if r["deficit"] > 0.15]
    return {
        "rows": rows,
        "priorities": priorities[:3],
        "metrics": m,
        "star_label": star_balance_label(m),
    }
