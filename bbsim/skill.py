"""Skill base classes. Like the game, perks, effects, racial traits and active skills are all "skills" living in the
actor's skill container, and react to the same events (skills/skill.nut + MSU events).

Events (called in container order for every skill of the actor):
  on_update(p) / on_after_update(p)             building current properties
  on_any_skill_used(skill, target, p)            attacker: properties for one use of `skill`  (onAnySkillUsed)
  on_being_attacked(attacker, skill, p)          defender: properties for defense             (onBeingAttacked)
  on_before_damage_received(attacker, skill, hit, p)  defender: properties while being hit     (onBeforeDamageReceived)
  on_before_target_hit(skill, target, hit)       attacker, before damage                      (onBeforeTargetHit)
  on_target_hit(skill, target, part, dmg_hp, dmg_armor)                                        (onTargetHit)
  on_target_missed(skill, target)
  on_before_any_skill_executed(skill, target, free)                                            (MSU)
  on_any_skill_executed(skill, target, free)                                                   (MSU)
  on_any_skill_executed_fully(skill, target, free)                                             (MSU)
  on_turn_start() / on_turn_end() / on_round_start()
  on_added() / on_refresh() / on_removed()
"""
import math

from .const import round_dec1


class Skill:
    id = ""
    name = ""
    order = 100            # lower = earlier (Const.SkillOrder); specials that must run last use high values
    stacking = False       # IsStacking: when False, adding a second copy refreshes the existing one
    is_active = False
    source = ""            # script this class mirrors

    def __init__(self):
        self.actor = None

    @property
    def fight(self):
        return self.actor.fight

    def log(self, s):
        if self.actor and self.actor.fight:
            self.actor.fight.log(s)

    def remove(self):
        if self.actor:
            self.actor.remove_skill(self)

    # --- events (no-ops)
    def on_added(self): pass
    def on_refresh(self): pass
    def on_removed(self): pass
    def on_update(self, p): pass
    def on_after_update(self, p): pass
    def on_any_skill_used(self, skill, target, p): pass
    def on_being_attacked(self, attacker, skill, p): pass
    def on_before_damage_received(self, attacker, skill, hit, p): pass
    def on_before_target_hit(self, skill, target, hit): pass
    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor): pass
    def on_target_missed(self, skill, target): pass
    def on_missed(self, attacker, skill): pass
    def on_before_any_skill_executed(self, skill, target, free): pass
    def on_any_skill_executed(self, skill, target, free): pass
    def on_any_skill_executed_fully(self, skill, target, free): pass
    def on_movement_started(self): pass
    def on_movement_finished(self): pass
    def on_turn_start(self): pass
    def on_turn_end(self): pass
    def on_round_start(self): pass


class Effect(Skill):
    """Status effect with an optional duration counted down at the end of its owner's turns."""
    turns = 0

    def status(self):
        return f"{self.name}{' ' + str(self.turns) if self.turns else ''}"


class Active(Skill):
    """Active skill. Costs are rebuilt on every property update (base values, then on_after_update adjustments by
    the skill itself and by perks), mirroring how the game resets them in skill_container.update."""
    is_active = True
    is_attack = True
    base_ap = 4
    base_fatigue = 10
    direct_damage = 0.3         # DirectDamageMult of the skill
    hit_bonus = 0               # flat Melee Skill bonus for this skill (applied in its own on_any_skill_used)
    damage_bonus = 0            # flat damage added to DamageRegularMin/Max for this skill
    shield_relevant = True      # IsShieldRelevant
    uses_hitchance = True
    injuries = None             # (body table, head table)
    weapon_kind = None          # "hammer", "mace", ... for mastery checks
    min_range, max_range = 1, 1
    is_free_ok = True

    def __init__(self, item=None, mods=None):
        super().__init__()
        self.item = item
        self.ap_cost = self.base_ap
        self.fatigue_cost_mult = 1.0
        self.fatigue_extra = 0
        for k, (op, v) in (mods or {}).items():
            if k == "FatigueCost":
                self.base_fatigue = self.base_fatigue + v if op == "+=" else v
            elif k == "ActionPointCost":
                self.base_ap = self.base_ap + v if op == "+=" else v

    def reset_costs(self):
        self.ap_cost = self.base_ap
        self.fatigue_cost_mult = 1.0

    def fatigue_cost(self):  # MV skill.getFatigueCost
        p = self.actor.p
        cost = self.base_fatigue * self.fatigue_cost_mult * p.fatigue_effect_mult + self.fatigue_extra
        return max(0, math.ceil(round_dec1(cost)))

    def weapon_is(self, kind):
        return self.item is not None and kind in self.item.weapon_types

    def on_any_skill_used(self, skill, target, p):
        if skill is self:
            p.damage_min += self.damage_bonus
            p.damage_max += self.damage_bonus
            p.melee_skill += self.hit_bonus

    def is_usable(self):
        return True

    def can_target(self, target):
        return True

    def affordable(self):
        a = self.actor
        return a.ap >= self.ap_cost and a.fatigue + self.fatigue_cost() <= a.fatigue_max()

    def can_use_on(self, target):
        a = self.actor
        if not self.is_usable() or not self.affordable():
            return False
        if target is not None:
            d = a.fight.distance(a, target)
            if not (self.min_range <= d <= self.max_range) or not self.can_target(target):
                return False
        return True

    def on_use(self, target, free):
        """Override: the skill's effect. Return True on success (hit)."""
        from .combat import attack
        return attack(self.actor, target, self, free)
