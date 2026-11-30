"""Active skills. Class attribute `script` is the game path the class mirrors; weapons get their skills from
data/items.json through REGISTRY (script -> class)."""
import math

from ..combat import attack
from ..skill import Active
from .effects import Dazed, ShieldwallEffect, Staggered
from .injuries import BLUNT, CUTTING


def _mastery(actor, kind):
    return kind in actor.p.specialized


# ------------------------------------------------------------------ hammer
class Smite(Active):
    """skills/actives/smite_skill.nut (+ Reforged hook: mastery Fatigue)"""
    script = "actives/smite_skill"
    id, name = "actives.smite", "Smite"
    base_ap, base_fatigue, direct_damage, damage_bonus = 6, 15, 0.5, 20
    injuries = BLUNT

    def on_after_update(self, p):
        if "hammer" in p.specialized:
            self.fatigue_cost_mult *= 0.75

    def on_use(self, target, free):
        hit = attack(self.actor, target, self, free)
        if hit and target.is_alive():
            target.add_skill(Staggered())
            self.actor.bump("staggers")
            st = target.get("effects.staggered")
            self.log(f"      {target.name} is Staggered for {st.turns} turn(s) (Initiative -> {target.initiative()})")
        return hit


class Shatter(Active):
    """skills/actives/shatter_skill.nut; NWM hammer_skills.nut: -10 to hit, -5 with Ironbreaker"""
    script = "actives/shatter_skill"
    id, name = "actives.shatter", "Shatter"
    base_ap, base_fatigue, direct_damage = 6, 30, 0.4
    injuries = BLUNT

    def on_after_update(self, p):
        if "hammer" in p.specialized:
            self.fatigue_cost_mult *= 0.75

    def on_any_skill_used(self, skill, target, p):
        if skill is self:
            if getattr(self.actor, "ruleset", "nwm") == "reforged":   # vanilla getHitChanceModifier
                p.melee_skill += -5 if "hammer" in p.specialized else -10
            else:                                                       # NWM: -10, +5 with Ironbreaker
                p.melee_skill += -10 + (5 if self.actor.has("perk.rf_deep_impact") else 0)

    def on_use(self, target, free):
        hit = attack(self.actor, target, self, free)
        if hit and target.is_alive():                 # applyEffectToTarget: 1 nothing, 2 knock back, 3 stagger
            e = self.actor.fight.rng.randint(1, 3)
            if e == 2:
                self.log(f"      Shatter effect roll 2 (knock back): " +
                         (f"{target.name} is immune (Stalwart)" if target.p.immune_knockback else "knocked back (no effect in a duel)"))
            elif e == 3:
                target.add_skill(Staggered())
                self.actor.bump("staggers")
                self.log(f"      {target.name} is Staggered for {target.get('effects.staggered').turns} turn(s)")
            else:
                self.log("      Shatter effect roll 1: no effect")
        return hit


class Pummel(Active):
    """Reforged scripts/skills/actives/rf_pummel_skill.nut (granted by NWM Ironbreaker to two-handed hammers).
    Inherits line_breaker.onVerifyTarget: not usable on rooted or knock back immune targets.
    SIMPLIFICATION: the knock back + follow-up step changes nothing in a duel on a line."""
    script = "actives/rf_pummel_skill"
    id, name = "actives.rf_pummel", "Pummel"
    base_ap, base_fatigue, direct_damage = 6, 25, 0.5
    injuries = BLUNT

    def on_after_update(self, p):
        if "hammer" in p.specialized:
            self.fatigue_cost_mult *= 0.75

    def can_target(self, target):
        p = target.p
        return not p.immune_knockback

    def on_use(self, target, free):
        hit = attack(self.actor, target, self, free)
        if hit and target.is_alive():
            target.add_skill(Staggered())
            self.actor.bump("staggers")
        return hit


class DeepImpact(Smite):
    """Reforged (without NWM) perk_rf_deep_impact + actives/rf_deep_impact_skill.convertSkill: a copy of the weapon's
    attack of opportunity (Smite for the Two-Handed Hammer) with ID/name/FatigueCost 25 replaced. ActionPointCost is
    not among the copied fields, so it keeps Smite's 6 AP (the +2 two-handed surcharge lives in the proxy's onItemSet).
    On a hit that deals HP damage: rf_deep_impact_effect on the target, Damage and Melee Skill/Defense multipliers
    lowered by (HP damage / HP left), down to x0.5, until the end of the target's turn."""
    script = "reforged:deep_impact_from_smite"
    id, name = "actives.rf_deep_impact", "Deep Impact"
    base_fatigue = 25

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if skill is not self or not target.is_alive() or dmg_hp == 0:
            return
        from .effects import DeepImpactEffect
        eff = target.get("effects.rf_deep_impact") or target.add_skill(DeepImpactEffect())
        mult = dmg_hp / target.hp
        eff.set_mults(eff.damage_mult - mult, eff.skill_mult - mult)
        self.log(f"      Deep Impact: {target.name} damage x{eff.damage_mult:.2f}, Melee Skill/Defense x{eff.skill_mult:.2f} "
                 f"until the end of its turn")


# ------------------------------------------------------------------ mace
class Cudgel(Active):
    """skills/actives/cudgel_skill.nut: +20 damage, FatigueDealtPerHitMult +4, dazes on a hit"""
    script = "actives/cudgel_skill"
    id, name = "actives.cudgel", "Cudgel"
    base_ap, base_fatigue, direct_damage, damage_bonus = 6, 15, 0.5, 20
    injuries = BLUNT

    def on_after_update(self, p):
        if "mace" in p.specialized:
            self.fatigue_cost_mult = 0.75

    def on_any_skill_used(self, skill, target, p):
        super().on_any_skill_used(skill, target, p)
        if skill is self:
            p.fatigue_dealt_mult += 4.0

    def on_use(self, target, free):
        hit = attack(self.actor, target, self, free)
        if hit and target.is_alive() and not target.p.immune_daze:
            had = target.has("effects.dazed")
            d = target.add_skill(Dazed())
            if not had:
                self.actor.bump("dazes")
                self.log(f"      {target.name} is Dazed (Cudgel) for {d.turns} turn(s)")
        return hit


# ------------------------------------------------------------------ flail
class Pound(Active):
    """skills/actives/pound.nut: +20 damage, ignores shields, head hits +10% armor ignore (+20% with Flail Mastery).
    SIMPLIFICATION: its 30% stun chance is not modeled yet (no stun effect in the engine)."""
    script = "actives/pound"
    id, name = "actives.pound", "Pound"
    base_ap, base_fatigue, direct_damage, damage_bonus = 6, 15, 0.4, 20
    shield_relevant = False
    injuries = BLUNT

    def on_after_update(self, p):
        if "flail" in p.specialized:
            self.fatigue_cost_mult = 0.75

    def on_before_target_hit(self, skill, target, hit):
        if skill is self and hit.part == "Head":
            hit.direct += 0.2 if "flail" in self.actor.p.specialized else 0.1


# ------------------------------------------------------------------ axe
class Chop(Active):
    """skills/actives/chop.nut: 4 AP, 13 Fatigue, +50% head damage"""
    script = "actives/chop"
    id, name = "actives.chop", "Chop"
    base_ap, base_fatigue, direct_damage = 4, 13, 0.3
    injuries = CUTTING

    def on_after_update(self, p):
        if "axe" in p.specialized:
            self.fatigue_cost_mult = 0.75

    def on_any_skill_used(self, skill, target, p):
        super().on_any_skill_used(skill, target, p)
        if skill is self:
            p.head_damage_mult += 0.5


# ------------------------------------------------------------------ shields / generic
class Shieldwall(Active):
    """skills/actives/shieldwall.nut: 4 AP, 20 Fatigue"""
    script = "actives/shieldwall"
    id, name = "actives.shieldwall", "Shieldwall"
    base_ap, base_fatigue = 4, 20
    is_attack = False
    min_range = max_range = 0

    def is_usable(self):
        return not self.actor.has("effects.shieldwall")

    def can_use_on(self, target):
        return self.is_usable() and self.affordable()

    def on_use(self, target, free):
        self.actor.add_skill(ShieldwallEffect())
        self.log(f"    {self.actor.name} Shieldwall (Melee Defense now {self.actor.p.get_melee_defense()})")
        return True


class SplitShield(Active):
    """skills/actives/split_shield.nut + Reforged hook (Smash Shield: Fatigue damage = shield damage) + NWM
    (Ironbreaker halves the shield damage). Always hits; 6 AP with a two-handed weapon, else 4."""
    script = "actives/split_shield"
    id, name = "actives.split_shield", "Smash Shield"
    base_ap, base_fatigue = 4, 15
    uses_hitchance = False

    def reset_costs(self):
        super().reset_costs()
        if self.item is not None and self.item.two_handed:
            self.ap_cost = 6

    def can_target(self, target):
        return target.shield is not None and target.shield.condition > 0

    def on_use(self, target, free):
        dmg = self.item.shield_damage
        ib = self.actor.get("perk.rf_deep_impact")
        if ib is not None and getattr(ib, "discount_ready", False) and not free:
            dmg = round(dmg * 0.5)
        sh = target.shield
        before = sh.condition
        sh.apply_shield_damage(dmg)
        target.change_fatigue(dmg * target.p.fatigue_effect_mult)
        self.log(f"    {self.actor.name} Smash Shield -> {target.name}'s {sh.name}: {before:.0f} -> {sh.condition:.0f}, "
                 f"+{dmg} Fatigue")
        self.actor.emit("on_target_hit", self, target, "Body", 0, 0)
        return True


class Recover(Active):
    """skills/actives/recover_skill.nut + Reforged hook: 9 AP, halves Fatigue (rounded up), ends the turn,
    only as the first action of the turn."""
    script = "actives/recover_skill"
    id, name = "actives.recover", "Recover"
    base_ap, base_fatigue = 9, 0
    is_attack = False
    min_range = max_range = 0

    def is_usable(self):
        return not self.actor.acted_this_turn

    def can_use_on(self, target):
        return self.is_usable() and self.actor.ap >= self.ap_cost

    def on_use(self, target, free):
        a = self.actor
        rec = math.ceil(a.fatigue * 0.5)
        a.fatigue -= rec
        a.ap = 0
        a.bump("recovers")
        self.log(f"    {a.name} uses Recover: Fatigue -{rec} -> {a.fatigue}/{a.fatigue_max()} (turn ends)")
        return True


# ------------------------------------------------------------------ unhold (racial skills, no weapon)
class Sweep(Active):
    """skills/actives/sweep_skill.nut: 4 AP, 20 Fatigue, direct 0.4. Its onUpdate gives the unhold its natural damage
    (+40-80, armor damage x0.8) for all of its attacks. Hits knock the target back (or stagger it if it can't be:
    immune or rooted). AoE over 3 adjacent tiles - a single target in a duel."""
    script = "actives/sweep_skill"
    id, name = "actives.sweep", "Sweeping Strike"
    base_ap, base_fatigue, direct_damage = 4, 20, 0.4
    injuries = BLUNT

    def on_update(self, p):
        p.damage_min += 40
        p.damage_max += 80
        p.damage_armor_mult *= 0.8

    def on_use(self, target, free):
        hit = attack(self.actor, target, self, free)
        if hit and target.is_alive():
            p = target.p
            if not p.immune_knockback and not getattr(p, "is_rooted", False):
                self.actor.fight.knock_back(target, self.actor, self.name)
            else:
                target.add_skill(Staggered())
                self.log(f"      {target.name} can't be knocked back and is Staggered instead")
        return hit


class UnstoppableCharge(Active):
    """skills/actives/unstoppable_charge_skill.nut: 6 AP, 30 Fatigue, jump to an empty tile 1-3 away (path not through
    enemy Zone of Control), only when not in an enemy's Zone of Control, once per turn. On landing, every adjacent
    enemy that isn't stunned: 50% stun (unless immune), 50% knock back (unless immune or rooted)."""
    script = "actives/unstoppable_charge_skill"
    id, name = "actives.unstoppable_charge", "Unstoppable Charge"
    base_ap, base_fatigue = 6, 30
    is_attack = False
    min_range, max_range = 2, 4          # distance to the enemy: the landing tile next to it is 1-3 tiles away

    def __init__(self, item=None, mods=None):
        super().__init__(item, mods)
        self.spent = False

    def on_turn_start(self):
        self.spent = False

    def is_usable(self):
        a = self.actor
        in_zoc = any(o.faction != a.faction and not o.p.is_stunned and not o.is_fleeing() for o in a.fight.adjacent(a))
        return not self.spent and not in_zoc

    def can_use_on(self, target):
        a = self.actor
        return (self.is_usable() and self.affordable() and target is not None
                and self.min_range <= a.fight.distance(a, target) <= self.max_range)

    def on_use(self, target, free):
        a, f = self.actor, self.actor.fight
        self.spent = True
        land = target.x - 1 if target.x > a.x else target.x + 1
        f.set_position(a, land)
        f.log(f"    {a.name} uses Unstoppable Charge and lands next to {target.name}")
        for v in f.adjacent(a):
            if v.faction == a.faction or v.p.is_stunned:
                continue
            if f.rng.randint(1, 2) == 1:
                if not v.p.immune_stun:
                    from .effects import Stunned
                    v.add_skill(Stunned())
                    a.bump("stuns")
                    f.log(f"      {v.name} is stunned for one turn")
            elif not v.p.immune_knockback:
                f.knock_back(v, a, self.name)
        return True


REGISTRY = {c.script: c for c in (Smite, Shatter, Pummel, Cudgel, Pound, Chop, Shieldwall, SplitShield, Recover,
                                  Sweep, UnstoppableCharge)}


class Warcry(Active):
    """skills/actives/warcry.nut: 3 AP, 15 Fatigue, once per turn. Every enemy makes a negative morale check
    (MentalAttack) with difficulty 5 + distance^2.4; allies get a positive check and -20 Fatigue (none in a duel)."""
    script = "actives/warcry"
    id, name = "actives.warcry", "Warcry"
    base_ap, base_fatigue = 3, 15
    is_attack = False
    min_range, max_range = 0, 99

    def __init__(self, item=None, mods=None):
        super().__init__(item, mods)
        self.spent = False

    def on_turn_start(self):
        self.spent = False

    def is_usable(self):
        return not self.spent

    def can_use_on(self, target):
        return self.is_usable() and self.affordable()

    def on_use(self, target, free):
        from ..combat import check_morale
        a = self.actor
        self.spent = True
        self.log(f"    {a.name} uses Warcry")
        a.bump("warcries")
        for o in a.fight.actors:
            if o is a or not o.is_alive() or o.faction == a.faction:
                continue
            check_morale(o, -1, 5 + a.fight.distance(a, o) ** 2.4, "Warcry")
        return True


REGISTRY[Warcry.script] = Warcry


class Batter(Active):
    """skills/actives/hammer.nut (Batter, one-handed hammers): 4 AP, 14 Fatigue, direct 0.5, at least 10 HP damage."""
    script = "actives/hammer"
    id, name = "actives.hammer", "Batter"
    base_ap, base_fatigue, direct_damage = 4, 14, 0.5
    injuries = BLUNT

    def on_after_update(self, p):
        if "hammer" in p.specialized:
            self.fatigue_cost_mult *= 0.75

    def on_any_skill_used(self, skill, target, p):
        super().on_any_skill_used(skill, target, p)
        if skill is self:
            p.damage_minimum = max(p.damage_minimum, 10)


class DestroyArmor(Active):
    """skills/actives/crush_armor.nut (Destroy Armor): 4 AP, 25 Fatigue, armor damage only (x1.5, x2.0 with Hammer
    Mastery), no regular damage, at least 10 HP damage. Reforged adds the Blunt damage type."""
    script = "actives/crush_armor"
    id, name = "actives.crush_armor", "Destroy Armor"
    base_ap, base_fatigue, direct_damage = 4, 25, 0.0
    injuries = BLUNT          # stands for "Blunt damage type"; no injury can result (no regular damage beyond 10)

    def on_after_update(self, p):
        if "hammer" in p.specialized:
            self.fatigue_cost_mult *= 0.75

    def on_any_skill_used(self, skill, target, p):
        super().on_any_skill_used(skill, target, p)
        if skill is self:
            p.damage_armor_mult *= 2.0 if "hammer" in self.actor.p.specialized else 1.5
            p.damage_regular_mult *= 0.0
            p.damage_minimum = max(p.damage_minimum, 10)


for _c in (Batter, DestroyArmor):
    REGISTRY[_c.script] = _c


def add_bleed(target, src):
    from .effects import Bleeding
    if target.is_alive() and not getattr(target.p, "immune_bleeding", False):
        eff = target.add_skill(Bleeding())
        src.bump("bleeds")
        return eff
    return None


class Cleave(Active):
    """skills/actives/cleave.nut: 4 AP, 12 Fatigue (+3 on the Two-Handed Scimitar), direct 0.25; a hit dealing at least
    6 HP adds a bleeding stack (Reforged stacking bleed)."""
    script = "actives/cleave"
    id, name = "actives.cleave", "Cleave"
    base_ap, base_fatigue, direct_damage = 4, 12, 0.25
    injuries = CUTTING

    def on_after_update(self, p):
        if "cleaver" in p.specialized:
            self.fatigue_cost_mult = 0.75

    def on_use(self, target, free):
        before = target.hp
        hit = attack(self.actor, target, self, free)
        if hit and target.is_alive() and before - target.hp >= 6:
            add_bleed(target, self.actor)
        return hit


class Decapitate(Active):
    """skills/actives/decapitate.nut: 4 AP, 20 Fatigue, direct 0.25, damage x(1 + missing HP fraction of the target)."""
    script = "actives/decapitate"
    id, name = "actives.decapitate", "Decapitate"
    base_ap, base_fatigue, direct_damage = 4, 20, 0.25
    injuries = CUTTING

    def on_after_update(self, p):
        if "cleaver" in p.specialized:
            self.fatigue_cost_mult = 0.75

    def on_any_skill_used(self, skill, target, p):
        super().on_any_skill_used(skill, target, p)
        if skill is self and target is not None:
            p.damage_regular_mult += 1.0 - target.hp / float(target.hp_max())


for _c in (Cleave, Decapitate):
    REGISTRY[_c.script] = _c
