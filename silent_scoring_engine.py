"""Silent reward scoring engine for the STS2 Deck Advisor.

The Silent model intentionally treats Poison, Sly, and Shiv as *soft directions*.
The selected focus provides a meaningful bias, but Act needs and engine balance can
still make an off-focus card the correct recommendation.
"""

from collections import Counter, defaultdict

from silent_cards import CARD_DB

SCORING = {
    "base_center": 5.0,
    "base_scale": 5.2,
    "upgrade_bonus": 4.0,
    "exact_duplicate_penalty": 4.3,
    "third_copy_extra_penalty": 3.6,
    "deck_bloat_start": 23,
    "deck_bloat_per_card": 0.30,
    "skip_base_threshold": 55.0,
    "skip_size_threshold_per_card": 0.50,
}

FOCUS_OPTIONS = ["Flexible / Auto", "Poison", "Sly", "Shiv"]

ACT_TARGETS = {
    1: {"damage": 0.30, "block": 0.21, "aoe": 0.065, "draw": 0.065, "scaling": 0.035, "debuff": 0.045},
    2: {"damage": 0.24, "block": 0.25, "aoe": 0.09, "draw": 0.11, "scaling": 0.075, "debuff": 0.055},
    3: {"damage": 0.20, "block": 0.27, "aoe": 0.075, "draw": 0.13, "scaling": 0.11, "debuff": 0.055},
}

ROLE_LABELS = {
    "damage": "Damage",
    "block": "Block",
    "aoe": "AoE",
    "draw": "Draw / Cycling",
    "scaling": "Scaling",
    "debuff": "Weak / Mitigation / Damage setup",
}

ROLE_STRENGTH = {
    "Strike": {"damage": 0.42},
    "Defend": {"block": 0.42},
    "Neutralize": {"damage": 0.30, "debuff": 0.70},
    "Survivor": {"block": 0.70},
}

# Approximate engine strength hints. These are deliberately not exact card text math;
# they express how much repeatable support a card contributes in ordinary deck cycles.
POISON_SOURCE_HINT = {
    "Deadly Poison": 1.0,
    "Poisoned Stab": 0.8,
    "Snakebite": 1.2,
    "Bouncing Flask": 1.7,
    "Noxious Fumes": 2.1,
    "Haze": 1.7,
    "Corrosive Wave": 2.3,
    "Envenom": 1.6,
}

DISCARD_OUTLET_HINT = {
    "Survivor": 0.45,
    "Dagger Throw": 0.85,
    "Acrobatics": 1.15,
    "Prepared": 1.0,
    "Calculated Gamble": 2.2,
    "Hidden Daggers": 1.8,
    "Shadow Step": 2.2,
    "Storm of Steel": 1.8,
    "Tools of the Trade": 2.0,
}

SHIV_GEN_HINT = {
    "Cloak and Dagger": 0.8,
    "Leading Strike": 1.4,
    "Blade Dance": 1.8,
    "Blade of Ink": 1.8,
    "Hidden Daggers": 1.8,
    "Infinite Blades": 1.8,
    "Storm of Steel": 2.6,
    "Up My Sleeve": 2.2,
}

# Direct interactions that a generic tag model would otherwise under-value.
PAIR_SYNERGIES = {
    # Poison engines
    frozenset(("Poisoned Stab", "Bubble Bubble")): 5,
    frozenset(("Noxious Fumes", "Bubble Bubble")): 5,
    frozenset(("Bouncing Flask", "Accelerant")): 6,
    frozenset(("Noxious Fumes", "Accelerant")): 5,
    frozenset(("Corrosive Wave", "Accelerant")): 6,
    frozenset(("Bouncing Flask", "Outbreak")): 6,
    frozenset(("Noxious Fumes", "Outbreak")): 5,
    frozenset(("Corrosive Wave", "Outbreak")): 5,
    frozenset(("Noxious Fumes", "Mirage")): 5,
    frozenset(("Bouncing Flask", "Mirage")): 4,
    frozenset(("Corrosive Wave", "Mirage")): 5,
    frozenset(("Corrosive Wave", "Acrobatics")): 6,
    frozenset(("Corrosive Wave", "Calculated Gamble")): 6,
    frozenset(("Corrosive Wave", "Prepared")): 4,
    frozenset(("Corrosive Wave", "Tools of the Trade")): 5,
    # Sly / discard
    frozenset(("Flick-Flack", "Acrobatics")): 5,
    frozenset(("Flick-Flack", "Calculated Gamble")): 6,
    frozenset(("Flick-Flack", "Hidden Daggers")): 6,
    frozenset(("Flick-Flack", "Prepared")): 5,
    frozenset(("Ricochet", "Acrobatics")): 5,
    frozenset(("Ricochet", "Calculated Gamble")): 6,
    frozenset(("Ricochet", "Hidden Daggers")): 6,
    frozenset(("Reflex", "Acrobatics")): 6,
    frozenset(("Reflex", "Calculated Gamble")): 7,
    frozenset(("Reflex", "Hidden Daggers")): 7,
    frozenset(("Reflex", "Prepared")): 6,
    frozenset(("Tactician", "Acrobatics")): 6,
    frozenset(("Tactician", "Calculated Gamble")): 7,
    frozenset(("Tactician", "Hidden Daggers")): 7,
    frozenset(("Tactician", "Prepared")): 6,
    frozenset(("Untouchable", "Calculated Gamble")): 6,
    frozenset(("Untouchable", "Hidden Daggers")): 6,
    frozenset(("Haze", "Calculated Gamble")): 6,
    frozenset(("Haze", "Hidden Daggers")): 6,
    frozenset(("Memento Mori", "Calculated Gamble")): 5,
    frozenset(("Memento Mori", "Hidden Daggers")): 5,
    frozenset(("Memento Mori", "Shadow Step")): 6,
    frozenset(("Memento Mori", "Storm of Steel")): 6,
    frozenset(("Master Planner", "Calculated Gamble")): 6,
    frozenset(("Master Planner", "Tools of the Trade")): 6,
    # Shiv engines
    frozenset(("Accuracy", "Blade Dance")): 6,
    frozenset(("Accuracy", "Hidden Daggers")): 6,
    frozenset(("Accuracy", "Storm of Steel")): 7,
    frozenset(("Accuracy", "Up My Sleeve")): 6,
    frozenset(("Accuracy", "Infinite Blades")): 5,
    frozenset(("Phantom Blades", "Hidden Daggers")): 6,
    frozenset(("Phantom Blades", "Storm of Steel")): 6,
    frozenset(("Fan of Knives", "Hidden Daggers")): 6,
    frozenset(("Fan of Knives", "Storm of Steel")): 6,
    frozenset(("Knife Trap", "Blade Dance")): 5,
    frozenset(("Knife Trap", "Storm of Steel")): 6,
    frozenset(("Afterimage", "Hidden Daggers")): 5,
    frozenset(("Afterimage", "Storm of Steel")): 5,
    frozenset(("Serpent Form", "Hidden Daggers")): 5,
    frozenset(("Strangle", "Hidden Daggers")): 5,
    frozenset(("Strangle", "Storm of Steel")): 5,
    frozenset(("Envenom", "Hidden Daggers")): 5,
    frozenset(("Envenom", "Storm of Steel")): 5,
    # Draw engines
    frozenset(("Speedster", "Acrobatics")): 5,
    frozenset(("Speedster", "Calculated Gamble")): 6,
    frozenset(("Speedster", "Tools of the Trade")): 5,
    frozenset(("Murder", "Acrobatics")): 4,
    frozenset(("Murder", "Calculated Gamble")): 5,
}

PURE_FOCUS_PAYOFFS = {
    "Poison": {"Accelerant", "Bubble Bubble", "Mirage", "Outbreak"},
    "Sly": {"Master Planner", "Reflex", "Tactician", "Untouchable"},
    "Shiv": {"Accuracy", "Fan of Knives", "Knife Trap", "Phantom Blades"},
}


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
    poison_sources = sum(POISON_SOURCE_HINT.get(name, 0.0) * count for name, count in c.items())
    poison_payoffs = sum(count for name, count in c.items() if "poison_payoff" in tags_of(name))
    sly_cards = sum(count for name, count in c.items() if "sly_card" in tags_of(name))
    discard_outlets = sum(DISCARD_OUTLET_HINT.get(name, 0.0) * count for name, count in c.items())
    discard_payoffs = sum(count for name, count in c.items() if "discard_payoff" in tags_of(name))
    shiv_generation = sum(SHIV_GEN_HINT.get(name, 0.0) * count for name, count in c.items())
    shiv_generators = sum(count for name, count in c.items() if "shiv_gen" in tags_of(name))
    shiv_payoffs = sum(count for name, count in c.items() if "shiv_payoff" in tags_of(name))
    draw_cards = sum(count for name, count in c.items() if "draw" in tags_of(name))
    draw_payoffs = sum(count for name, count in c.items() if "draw_payoff" in tags_of(name))
    card_spam_payoffs = sum(count for name, count in c.items() if "card_spam_payoff" in tags_of(name))
    skill_combo = sum(count for name, count in c.items() if "skill_combo" in tags_of(name))
    cheap_cards = sum(count for name, count in c.items() if CARD_DB.at[name, "energy_cost"] == 0 or "card_spam" in tags_of(name))
    return {
        "size": len(deck),
        "poison_sources": poison_sources,
        "poison_payoffs": poison_payoffs,
        "sly_cards": sly_cards,
        "discard_outlets": discard_outlets,
        "discard_payoffs": discard_payoffs,
        "shiv_generation": shiv_generation,
        "shiv_generators": shiv_generators,
        "shiv_payoffs": shiv_payoffs,
        "draw_cards": draw_cards,
        "draw_payoffs": draw_payoffs,
        "card_spam_payoffs": card_spam_payoffs,
        "skill_combo": skill_combo,
        "cheap_cards": cheap_cards,
        "roles": deck_role_density(deck),
    }


def engine_labels(m):
    if m["poison_sources"] < 1.2 and m["poison_payoffs"] >= 1:
        poison = "Payoffs present / needs Poison application"
    elif m["poison_sources"] >= 3.0 and m["poison_payoffs"] == 0:
        poison = "Good Poison application / could use payoff"
    elif m["poison_sources"] >= 1.2:
        poison = "Poison engine online"
    else:
        poison = "Little Poison investment"

    if m["sly_cards"] >= 2 and m["discard_outlets"] < 1.4:
        sly = "Sly-heavy / needs discard outlets"
    elif m["discard_outlets"] >= 2.0 and m["sly_cards"] == 0 and m["discard_payoffs"] <= 1:
        sly = "Good discard / room for Sly payoff"
    elif m["discard_outlets"] >= 1.2 and (m["sly_cards"] >= 1 or m["discard_payoffs"] >= 2):
        sly = "Sly/discard engine online"
    else:
        sly = "Limited Sly/discard investment"

    if m["shiv_generation"] >= 2.5 and m["shiv_payoffs"] == 0:
        shiv = "Shiv supply / needs payoff"
    elif m["shiv_payoffs"] >= 2 and m["shiv_generation"] < 1.5:
        shiv = "Shiv payoffs / needs generators"
    elif m["shiv_generation"] >= 1.5 and m["shiv_payoffs"] >= 1:
        shiv = "Shiv engine online"
    else:
        shiv = "Limited Shiv investment"
    return {"Poison": poison, "Sly": sly, "Shiv": shiv}


def inferred_focus(deck):
    m = deck_metrics(deck)
    scores = {
        "Poison": m["poison_sources"] * 1.2 + m["poison_payoffs"] * 1.7,
        "Sly": m["discard_outlets"] * 1.25 + m["sly_cards"] * 1.7 + m["discard_payoffs"] * 0.6,
        "Shiv": m["shiv_generation"] * 1.15 + m["shiv_payoffs"] * 1.8,
    }
    focus, score = max(scores.items(), key=lambda kv: kv[1])
    if score < 3.0:
        return "Undeveloped"
    return focus


def need_bonus(card_name, deck, act):
    tags = tags_of(card_name)
    density = deck_role_density(deck)
    target = ACT_TARGETS[act]
    weights = {"damage": 43, "block": 46, "aoe": 58, "draw": 53, "scaling": 55, "debuff": 35}
    bonus = 0.0
    reasons = []
    for role, tgt in target.items():
        if role not in tags:
            continue
        deficit = max(0.0, tgt - density.get(role, 0.0))
        add = min(10.5, deficit * weights[role])
        if add >= 1.5:
            bonus += add
            reasons.append((add, f"fills a current {ROLE_LABELS[role].lower()} need"))
    return bonus, reasons


def focus_bonus(card_name, deck, focus):
    if focus == "Flexible / Auto":
        return 0.0, []
    tags = tags_of(card_name)
    m = deck_metrics(deck)
    add = 0.0
    reasons = []

    if focus == "Poison":
        if "poison" in tags:
            add += 5.5
        if "poison_source" in tags:
            add += 1.5
        if "poison_payoff" in tags and m["poison_sources"] >= 1.2:
            add += 2.5
        if card_name in PURE_FOCUS_PAYOFFS["Poison"] and m["poison_sources"] < 0.8:
            add -= 3.0
        if add:
            reasons.append((add, "matches the selected Poison direction"))

    elif focus == "Sly":
        if "sly_card" in tags:
            add += 5.0
        if "discard_outlet" in tags or "sly_support" in tags:
            add += 4.0
        if "discard_payoff" in tags:
            add += 1.5
        if card_name in PURE_FOCUS_PAYOFFS["Sly"] and m["discard_outlets"] < 0.9:
            add -= 3.5
        if add:
            reasons.append((add, "matches the selected Sly / discard direction"))

    elif focus == "Shiv":
        if "shiv_gen" in tags:
            add += 5.0
        if "shiv_payoff" in tags:
            add += 5.0
        if "card_spam_payoff" in tags:
            add += 1.5
        if card_name in PURE_FOCUS_PAYOFFS["Shiv"] and m["shiv_generation"] < 1.0:
            add -= 3.0
        if add:
            reasons.append((add, "matches the selected Shiv direction"))

    # A soft, not hard, archetype choice: narrow pieces from another package are a little
    # less desirable, but a card can easily overcome this by solving a real deck need.
    other_focus = {
        "Poison": ["Sly", "Shiv"],
        "Sly": ["Poison", "Shiv"],
        "Shiv": ["Poison", "Sly"],
    }[focus]
    if any(card_name in PURE_FOCUS_PAYOFFS[f] for f in other_focus):
        add -= 2.0
        reasons.append((-2.0, f"narrow payoff outside the selected {focus} direction"))

    return add, reasons


def generic_synergy(card_name, deck):
    tags = tags_of(card_name)
    m = deck_metrics(deck)
    bonus = 0.0
    reasons = []

    # Poison: sources and payoffs need one another; don't blindly reward more Poison tags.
    if "poison_source" in tags:
        add = min(12.0, m["poison_payoffs"] * 2.8 + max(0.0, 2.0 - m["poison_sources"]) * 1.4)
        if m["poison_sources"] > 5.0 and m["poison_payoffs"] == 0:
            add -= 3.0
        if abs(add) >= 1.5:
            bonus += add
            reasons.append((add, "supports the deck's Poison engine" if add > 0 else "adds more Poison application without a payoff"))

    if "poison_payoff" in tags:
        add = min(14.0, m["poison_sources"] * 2.6)
        if add < 2.0:
            add -= 3.5
        bonus += add
        reasons.append((add, "has enough Poison application to pay this off" if add > 0 else "needs more reliable Poison application first"))

    # Sly: Sly cards need discard; discard gets better as there are more useful discard targets.
    if "sly_card" in tags:
        add = min(15.0, m["discard_outlets"] * 3.5)
        if m["discard_outlets"] < 0.8:
            add -= 6.0
        if m["sly_cards"] >= 3 and m["discard_outlets"] < 2.0:
            add -= 2.5
        bonus += add
        reasons.append((add, "reliable discard can trigger its Sly effect" if add > 0 else "Sly is risky without enough discard outlets"))

    if "discard_outlet" in tags:
        add = min(14.0, m["sly_cards"] * 2.8 + m["discard_payoffs"] * 1.1)
        # Even without Sly, quality discard/draw has consistency value.
        if "draw" in tags:
            add += 1.5
        if add >= 1.5:
            bonus += add
            reasons.append((add, "enables existing Sly / discard payoffs"))

    if "discard_payoff" in tags and "sly_card" not in tags:
        add = min(10.0, m["discard_outlets"] * 2.2)
        if add >= 1.5:
            bonus += add
            reasons.append((add, "benefits from the deck's discard access"))

    # Shiv: generators and payoffs must stay in balance.
    if "shiv_gen" in tags:
        add = min(14.0, m["shiv_payoffs"] * 2.7 + m["card_spam_payoffs"] * 1.2)
        if m["shiv_generation"] > 5.5 and m["shiv_payoffs"] == 0:
            add -= 3.0
        if abs(add) >= 1.5:
            bonus += add
            reasons.append((add, "feeds existing Shiv / card-spam payoffs" if add > 0 else "adds Shiv volume without a payoff"))

    if "shiv_payoff" in tags:
        add = min(14.0, m["shiv_generation"] * 2.4)
        if add < 2.0 and card_name in PURE_FOCUS_PAYOFFS["Shiv"]:
            add -= 3.0
        bonus += add
        reasons.append((add, "has enough Shiv generation to scale" if add > 0 else "needs more Shiv generation first"))

    # Draw and card-volume payoffs.
    if "draw_payoff" in tags:
        add = min(11.0, m["draw_cards"] * 1.8 + m["discard_outlets"] * 0.7)
        if add >= 1.5:
            bonus += add
            reasons.append((add, "converts the deck's card draw into extra value"))

    if "card_spam_payoff" in tags:
        add = min(9.0, m["cheap_cards"] * 0.8 + m["shiv_generation"] * 1.4)
        if add >= 1.5:
            bonus += add
            reasons.append((add, "rewards the deck's high card volume"))

    if "skill_combo" in tags:
        skill_density = sum(1 for n, _ in deck if CARD_DB.at[n, "type"] == "Skill") / max(1, len(deck))
        add = max(0.0, (skill_density - 0.38) * 20.0) + m["skill_combo"] * 1.0
        if add >= 1.5:
            add = min(9.0, add)
            bonus += add
            reasons.append((add, "matches the deck's Skill density"))

    if "hand_payoff" in tags:
        add = min(7.0, m["draw_cards"] * 1.0)
        if add >= 1.5:
            bonus += add
            reasons.append((add, "benefits from the deck's hand-filling draw"))

    return bonus, reasons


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


def score_card(card_name, upgraded, deck, act, focus="Flexible / Auto"):
    row = CARD_DB.loc[card_name]
    count = deck_counter(deck)[card_name]
    details = []

    base = 50 + (row.base_quality - SCORING["base_center"]) * SCORING["base_scale"]
    details.append((base - 50, "standalone card quality"))

    needs, need_reasons = need_bonus(card_name, deck, act)
    gen, gen_reasons = generic_synergy(card_name, deck)
    pair, pair_reasons = pair_synergy(card_name, deck)
    focus_add, focus_reasons = focus_bonus(card_name, deck, focus)

    upgrade = SCORING["upgrade_bonus"] if upgraded else 0.0
    if upgraded:
        details.append((upgrade, "offered upgraded"))

    dup = count * SCORING["exact_duplicate_penalty"]
    if count >= 2:
        dup += (count - 1) * SCORING["third_copy_extra_penalty"]
    if dup:
        details.append((-dup, f"duplicate penalty ({count} already in deck)"))

    size_pen = max(0, len(deck) - SCORING["deck_bloat_start"]) * SCORING["deck_bloat_per_card"]
    if size_pen >= 1:
        details.append((-size_pen, "deck-size / bloat pressure"))

    score = base + needs + gen + pair + focus_add + upgrade - dup - size_pen
    score = max(0.0, min(100.0, score))

    details.extend(need_reasons)
    details.extend(gen_reasons)
    details.extend(pair_reasons)
    details.extend(focus_reasons)
    details = sorted(details, key=lambda x: abs(x[0]), reverse=True)

    return {
        "card": card_name,
        "upgraded": upgraded,
        "score": round(score, 1),
        "base": round(base, 1),
        "need": round(needs, 1),
        "generic_synergy": round(gen, 1),
        "pair_synergy": round(pair, 1),
        "focus_bonus": round(focus_add, 1),
        "upgrade": round(upgrade, 1),
        "duplicate_penalty": round(dup, 1),
        "size_penalty": round(size_pen, 1),
        "details": details,
        "summary": row.summary,
    }


def analyze_rewards(deck, rewards, act=1, focus="Flexible / Auto"):
    valid = [(name, upg) for name, upg in rewards if name in CARD_DB.index and CARD_DB.at[name, "offerable"]]
    if not valid:
        return [], {"recommendation": "No reward cards entered", "skip_threshold": None, "focus": focus}

    scored = [score_card(n, u, deck, act, focus) for n, u in valid]
    scored.sort(key=lambda x: x["score"], reverse=True)

    threshold = SCORING["skip_base_threshold"] + max(0, len(deck) - 20) * SCORING["skip_size_threshold_per_card"]
    top = scored[0]
    recommendation = top["card"] if top["score"] >= threshold else "SKIP"
    return scored, {
        "recommendation": recommendation,
        "skip_threshold": round(threshold, 1),
        "focus": focus,
        "inferred_focus": inferred_focus(deck),
    }


def deck_health(deck, act=1):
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
    labels = engine_labels(m)
    return {
        "rows": rows,
        "priorities": priorities[:3],
        "metrics": m,
        "engine_labels": labels,
        "inferred_focus": inferred_focus(deck),
    }


def engine_priorities(deck, chosen_focus="Flexible / Auto"):
    """Return up to two archetype-specific needs for the health panel."""
    m = deck_metrics(deck)
    priorities = []

    focus = inferred_focus(deck) if chosen_focus == "Flexible / Auto" else chosen_focus
    if focus == "Poison":
        if m["poison_payoffs"] >= 1 and m["poison_sources"] < 1.5:
            priorities.append("Poison application")
        elif m["poison_sources"] >= 3 and m["poison_payoffs"] == 0:
            priorities.append("Poison payoff")
    elif focus == "Sly":
        if m["sly_cards"] >= 1 and m["discard_outlets"] < 1.5:
            priorities.append("Discard outlets")
        elif m["discard_outlets"] >= 2 and m["sly_cards"] == 0:
            priorities.append("Sly payoff")
    elif focus == "Shiv":
        if m["shiv_payoffs"] >= 1 and m["shiv_generation"] < 1.5:
            priorities.append("Shiv generation")
        elif m["shiv_generation"] >= 2.5 and m["shiv_payoffs"] == 0:
            priorities.append("Shiv payoff")
    return priorities
