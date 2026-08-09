"""Silent card database for the Slay the Spire 2 Deck Advisor.

Scope: current main/live branch card pool used by the app (v0.107.1-era pool):
80 normal reward cards + 4 Basic cards. Multiplayer-only and Ancient cards are
intentionally excluded, matching the Regent-only scope of the original tool.

`base_quality` is a prior, not a tier-list verdict. The scoring engine moves a card
substantially based on deck needs, archetype support, act, upgrades, and duplicates.
"""

import pandas as pd

# name, type, rarity, energy_cost, base_quality, tags, summary
CARD_ROWS = [
    ("Abrasive", "Power", "Rare", 3, 7.6, "block,scaling,dexterity,discard_payoff", "Permanent defensive scaling; improves when the deck can discard/setup efficiently."),
    ("Accelerant", "Power", "Rare", 1, 8.0, "poison,poison_payoff,scaling", "Poison multiplier; premium once the deck can apply Poison reliably."),
    ("Accuracy", "Power", "Uncommon", 1, 6.4, "shiv,shiv_payoff,scaling", "Dedicated Shiv damage scaling; needs a real Shiv supply before it becomes attractive."),
    ("Acrobatics", "Skill", "Uncommon", 1, 9.0, "draw,discard_outlet,sly_support,consistency", "Excellent draw plus discard; enables Sly while improving almost any Silent deck."),
    ("Adrenaline", "Skill", "Rare", 0, 9.4, "draw,energy,card_spam,consistency,exhaust", "Premium zero-cost tempo: card flow plus Energy with essentially no setup burden."),
    ("Afterimage", "Power", "Rare", 1, 8.9, "block,scaling,card_spam_payoff,shiv_payoff", "Turns high card volume into Block; especially strong with Shivs and draw/discard engines."),
    ("Anticipate", "Skill", "Common", 0, 6.4, "block,dexterity,card_spam", "Temporary Dexterity that can create a strong defensive turn in block-heavy decks."),
    ("Assassinate", "Attack", "Rare", 0, 8.2, "damage,debuff,frontload,innate,exhaust", "Free innate frontload with Vulnerable; excellent early tempo but naturally one-shot."),
    ("Backflip", "Skill", "Common", 1, 7.8, "block,draw,consistency", "Efficient Block plus draw; a safe consistency card in most Silent decks."),
    ("Backstab", "Attack", "Uncommon", 0, 7.4, "damage,frontload,innate,exhaust,card_spam", "Free innate damage that helps solve early fights without taxing normal turns."),
    ("Blade Dance", "Skill", "Common", 1, 6.8, "shiv,shiv_gen,card_spam,damage", "Basic Shiv generator; modest alone but scales sharply with dedicated Shiv payoffs."),
    ("Blade of Ink", "Skill", "Rare", 1, 8.4, "shiv,shiv_gen,card_spam,debuff,damage", "Creates Inky Shivs, combining Shiv volume with useful debuff pressure."),
    ("Blur", "Skill", "Uncommon", 1, 8.0, "block,retain_block,setup", "Good Block that preserves unused Block, smoothing awkward defensive turns."),
    ("Bouncing Flask", "Skill", "Uncommon", 2, 7.5, "poison,poison_source,damage,scaling", "Large Poison application; best when the deck already wants Poison scaling."),
    ("Bubble Bubble", "Skill", "Uncommon", 1, 7.7, "poison,poison_payoff,damage", "Efficient Poison payoff once an enemy is already poisoned; poor as a standalone opener."),
    ("Bullet Time", "Skill", "Rare", 3, 7.8, "energy,hand_payoff,setup,scaling", "Converts a large hand into a burst turn; prefers strong draw and expensive cards."),
    ("Burst", "Skill", "Rare", 1, 8.3, "skill_combo,scaling,utility", "Repeats a Skill for high ceiling with premium defensive, Poison, or draw Skills."),
    ("Calculated Gamble", "Skill", "Uncommon", 0, 9.2, "draw,discard_outlet,sly_support,consistency,card_spam", "Mass hand cycling and discard; one of the best engines for Sly and general consistency."),
    ("Cloak and Dagger", "Skill", "Common", 1, 7.2, "block,shiv,shiv_gen,card_spam", "Block plus a Shiv; bridges defense and a developing Shiv package."),
    ("Corrosive Wave", "Skill", "Rare", 1, 9.4, "poison,poison_source,aoe,draw_payoff,scaling", "Turns card draw into AoE Poison for the turn; premier Poison/draw engine card."),
    ("Dagger Spray", "Attack", "Common", 1, 7.5, "damage,aoe,multi_hit,frontload", "Reliable cheap AoE that helps solve early multi-enemy fights."),
    ("Dagger Throw", "Attack", "Common", 1, 8.1, "damage,draw,discard_outlet,sly_support,consistency", "Better-than-Strike damage plus draw/discard; excellent early bridge into Sly."),
    ("Dash", "Attack", "Uncommon", 2, 7.3, "damage,block,frontload", "Strong early attack/block tempo, though less exciting once scaling is established."),
    ("Deadly Poison", "Skill", "Common", 1, 6.6, "poison,poison_source,damage", "Simple Poison application; useful to seed a Poison engine but limited by itself."),
    ("Defend", "Skill", "Starter", 1, 2.7, "block,basic", "Starter Block card."),
    ("Deflect", "Skill", "Common", 0, 6.9, "block,card_spam", "Free Block; improves with Dexterity and high-card-volume engines."),
    ("Dodge and Roll", "Skill", "Common", 1, 6.6, "block,delayed_block,dexterity", "Two-turn Block that scales efficiently with Dexterity."),
    ("Echoing Slash", "Attack", "Rare", 1, 8.5, "damage,aoe,frontload", "Strong AoE that repeats after kills, giving excellent cleanup potential."),
    ("Envenom", "Power", "Rare", 2, 7.8, "poison,poison_source,shiv_payoff,card_spam_payoff,scaling", "Turns repeated attacks into Poison; particularly effective with Shivs and multi-hit turns."),
    ("Escape Plan", "Skill", "Uncommon", 0, 8.4, "draw,block,card_spam,consistency,skill_combo", "Near-free cycling with conditional Block; excellent in Skill-heavy decks."),
    ("Expertise", "Skill", "Uncommon", 1, 7.0, "draw,hand_fill,consistency", "Refills a small hand; strongest after cheap cards or discard have emptied it."),
    ("Expose", "Skill", "Uncommon", 0, 7.2, "debuff,damage_support,artifact_break,exhaust", "Removes Artifact/Block and applies Vulnerable; powerful in the right enemy matchups."),
    ("Fan of Knives", "Power", "Rare", 2, 8.1, "shiv,shiv_payoff,aoe,scaling", "Makes Shiv turns much more threatening and helps cover the archetype's AoE needs."),
    ("Finisher", "Attack", "Uncommon", 1, 6.7, "damage,attack_spam_payoff,shiv_payoff", "Attack-volume payoff; wants multiple Shivs or cheap attacks in the same turn."),
    ("Flechettes", "Attack", "Uncommon", 1, 7.2, "damage,skill_combo,hand_payoff", "Efficient attack when the hand is Skill-heavy; improves with draw and hand size."),
    ("Flick-Flack", "Attack", "Common", 1, 8.0, "damage,aoe,sly,sly_card,discard_payoff", "Sly AoE: solid normally and excellent when reliable discard plays it for free."),
    ("Footwork", "Power", "Uncommon", 1, 8.5, "block,dexterity,scaling", "Reliable Dexterity scaling that strengthens a large part of Silent's defensive pool."),
    ("Grand Finale", "Attack", "Rare", 0, 5.9, "damage,finisher,deck_control_payoff", "Huge but highly conditional damage; needs precise draw-pile control."),
    ("Hand Trick", "Skill", "Uncommon", 1, 7.7, "block,sly_support,discard_payoff,setup", "Block plus temporary Sly conversion for a Skill; better with strong discard access."),
    ("Haze", "Skill", "Uncommon", 3, 8.2, "poison,poison_source,aoe,sly,sly_card,discard_payoff", "Expensive AoE Poison when played normally, but becomes excellent when discarded via Sly."),
    ("Hidden Daggers", "Skill", "Uncommon", 0, 9.1, "discard_outlet,sly_support,shiv,shiv_gen,card_spam,damage", "Discard two and create two Shivs for zero Energy; a natural bridge between Sly and Shiv."),
    ("Infinite Blades", "Power", "Uncommon", 1, 6.9, "shiv,shiv_gen,scaling,card_spam", "Steady Shiv generation over time; best with payoffs that reward repeated cheap attacks."),
    ("Knife Trap", "Skill", "Rare", 2, 6.9, "shiv,shiv_payoff,damage,finisher", "Replays exhausted Shivs; high ceiling only after the deck reliably produces many Shivs."),
    ("Leading Strike", "Attack", "Common", 1, 6.8, "damage,shiv,shiv_gen,card_spam", "Small attack plus two Shivs; a functional early bridge into Shiv synergies."),
    ("Leg Sweep", "Skill", "Uncommon", 2, 9.1, "block,debuff,mitigation", "Premium frontloaded defense: substantial Block plus multiple turns of Weak."),
    ("Malaise", "Skill", "Rare", 0, 9.2, "debuff,mitigation,scaling,exhaust", "Flexible X-cost Strength reduction and Weak; excellent mitigation against dangerous attackers."),
    ("Master Planner", "Power", "Rare", 2, 8.8, "sly,sly_support,discard_payoff,skill_combo,scaling", "Makes played Skills gain Sly, turning future discard into a powerful replay engine."),
    ("Memento Mori", "Attack", "Uncommon", 1, 7.8, "damage,discard_payoff,scaling", "Damage scales with cards discarded this turn; rewards large discard actions."),
    ("Mirage", "Skill", "Uncommon", 1, 8.0, "block,poison,poison_payoff,exhaust", "Converts enemy Poison into Block; strong defensive payoff for established Poison decks."),
    ("Murder", "Attack", "Rare", 3, 7.5, "damage,draw_payoff,scaling,finisher", "Scales with cards drawn over the combat; payoff for deep cycling engines."),
    ("Neutralize", "Attack", "Starter", 0, 5.9, "damage,debuff,mitigation,card_spam,basic", "Starter zero-cost damage plus Weak."),
    ("Nightmare", "Skill", "Rare", 3, 8.6, "copy,scaling,setup,combo", "Copies a chosen card for next turn; extremely high ceiling with strong targets."),
    ("Noxious Fumes", "Power", "Uncommon", 1, 8.9, "poison,poison_source,aoe,scaling", "Reliable recurring AoE Poison; one of the easiest ways to establish a Poison plan."),
    ("Outbreak", "Power", "Uncommon", 1, 7.8, "poison,poison_payoff,aoe,scaling", "Turns repeated Poison applications into AoE damage; wants frequent Poison triggers."),
    ("Phantom Blades", "Power", "Uncommon", 1, 8.0, "shiv,shiv_payoff,retain,scaling", "Makes Shivs retain and boosts the first Shiv each turn; excellent quality-of-life and scaling."),
    ("Piercing Wail", "Skill", "Common", 1, 8.9, "block,debuff,mitigation,aoe,exhaust", "Exceptional temporary Strength reduction against multi-hit and multi-enemy turns."),
    ("Pinpoint", "Attack", "Uncommon", 3, 7.3, "damage,skill_combo,card_spam_payoff", "Large attack discounted by Skills played this turn; fits high-card-volume Skill engines."),
    ("Poisoned Stab", "Attack", "Common", 1, 7.2, "damage,poison,poison_source,frontload", "Useful early damage that also seeds Poison for conditional Poison payoffs."),
    ("Pounce", "Attack", "Uncommon", 2, 6.8, "damage,energy,skill_combo,setup", "Solid damage that makes the next Skill free; best with expensive high-impact Skills."),
    ("Precise Cut", "Attack", "Uncommon", 0, 6.8, "damage,frontload,card_spam", "Free frontloaded damage that is strongest with a small hand."),
    ("Predator", "Attack", "Common", 2, 7.8, "damage,draw,delayed,frontload", "Good damage now plus next-turn draw; useful Act 1 tempo that retains some late utility."),
    ("Prepared", "Skill", "Common", 0, 8.3, "draw,discard_outlet,sly_support,consistency,card_spam", "Zero-cost draw/discard smoothing; premium once Sly or discard payoffs are online."),
    ("Reflex", "Skill", "Uncommon", 3, 8.4, "draw,sly,sly_card,discard_payoff,sly_support", "Expensive when hard-cast but excellent Sly draw when discarded deliberately."),
    ("Ricochet", "Attack", "Common", 2, 7.9, "damage,multi_hit,sly,sly_card,discard_payoff", "Multi-hit Sly attack; becomes efficient free damage with reliable discard."),
    ("Scare", "Skill", "Uncommon", 0, 6.9, "debuff,mitigation,aoe,exhaust,card_spam", "Free AoE Weak that Exhausts; upgraded version stays in the deck for repeated use."),
    ("Serpent Form", "Power", "Rare", 3, 8.1, "damage,card_spam_payoff,shiv_payoff,scaling", "Adds damage to every card played, rewarding Shivs and high-volume cycling turns."),
    ("Shadow Step", "Skill", "Rare", 1, 8.2, "discard_outlet,sly_support,damage_support,setup", "Mass discard now for double Attack damage next turn; major Sly enabler with burst setup."),
    ("Shadowmeld", "Skill", "Rare", 1, 7.8, "block,block_payoff,scaling", "Doubles Block gain for the turn; best with strong Block density and Dexterity."),
    ("Skewer", "Attack", "Uncommon", 0, 8.0, "damage,energy_payoff,finisher", "Flexible X-cost multi-hit finisher that converts spare Energy into damage."),
    ("Slice", "Attack", "Common", 0, 6.9, "damage,frontload,card_spam", "Free damage; useful for tempo and card-spam payoffs but modest on its own."),
    ("Snakebite", "Skill", "Common", 2, 7.2, "poison,poison_source,retain,damage", "Retained Poison application that can wait for the right target/turn."),
    ("Speedster", "Power", "Uncommon", 2, 8.4, "damage,aoe,draw_payoff,scaling", "Turns every in-turn draw into AoE damage; premium payoff for deep cycling."),
    ("Storm of Steel", "Skill", "Rare", 1, 8.0, "discard_outlet,sly_support,shiv,shiv_gen,card_spam,damage", "Discards the hand and converts it into Shivs; powerful bridge between discard and Shiv engines."),
    ("Strangle", "Attack", "Uncommon", 1, 7.5, "damage,card_spam_payoff,shiv_payoff,frontload", "Adds damage for every card played this turn; Shivs and zero-cost cards multiply its value."),
    ("Strike", "Attack", "Starter", 1, 2.5, "damage,basic", "Starter damage card."),
    ("Sucker Punch", "Attack", "Common", 1, 6.8, "damage,debuff,mitigation,frontload", "Simple damage plus Weak; helpful early when mitigation is lacking."),
    ("Survivor", "Skill", "Starter", 1, 5.6, "block,discard_outlet,sly_support,basic", "Starter Block plus a discard outlet, giving Silent a small built-in Sly enabler."),
    ("Tactician", "Skill", "Uncommon", 3, 8.4, "energy,sly,sly_card,discard_payoff,sly_support", "Sly Energy payoff; bad to hard-cast but excellent when the deck can discard it consistently."),
    ("The Hunt", "Attack", "Rare", 1, 8.0, "damage,scaling,damage_support", "Strong physical-damage support/payoff that rewards a developed attack plan."),
    ("Tools of the Trade", "Power", "Rare", 1, 9.0, "draw,discard_outlet,sly_support,consistency,scaling", "Reliable recurring draw/discard that powers Sly and improves hand quality every turn."),
    ("Tracking", "Power", "Rare", 2, 8.5, "damage_support,scaling,debuff", "Powerful physical-damage multiplier that improves attack-based plans, including Shivs."),
    ("Untouchable", "Skill", "Common", 2, 8.3, "block,sly,sly_card,discard_payoff", "Sly Block; very efficient with discard, but expensive if the deck must hard-cast it."),
    ("Up My Sleeve", "Skill", "Uncommon", 2, 7.4, "shiv,shiv_gen,card_spam,scaling", "Creates several Shivs and becomes cheaper over time; wants Shiv payoffs and repeated cycles."),
    ("Well-Laid Plans", "Power", "Uncommon", 1, 8.2, "retain,consistency,setup,scaling", "Retain improves turn planning and preserves situational combo/defensive cards."),
]

columns = ["name", "type", "rarity", "energy_cost", "base_quality", "tags", "summary"]
CARD_DB = pd.DataFrame(CARD_ROWS, columns=columns).set_index("name")
CARD_DB["tagset"] = CARD_DB["tags"].apply(lambda s: set(x.strip() for x in s.split(",") if x.strip()))
CARD_DB["offerable"] = CARD_DB["rarity"].ne("Starter")

STARTING_DECK = [
    *([("Strike", False)] * 5),
    *([("Defend", False)] * 5),
    ("Neutralize", False),
    ("Survivor", False),
]

assert len(CARD_DB) == 84, len(CARD_DB)
assert int(CARD_DB["offerable"].sum()) == 80
assert len(STARTING_DECK) == 12
