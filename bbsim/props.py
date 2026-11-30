"""Character properties (mirror of a subset of Const.CharacterProperties, config/character.nut + Reforged/MV additions).

Field names follow the game's, in snake_case. Getter methods mirror Reforged's CharacterProperties getters.
"""
import copy
import math

from .const import HEAD_DAMAGE_MULT, HEAD_HIT_CHANCE, round_dec1


class Props:
    def __init__(self):
        self.hitpoints = 0
        self.hitpoints_mult = 1.0
        self.stamina = 0
        self.stamina_mult = 1.0
        self.bravery = 0
        self.bravery_mult = 1.0
        self.initiative = 0
        self.initiative_mult = 1.0
        self.fatigue_to_initiative_rate = 1.0       # FatigueToInitiativeRate (Skirmisher: x0.5)
        self.melee_skill = 0
        self.melee_skill_mult = 1.0
        self.melee_defense = 0
        self.melee_defense_mult = 1.0
        self.action_points = 9
        self.fatigue_recovery = 15
        self.fatigue_effect_mult = 1.0
        self.threat = 0
        self.threat_on_hit = 0                      # ThreatOnHit (Fearsome)
        self.initiative_for_turn_order_add = 0      # InitiativeForTurnOrderAdditional
        self.bonus_per_reach_advantage = 0          # Reforged BonusPerReachAdvantage
        self.movement_fatigue = 4                   # FatigueCosts[FlatGround]: 4 default, 2 with Pathfinder
        self.negative_status_duration = 0           # NegativeStatusEffectDuration
        self.threshold_to_receive_injury_mult = 1.0
        self.threshold_to_inflict_injury_mult = 1.0
        # Reforged reach
        self.reach = 0
        self.reach_mult = 1.0
        self.defensive_reach_ignore = 0
        self.offensive_reach_ignore = 0
        # damage dealt
        self.damage_min = 0
        self.damage_max = 0
        self.damage_total_mult = 1.0
        self.damage_regular_mult = 1.0
        self.damage_armor_mult = 1.0
        self.melee_damage_mult = 1.0
        self.direct_add = 0.0
        self.direct_melee_add = 0.0
        self.direct_mult = 1.0
        self.head_hit_chance = HEAD_HIT_CHANCE        # HitChance[Head]
        self.head_damage_mult = HEAD_DAMAGE_MULT      # DamageAgainstMult[Head]
        self.body_damage_mult = 1.0                   # DamageAgainstMult[Body]
        self.fatigue_dealt_mult = 1.0                 # FatigueDealtPerHitMult
        self.damage_minimum = 0                       # DamageMinimum (Batter / Destroy Armor: 10)
        # damage received
        self.dmg_recv_total = 1.0
        self.dmg_recv_regular = 1.0
        self.dmg_recv_armor = 1.0
        self.dmg_recv_direct = 1.0
        self.dmg_recv_melee = 1.0
        # armor (filled by armor items)
        self.armor = {"Head": 0.0, "Body": 0.0}
        # movement
        self.movement_ap_add = 0
        # flags
        self.immune_knockback = False
        self.immune_stun = False
        self.immune_daze = False
        self.resistant_physical = False
        self.resistant_any = False
        self.affected_by_injuries = True
        self.affected_by_fresh_injuries = True
        self.is_stunned = False
        self.specialized = set()                      # IsSpecializedInX: "hammer", "mace", "flail", "axe", "shields"...

    def clone(self):
        p = copy.copy(self)
        p.armor = dict(self.armor)
        p.specialized = set(self.specialized)
        return p

    # Reforged CharacterProperties.__getValueWithMult
    @staticmethod
    def value_with_mult(value, mult):
        m = mult if value > 0 else (1.0 / mult if mult > 1.0 else 2.0 - mult)
        return math.floor(round_dec1(value * m))

    def get_melee_defense(self):
        return self.value_with_mult(self.melee_defense, self.melee_defense_mult)

    def get_bravery(self):
        return self.value_with_mult(self.bravery, self.bravery_mult)

    def get_reach(self):
        return math.floor(self.reach * self.reach_mult)
