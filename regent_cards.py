"""Regent card database used by the deck advisor.

Migrated from the validated Colab v1 database without changing card weights/tags.
"""

import pandas as pd

#@title 2. Regent card database + editable evaluation tags
#
# base_quality is intentionally a PRIOR, not a tier-list verdict.
# The final score can move substantially based on your deck.
# forge_dependency:
#   0.0 = Forge is absent/incidental
#   ~0.3 = card is independently useful and Forge is a side benefit
#   ~1.0 = card mainly belongs to a Sovereign Blade / Forge plan

CARD_ROWS = [
    # name, type, rarity, energy_cost, base_quality, tags, forge_dependency, summary
    ("Alignment", "Skill", "Uncommon", 0, 7.2, "star_spend,energy,resource", 0.0, "Spend Stars to gain Energy; strong conversion when Star generation is healthy."),
    ("Arsenal", "Power", "Rare", 1, 6.3, "create_payoff,strength,scaling", 0.0, "Created-card payoff that turns creation into Strength scaling."),
    ("Astral Pulse", "Attack", "Common", 0, 7.8, "star_spend,damage,aoe,multi_hit", 0.0, "Star-cost multi-hit AoE attack; efficient payoff when Stars are available."),
    ("Beat into Shape", "Attack", "Rare", 1, 6.0, "damage,forge,multi_hit,forge_payoff", 0.8, "Damage plus Forge that improves with repeated hits on the target."),
    ("BEGONE!", "Skill", "Common", 1, 7.0, "minion,transform,deck_thin,utility", 0.0, "Transforms a card into a Minion card; improves weak-card density."),
    ("Big Bang", "Skill", "Rare", 0, 9.2, "draw,star_gen,energy,forge,resource,exhaust", 0.2, "Premium resource burst: card flow, resources, and incidental Forge."),
    ("Black Hole", "Power", "Uncommon", 1, 8.6, "star_trigger,damage,aoe,scaling", 0.0, "Deals AoE damage whenever Stars are gained or spent."),
    ("Bombardment", "Attack", "Rare", 3, 6.8, "damage,exhaust,delayed", 0.0, "Heavy delayed/exhaust attack that can recur from Exhaust."),
    ("Bulwark", "Skill", "Uncommon", 2, 7.9, "block,forge", 0.25, "Large Block with substantial incidental Forge; good even outside a Forge deck."),
    ("Bundle of Joy", "Skill", "Rare", 1, 5.8, "card_create,utility", 0.0, "Creates multiple random Colorless cards; variable but enables creation payoffs."),
    ("Celestial Might", "Attack", "Common", 2, 6.7, "damage,multi_hit", 0.0, "Straightforward multi-hit damage."),
    ("CHARGE!!", "Skill", "Uncommon", 1, 7.2, "minion,transform,deck_thin,setup", 0.0, "Transforms cards in the draw pile into efficient Minion attacks."),
    ("Child of the Stars", "Power", "Uncommon", 1, 8.7, "star_trigger,block,scaling", 0.0, "Turns Star spending into Block; excellent with frequent or large Star spending."),
    ("Cloak of Stars", "Skill", "Common", 0, 7.1, "star_spend,block", 0.0, "Star-cost Block that preserves Energy for setup or attacks."),
    ("Collision Course", "Attack", "Common", 0, 6.1, "damage,card_create", 0.0, "Free frontloaded damage with a Debris drawback/creation interaction."),
    ("Comet", "Attack", "Rare", 0, 8.9, "star_spend,damage,debuff,finisher", 0.0, "Very high single-target Star payoff with Weak and Vulnerable."),
    ("Conqueror", "Skill", "Uncommon", 1, 5.5, "forge,forge_payoff,burst", 1.0, "Dedicated Sovereign Blade burst support."),
    ("Convergence", "Skill", "Uncommon", 1, 8.1, "star_gen,energy,retain,setup,resource", 0.0, "Sets up next turn with Energy/Stars while retaining the current hand."),
    ("Cosmic Indifference", "Skill", "Common", 1, 6.6, "block,topdeck,deck_control", 0.0, "Block plus discard-pile/top-deck manipulation."),
    ("Crash Landing", "Attack", "Rare", 1, 7.1, "damage,aoe,card_create,frontload", 0.0, "Large cheap AoE with a Debris drawback."),
    ("Crescent Spear", "Attack", "Common", 1, 6.2, "star_spend,damage,star_density", 0.0, "Star-cost attack scaling with the number of Star-cost cards in the deck."),
    ("Crush Under", "Attack", "Common", 1, 7.1, "damage,aoe,debuff,mitigation", 0.0, "AoE plus temporary Strength reduction."),
    ("Decisions, Decisions", "Skill", "Rare", 0, 9.0, "star_spend,draw,skill_combo,scaling,exhaust", 0.0, "Huge Star-cost skill payoff: draw and repeat a Skill multiple times."),
    ("Defend", "Skill", "Starter", 1, 2.5, "block,basic", 0.0, "Starter Block card."),

    ("Devastate", "Attack", "Uncommon", 1, 7.1, "star_spend,damage,finisher", 0.0, "High single-target Star-cost damage."),
    ("Dying Star", "Attack", "Rare", 1, 8.3, "star_spend,damage,aoe,debuff,mitigation", 0.0, "Star-cost AoE plus a very large temporary enemy Strength reduction."),
    ("Falling Star", "Attack", "Starter", 0, 6.4, "star_spend,damage,debuff", 0.0, "Starter Star-cost attack applying Weak and Vulnerable."),
    ("Foregone Conclusion", "Skill", "Rare", 1, 7.4, "draw,deck_control,setup", 0.0, "Selects future draw-pile cards for the next turn."),
    ("Furnace", "Power", "Uncommon", 1, 5.8, "forge,scaling", 0.85, "Passive Forge each turn; primarily a Sovereign Blade plan."),
    ("Gamma Blast", "Attack", "Uncommon", 0, 8.6, "star_spend,damage,debuff", 0.0, "Excellent medium-cost Star payoff with damage, Weak, and Vulnerable."),
    ("Gather Light", "Skill", "Common", 1, 8.0, "block,star_gen,resource", 0.0, "Efficient Block plus a Star; safe generator in almost any deck."),
    ("Genesis", "Power", "Rare", 2, 8.8, "star_gen,scaling,resource", 0.0, "Persistent Star generation every turn."),
    ("Glimmer", "Skill", "Uncommon", 1, 7.4, "draw,topdeck,deck_control", 0.0, "Draw plus hand/top-deck control."),
    ("Glitterstream", "Skill", "Common", 2, 6.5, "block,delayed", 0.0, "Block now plus additional defensive value next turn."),
    ("Glow", "Skill", "Common", 1, 9.1, "star_gen,draw,resource", 0.0, "Premier Star generator with card flow."),
    ("GUARDS!!!", "Skill", "Rare", 2, 8.8, "minion,transform,deck_thin,block,exhaust", 0.0, "Transforms weak cards into defensive Minion cards while thinning quality."),
    ("Guiding Star", "Attack", "Common", 1, 8.0, "star_spend,damage,draw,delayed", 0.0, "Efficient Star-cost damage with next-turn card flow."),
    ("Heavenly Drill", "Attack", "Rare", 0, 7.3, "damage,energy_payoff,multi_hit,finisher", 0.0, "X-style Energy payoff that becomes much stronger at high Energy."),
    ("Hegemony", "Attack", "Uncommon", 2, 7.1, "damage,resource,delayed", 0.0, "Damage with a next-turn resource refund."),
    ("Heirloom Hammer", "Attack", "Rare", 2, 5.9, "damage,card_create,create_payoff", 0.0, "Damage plus duplication support for created/Colorless cards."),
    ("Hidden Cache", "Skill", "Common", 1, 8.8, "star_gen,resource,delayed", 0.0, "Large two-turn Star generation; excellent when the deck has real Star demand."),
    ("I Am Invincible", "Skill", "Rare", 1, 7.6, "block,topdeck,deck_control", 0.0, "Block with a top-of-draw-pile autoplay payoff."),
    ("Kingly Kick", "Attack", "Uncommon", 4, 6.9, "damage,draw_scaling", 0.0, "Heavy attack whose cost improves as it is drawn repeatedly."),
    ("Kingly Punch", "Attack", "Uncommon", 1, 7.2, "damage,draw_scaling", 0.0, "Attack that grows stronger as it is drawn."),
    ("Knockout Blow", "Attack", "Uncommon", 3, 6.4, "damage,star_gen,finisher", 0.0, "Heavy damage with a large Star reward on lethal."),
    ("Know Thy Place", "Skill", "Common", 0, 7.4, "debuff,exhaust,utility", 0.0, "Free Weak + Vulnerable setup that Exhausts."),

    ("Lunar Blast", "Attack", "Uncommon", 0, 7.0, "damage,skill_combo", 0.0, "Zero-Energy attack scaling with Skills played this turn."),
    ("Make It So", "Attack", "Rare", 0, 8.1, "damage,skill_combo,recurring", 0.0, "Recurring attack rewarded by playing multiple Skills."),
    ("Manifest Authority", "Skill", "Uncommon", 1, 7.0, "block,card_create", 0.0, "Block plus a random created Colorless card."),
    ("Monarch's Gaze", "Power", "Rare", 2, 8.0, "debuff,mitigation,multi_hit,scaling", 0.0, "Attacks temporarily reduce enemy Strength; especially good with multi-hit/AoE."),
    ("Monologue", "Skill", "Uncommon", 0, 7.3, "strength,card_spam,scaling", 0.0, "Temporary Strength gain for every card played this turn."),
    ("Neutron Aegis", "Power", "Rare", 1, 8.2, "star_spend,block,plating,scaling", 0.0, "Large Star-cost persistent defensive scaling through Plating."),
    ("Orbit", "Power", "Uncommon", 2, 8.1, "energy,resource,scaling,card_spam", 0.0, "Refunds Energy after enough Energy is spent; strong engine card."),
    ("Pale Blue Dot", "Power", "Uncommon", 1, 7.6, "draw,card_spam,scaling", 0.0, "Rewards 5+ card turns with next-turn draw."),
    ("Parry", "Power", "Uncommon", 1, 5.4, "forge_payoff,block,scaling", 1.0, "Defensive payoff for repeatedly playing Sovereign Blade."),
    ("Particle Wall", "Skill", "Uncommon", 0, 9.0, "star_spend,block,recurring", 0.0, "Repeatable Star-cost Block that returns to hand."),
    ("Patter", "Skill", "Common", 1, 7.0, "block,vigor", 0.0, "Block plus Vigor for the next attack."),
    ("Photon Cut", "Attack", "Common", 1, 7.3, "damage,draw,topdeck,deck_control", 0.0, "Damage, draw, and hand/top-deck control."),
    ("Pillar of Creation", "Power", "Uncommon", 1, 7.5, "create_payoff,block,scaling", 0.0, "Created cards also generate Block; creation-package defensive engine."),
    ("Prophesize", "Skill", "Uncommon", 2, 7.2, "draw", 0.0, "Very large raw card draw."),
    ("Quasar", "Skill", "Uncommon", 0, 5.8, "star_spend,card_create,utility", 0.0, "Star-cost discover-style Colorless creation."),
    ("Radiate", "Attack", "Uncommon", 0, 8.3, "damage,aoe,star_trigger", 0.0, "AoE damage for each Star gained this turn."),
    ("Refine Blade", "Skill", "Common", 1, 6.9, "forge,energy,delayed,resource", 0.35, "Forge plus next-turn Energy; useful side effect even without committing to Forge."),
    ("Reflect", "Skill", "Uncommon", 1, 8.8, "star_spend,block,mitigation", 0.0, "Premium Star-cost Block that reflects blocked attack damage."),
    ("Resonance", "Skill", "Uncommon", 1, 7.7, "star_spend,strength,debuff,scaling", 0.0, "Star-cost Strength gain plus enemy Strength reduction."),
    ("Royal Gamble", "Skill", "Uncommon", 0, 8.4, "star_spend,star_gen,resource,exhaust", 0.0, "Spend a large Star amount to gain even more Stars; engine amplifier, not an early generator."),
    ("Royalties", "Power", "Rare", 1, 5.5, "gold,economy", 0.0, "Combat power that converts wins into extra Gold; long-run value, little immediate combat help."),
    ("Seeking Edge", "Power", "Rare", 1, 5.1, "forge,forge_payoff,aoe", 1.0, "Makes Sovereign Blade hit all enemies; dedicated Forge payoff."),
    ("Seven Stars", "Attack", "Rare", 2, 8.6, "star_spend,damage,aoe,multi_hit,finisher", 0.0, "Expensive Star-cost seven-hit AoE finisher."),

    ("Shining Strike", "Attack", "Uncommon", 1, 8.1, "damage,star_gen,topdeck,resource", 0.0, "Damage + Stars and returns to the top of the draw pile."),
    ("Solar Strike", "Attack", "Common", 1, 7.8, "damage,star_gen,resource", 0.0, "Efficient damage plus Star generation."),
    ("Spectrum Shift", "Power", "Uncommon", 2, 6.1, "card_create,scaling", 0.0, "Generates random Colorless cards each turn."),
    ("Spoils of Battle", "Skill", "Common", 1, 7.2, "forge,draw", 0.3, "Draw plus Forge; the card flow makes the Forge mostly a bonus."),
    ("Stardust", "Attack", "Uncommon", 0, 8.9, "star_spend,damage,multi_hit,finisher", 0.0, "X-Star flexible multi-hit finisher; rewards excess Star generation."),
    ("Strike", "Attack", "Starter", 1, 2.5, "damage,basic", 0.0, "Starter damage card."),
    ("Summon Forth", "Skill", "Uncommon", 1, 5.8, "forge,forge_payoff", 0.95, "Fetches Sovereign Blade and Forges it; dedicated Forge support."),
    ("Supermassive", "Attack", "Uncommon", 1, 6.4, "damage,create_payoff,scaling", 0.0, "Damage scales with cards created during combat."),
    ("Sword Sage", "Power", "Rare", 2, 5.0, "forge_payoff,multi_hit,scaling", 1.0, "Makes Sovereign Blade hit an additional time; highly Forge-dependent."),
    ("Terraforming", "Skill", "Uncommon", 1, 7.3, "vigor,damage_support", 0.0, "Large Vigor setup for a future attack."),
    ("The Smith", "Skill", "Rare", 1, 4.9, "star_spend,forge,forge_payoff,finisher", 1.0, "Massive Forge; powerful only when Sovereign Blade is a real plan."),
    ("Tyranny", "Power", "Rare", 1, 8.4, "draw,exhaust,deck_thin,scaling", 0.0, "Draws and Exhausts a card each turn, accelerating deck refinement/cycling."),
    ("Venerate", "Skill", "Starter", 1, 5.7, "star_gen,resource,basic", 0.0, "Starter Star generator."),
    ("Void Form", "Power", "Rare", 3, 9.2, "energy,star_support,scaling,setup", 0.0, "Ends the setup turn, then makes the first cards each turn free, including Star costs."),
    ("Wrought in War", "Attack", "Common", 1, 6.8, "damage,forge", 0.4, "Attack plus Forge; usable as normal damage with a secondary Blade benefit."),
]

columns = ["name", "type", "rarity", "energy_cost", "base_quality", "tags", "forge_dependency", "summary"]
CARD_DB = pd.DataFrame(CARD_ROWS, columns=columns).set_index("name")
CARD_DB["tagset"] = CARD_DB["tags"].apply(lambda s: set(x.strip() for x in s.split(",") if x.strip()))
CARD_DB["offerable"] = CARD_DB["rarity"].ne("Starter")

STARTING_DECK = [
    *( [("Strike", False)] * 4 ),
    *( [("Defend", False)] * 4 ),
    ("Falling Star", False),
    ("Venerate", False),
]

assert len(CARD_DB) == 84
assert int(CARD_DB['offerable'].sum()) == 80
