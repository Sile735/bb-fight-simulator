"""Game constants. Each one names the script it comes from (paths relative to game_scripts/scripts or the mods)."""
import math

# config/character.nut  Const.Combat
FATIGUE_PER_HIT = 5                 # FatigueReceivedPerHit
FATIGUE_ON_MISS = 2                 # FatigueLossOnBeingMissed
ARMOR_DIRECT_MITIGATION = 0.1       # ArmorDirectDamageMitigationMult
INJURY_MIN_DAMAGE = 10              # InjuryMinDamage
WEAPON_SPEC_FATIGUE = 0.75          # WeaponSpecFatigueMult
DOUBLE_GRIP_MULT = 1.25             # DoubleGripDamageMult
HEAD_DAMAGE_MULT = 1.5              # CharacterProperties.DamageAgainstMult[Head]
HEAD_HIT_CHANCE = 25                # CharacterProperties.HitChance[Head]
# config/character.nut  Const.Morale
MORALE_ON_HIT_MIN = 15              # OnHitMinDamage
MORALE_ON_HIT_BASE = -40            # OnHitBaseDifficulty
OPPONENT_ADJ_MULT = 3               # OpponentsAdjacentMult
ALLY_ADJ_MULT = 3                   # AlliesAdjacentMult
# config/character.nut  movement on FlatGround (TerrainType 2)
MOVE_AP, MOVE_FAT = 2, 4            # DefaultMovementAPCost[2], DefaultMovementFatigueCost[2]
# Modular Vanilla config
HIT_CHANCE_MIN, HIT_CHANCE_MAX = 5, 95
HEAD_INJURY_MULT = 1.25             # MV_HeadshotInjuryThresholdMult
# Reforged
BONUS_PER_REACH = 5                 # config/reach.nut
REACH_DEFAULT = {"human": 2, "orc": 3, "goblin": 1}
DIRECT_LIMIT = 0.95                 # scripts/skills/special/rf_direct_damage_limiter.nut

# skills/special/morale_check.nut
FLEEING, BREAKING, WAVERING, STEADY, CONFIDENT = 0, 1, 2, 3, 4
MORALE_NAMES = ["Fleeing", "Breaking", "Wavering", "Steady", "Confident"]
MORALE_MULT = {CONFIDENT: 1.1, STEADY: 1.0, WAVERING: 0.9, BREAKING: 0.8, FLEEING: 0.7}

HEAD, BODY = "Head", "Body"

# NWM 0.3.6+ Ironbreaker (20% in 0.3.6, 25% from 0.3.7): a full armor break deals this share of the hit's armor damage to HP (0 = NWM 0.3.5)
NWM_IRONBREAKER_BREAK_DAMAGE_PCT = 0.25

# What-if switch (run.py --always-hit): every attack that rolls to hit connects (hit chance 100%). Not a game rule.
ALWAYS_HIT = False
PADDING_UPGRADE_IDS = ("armor_upgrade.additional_padding",)

# Compatibility switch for the regression test against the legacy single-file simulator: the legacy code did not
# draw rf_direct_damage_limiter's armor-ignore roll. The game always draws it (onBeforeTargetHit), so False = faithful.
LEGACY_RNG = False


def sq_round(x):
    """Squirrel Math.round: floor(x + 0.5)."""
    return math.floor(x + 0.5)


def round_dec1(x):
    """MSU.Math.roundToDec(x, 1)."""
    return sq_round(x * 10) / 10.0
