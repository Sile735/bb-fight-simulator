"""Special skills every actor carries."""
from .. import const
from ..const import (BONUS_PER_REACH, BREAKING, CONFIDENT, DIRECT_LIMIT, FLEEING, MORALE_MULT,
                     STEADY, WAVERING)
from ..skill import Skill


def note(p, text):
    p._notes = getattr(p, "_notes", []) + [text]


class Reach(Skill):
    """Reforged scripts/skills/special/rf_reach.nut"""
    id = "special.rf_reach"
    order = 10_000
    source = "mod_reforged scripts/skills/special/rf_reach.nut"

    def __init__(self):
        super().__init__()
        self.hit_enemies = set()

    def on_any_skill_used(self, skill, target, p):
        p._reach_bonus = 0
        if not getattr(skill, "is_attack", False) or target is None or self.actor.fight.distance(self.actor, target) > 2:
            return
        tp = target.props_for_defense(self.actor, skill)
        diff = p.get_reach() - tp.get_reach()
        if diff == 0:
            return
        if diff > 0:
            diff = max(0, diff - tp.defensive_reach_ignore)
        else:
            if id(target) in self.hit_enemies:
                diff = 0
            diff = min(0, diff + p.offensive_reach_ignore)
        if diff == 0:
            return
        bonus = sum(max(1, BONUS_PER_REACH - i) for i in range(abs(diff)))
        if diff > 0:
            bonus = bonus + diff * p.bonus_per_reach_advantage
        else:
            bonus = -bonus + diff * tp.bonus_per_reach_advantage
        p._reach_bonus = bonus
        p.melee_skill += bonus

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if target.is_alive():
            self.hit_enemies.add(id(target))

    def on_target_missed(self, skill, target):
        self.hit_enemies.discard(id(target))

    def on_turn_start(self):
        self.hit_enemies.clear()

    def on_turn_end(self):
        self.hit_enemies.clear()


class DirectDamageLimiter(Skill):
    """Reforged scripts/skills/special/rf_direct_damage_limiter.nut: armor-ignoring share capped at 95%, the excess
    becomes a chance to ignore armor completely."""
    id = "special.rf_direct_damage_limiter"
    order = 10_010

    def __init__(self):
        super().__init__()
        self.full_ignore_chance = 0

    def on_any_skill_used(self, skill, target, p):
        self.full_ignore_chance = 0
        dd = getattr(skill, "direct_damage", 1.0)
        if dd < 1.0:
            direct = p.direct_mult * (dd + p.direct_add + p.direct_melee_add)
            if direct >= DIRECT_LIMIT:
                self.full_ignore_chance = int(min(DIRECT_LIMIT, direct - DIRECT_LIMIT) * 100)

    def on_before_target_hit(self, skill, target, hit):
        if getattr(skill, "direct_damage", 1.0) < 1.0:
            if not const.LEGACY_RNG and self.actor.fight.rng.randint(1, 100) <= self.full_ignore_chance:
                hit.direct = 1.0
                hit.notes.append("ignores armor completely")
            else:
                hit.direct = min(DIRECT_LIMIT, hit.direct)


class MoraleState(Skill):
    """skills/special/morale_check.nut onUpdate"""
    id = "special.morale_check"

    def on_update(self, p):
        m = self.actor.morale
        mult = MORALE_MULT[m]
        if m != STEADY:
            p.melee_skill_mult *= mult
            p.melee_defense_mult *= mult
            if m <= WAVERING:
                p.bravery_mult *= mult


class DoubleGrip(Skill):
    """skills/special/double_grip.nut + Reforged hook (per weapon type bonuses). Not modeled yet: flags itself
    when it would apply, so results that depend on it are marked."""
    id = "special.double_grip"

    def on_update(self, p):
        a = self.actor
        w = a.weapon
        if w is not None and a.items["offhand"] is None and not w.two_handed and w.d.get("IsDoubleGrippable", True):
            if "special.double_grip (Reforged per-weapon bonuses)" not in a.missing:
                a.missing.append("special.double_grip (Reforged per-weapon bonuses)")


class FormidableApproachManager(Skill):
    """Reforged scripts/skills/special/rf_formidable_approach_manager.nut: when an actor finishes moving, enemies no
    longer adjacent are unregistered and newly adjacent ones registered in both actors' Formidable Approach perks.
    A melee hit on a target with the perk unregisters the attacker from it."""
    id = "special.rf_formidable_approach_manager"

    def __init__(self):
        super().__init__()
        self.before = []

    def on_movement_started(self):
        a = self.actor
        self.before = [o for o in a.fight.adjacent(a) if o.faction != a.faction]

    def on_movement_finished(self):
        a = self.actor
        f = a.fight
        mine = a.get("perk.rf_formidable_approach")
        for o in self.before:
            if f.distance(a, o) > 1:
                theirs = o.get("perk.rf_formidable_approach")
                if theirs:
                    theirs.unregister(a)
                if mine:
                    mine.unregister(o)
        for o in f.adjacent(a):
            if o.faction == a.faction or o in self.before:
                continue
            theirs = o.get("perk.rf_formidable_approach")
            if theirs:
                theirs.register(a)
            if mine:
                mine.register(o)
        self.before = []

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if target.is_alive():
            perk = target.get("perk.rf_formidable_approach")
            if perk:
                perk.unregister(self.actor)
