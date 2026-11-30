"""Perks and racial traits. REGISTRY maps the game's perk ID to the class."""
from ..skill import Skill
from .effects import Crushed, Dazed, Dismantled, FromAllSides, Rattled, Steadfast


def weapon_of(skill):
    return getattr(skill, "item", None)


def is_weapon_attack(skill, kind, two_handed=None, blunt=False):
    w = weapon_of(skill)
    if w is None or not getattr(skill, "is_attack", False) or kind not in w.weapon_types:
        return False
    return two_handed is None or w.two_handed == two_handed


class Perk(Skill):
    order = 50


# ------------------------------------------------------------------ general / defensive
class BattleForged(Perk):
    """skills/perks/perk_battle_forged.nut + Reforged hook (ignore Reach Disadvantage per 300 armor, max 2)"""
    id = "perk.battle_forged"

    def on_before_damage_received(self, attacker, skill, hit, p):
        if attacker is self.actor or skill is None or not getattr(skill, "is_attack", False):
            return
        p.dmg_recv_armor *= 1.0 - self.actor.armor_total() * 0.05 * 0.01

    def on_any_skill_used(self, skill, target, p):
        if target is not None and getattr(skill, "is_attack", False):
            p.offensive_reach_ignore += max(0, min(2, int(self.actor.armor_total() // 300)))


class Stalwart(Perk):
    id = "perk.stalwart"            # skills/perks/perk_stalwart.nut

    def on_update(self, p):
        p.immune_knockback = True


class HoldOut(Perk):
    id = "perk.hold_out"            # skills/perks/perk_hold_out.nut (Reforged: also halves bleeding)

    def on_update(self, p):
        p.negative_status_duration += -5


class BatteringRam(Perk):
    id = "perk.battering_ram"       # skills/perks/perk_battering_ram.nut

    def on_update(self, p):
        p.immune_stun = True


class Menacing(Perk):
    id = "perk.rf_menacing"         # Reforged perk_rf_menacing: Threat +10

    def on_update(self, p):
        p.threat += 10


class OrcRacial(Skill):
    id = "racial.rf_orc"            # Reforged rf_orc_racial: injury threshold x1.25

    def on_update(self, p):
        p.threshold_to_receive_injury_mult *= 1.25


# ------------------------------------------------------------------ axe
class Dismantle(Perk):
    """Reforged perk_rf_dismantle: chance = armor damage / armor left to add a Dismantled stack on that part."""
    id = "perk.rf_dismantle"

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if not target.is_alive() or dmg_armor == 0 or not is_weapon_attack(skill, "axe"):
            return
        cur = target.armor(part)
        if cur <= 0 or self.actor.fight.rng.randint(1, 100) <= 100.0 * dmg_armor / cur:
            eff = target.get("effects.rf_dismantled") or target.add_skill(Dismantled())
            eff.count[part] += 1
            self.log(f"      Dismantled ({part}) x{eff.count[part]}: +{20 * eff.count[part]}% armor-ignoring damage")


class AxeMastery(Perk):
    id = "perk.mastery.axe"         # vanilla: IsSpecializedInAxes (Fatigue x0.75 on axe skills)

    def on_update(self, p):
        p.specialized.add("axe")


# ------------------------------------------------------------------ hammer (NWM)
class Rattle(Perk):
    """Reforged perk_rf_rattle + NWM hooks/skills/perks/perk_rf_rattle.nut: Rattled on hammer hits; Steadfast per
    hammer attack that hits (2 when Destroy/Demolish Armor fully breaks a piece)."""
    id = "perk.rf_rattle"
    armor_skills = ("actives.crush_armor", "actives.demolish_armor")

    def __init__(self):
        super().__init__()
        self.hit_this_attack = False
        self.broke_this_attack = False

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if not is_weapon_attack(skill, "hammer"):
            return
        if target.is_alive():
            r = target.add_skill(Rattled())
            self.log(f"      Rattled {r.stacks}/2: {target.name} Reach now {target.reach()}")
        self.hit_this_attack = True
        if is_armor_break(target, part, dmg_armor) and skill.id in self.armor_skills:
            self.broke_this_attack = True

    def on_any_skill_executed(self, skill, target, free):
        if not self.hit_this_attack:
            return
        stacks = 2 if self.broke_this_attack else 1
        self.hit_this_attack = self.broke_this_attack = False
        a = self.actor
        if a.is_alive():
            eff = a.get("effects.nwm_steadfast") or a.add_skill(Steadfast())
            before = eff.stacks
            eff.stacks = min(eff.max_stacks, eff.stacks + stacks)
            if eff.stacks > before:
                self.log(f"      {a.name} gains Steadfast {eff.stacks}/4 (-{5 * eff.stacks}% damage taken)")

    def on_turn_start(self):
        self.hit_this_attack = self.broke_this_attack = False


def is_armor_break(target, part, dmg_armor):  # NWM hammer_helpers isArmorBreak
    it = target.armor_item(part)
    return dmg_armor > 0 and it is not None and it.condition <= 0 and it.condition_max >= 150


class HammerMastery(Perk):
    """vanilla perk_mastery_hammer + Reforged hook + NWM hook: Fatigue x0.75, two-handed stagger window (+1 turn)."""
    id = "perk.mastery.hammer"

    def on_update(self, p):
        p.specialized.add("hammer")

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        # Reforged hook: Destroy / Demolish Armor dents armor of at least 210 max durability (once)
        if not target.is_alive() or skill.id not in ("actives.crush_armor", "actives.demolish_armor"):
            return
        it = target.armor_item(part)
        if it is None or it.condition_max < 210 or target.has("effects.rf_dented_armor"):
            return
        from .effects import DentedArmor
        target.add_skill(DentedArmor())
        self.actor.bump("dents")
        self.log(f"      {target.name}'s armor is Dented: -10% Melee Skill, -20% damage")

    def on_before_any_skill_executed(self, skill, target, free):
        w = weapon_of(skill)
        if getattr(skill, "is_attack", False) and w is not None and "hammer" in w.weapon_types and w.two_handed:
            self.actor.fight.stagger_window = self.actor

    def on_any_skill_executed(self, skill, target, free):
        if self.actor.fight.stagger_window is self.actor:
            self.actor.fight.stagger_window = None


class Ironbreaker(Perk):
    """NWM hooks/skills/perks/perk_rf_deep_impact.nut (replaces Deep Impact). After a full armor break, the next
    eligible hammer skill costs 3 AP less, 50% damage, 50% Fatigue. Once per turn. 2H hammers gain Pummel.
    NWM 0.3.7: every full armor break also deals round(armor damage x 25%) to HP, ignoring armor, on the same body
    part (x the attacker's head multiplier on the head), after the hit is fully resolved (scheduled with the break
    sound). No injury, no fatality; morale check on damage as usual. Additional Fur Padding on body armor stops it."""
    id = "perk.rf_deep_impact"
    eligible = ("actives.hammer", "actives.smite", "actives.batter", "actives.crush_armor",  # Smite/Batter: 0.3.7
                "actives.demolish_armor", "actives.shatter", "actives.rf_pummel", "actives.split_shield")

    def __init__(self):
        super().__init__()
        self.pending = self.discount_ready = self.used_this_turn = False
        self.break_queue = []

    def on_added(self):
        w = self.actor.weapon
        if w is not None and "hammer" in w.weapon_types and w.two_handed and not self.actor.has("actives.rf_pummel"):
            from .actives import Pummel
            self.actor.add_skill(Pummel(item=w))

    def _eligible(self, skill):
        w = weapon_of(skill)
        return skill.id in self.eligible and w is not None and "hammer" in w.weapon_types

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if not is_weapon_attack(skill, "hammer") or not is_armor_break(target, part, dmg_armor):
            return
        self.log(f"      FULL ARMOR BREAK: {target.armor_item(part).name} destroyed")
        self._schedule_break_damage(target, part, dmg_armor)
        if not self.used_this_turn and not self.discount_ready:
            self.pending = True

    def _schedule_break_damage(self, target, part, dmg_armor):  # NWM_scheduleBreakDamage
        from ..const import BODY, HEAD, NWM_IRONBREAKER_BREAK_DAMAGE_PCT, PADDING_UPGRADE_IDS, sq_round
        if not target.is_alive():
            return
        if part == BODY and getattr(target.armor_item(part), "upgrade", None) in PADDING_UPGRADE_IDS:
            return
        dmg = sq_round(dmg_armor * NWM_IRONBREAKER_BREAK_DAMAGE_PCT)
        if dmg > 0:
            body_mult = self.actor.p.head_damage_mult if part == HEAD else 1.0
            self.break_queue.append((target, part, body_mult, dmg))

    def _deal_break_damage(self):  # NWM.Hammer.dealBreakDamage, as vanilla bleeding builds its HitInfo
        from ..combat import Hit, receive_damage
        queue, self.break_queue = self.break_queue, []
        for target, part, body_mult, dmg in queue:
            if not target.is_alive():
                continue
            self.log(f"      The blow drives through the shattered armor ({dmg} x{body_mult:g}, ignores armor):")
            hit = Hit(dmg, 0.0, 1.0, 0, part, body_mult, 1.0, None)
            receive_damage(target, self.actor, self, hit)
            self.actor.bump("ib_break_dmg", hit.dmg_hp)
            self.actor.bump("dmg_hp", hit.dmg_hp)

    def on_any_skill_executed(self, skill, target, free):
        self._deal_break_damage()
        if self.discount_ready and not free and self._eligible(skill):
            self.discount_ready = False
            self.actor.bump("ib_used")
        if self.pending:
            self.pending = False
            if self.actor.is_alive():
                self.discount_ready = self.used_this_turn = True
                self.log("      Ironbreaker ready: next eligible hammer skill costs 3 AP less")

    def on_after_update(self, p):
        if not self.discount_ready:
            return
        for s in self.actor.skills:
            if s.is_active and self._eligible(s):
                s.ap_cost = max(1, s.ap_cost - 3)
                s.fatigue_cost_mult *= 0.5

    def on_any_skill_used(self, skill, target, p):
        if self.discount_ready and self._eligible(skill) and self.actor.fight.active is self.actor:
            p.damage_total_mult *= 0.5
            p._log_tag = " [Ironbreaker -3 AP, 50% dmg]"

    def on_turn_start(self):
        self.pending = False
        self.used_this_turn = self.discount_ready

    def on_turn_end(self):
        self.discount_ready = False


# ------------------------------------------------------------------ hammer, Reforged alone (no NWM) - for comparisons
class RFRattle(Perk):
    """Reforged scripts/skills/perks/perk_rf_rattle.nut alone: hammer hits apply Rattled (-3 Reach, one stack)."""
    id = "perk.rf_rattle"

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if target.is_alive() and is_weapon_attack(skill, "hammer"):
            r = target.add_skill(Rattled(max_stacks=1))
            self.log(f"      Rattled: {target.name} Reach now {target.reach()}")


class RFHammerMastery(Perk):
    """vanilla perk_mastery_hammer + Reforged hook alone: Fatigue x0.75 (Shatter -5 instead of -10 in vanilla
    getHitChanceModifier), two-handed hammers gain Pummel. No extra Stagger turn."""
    id = "perk.mastery.hammer"

    def on_added(self):
        w = self.actor.weapon
        if w is not None and "hammer" in w.weapon_types and w.two_handed and not self.actor.has("actives.rf_pummel"):
            from .actives import Pummel
            self.actor.add_skill(Pummel(item=w))

    def on_update(self, p):
        p.specialized.add("hammer")


class RFDeepImpact(Perk):
    """Reforged perk_rf_deep_impact alone: adds Deep Impact, a converted copy of the hammer's attack of opportunity."""
    id = "perk.rf_deep_impact"

    def on_added(self):
        w = self.actor.weapon
        if w is not None and "hammer" in w.weapon_types and not self.actor.has("actives.rf_deep_impact"):
            aoo = next((s for s in self.actor.skills if s.is_active and s.item is w and s.id == "actives.smite"), None)
            if aoo is None:
                self.actor.missing.append("Deep Impact for this hammer's attack of opportunity")
                return
            from .actives import DeepImpact
            self.actor.add_skill(DeepImpact(item=w))


# ------------------------------------------------------------------ mace (NWM)
def controlled(actor):  # NWM controlled.nut
    return any(actor.has(e) for e in ("effects.stunned", "effects.dazed", "effects.rf_rattled", "effects.net",
                                      "effects.sleeping", "effects.staggered", "effects.rooted", "effects.web",
                                      "effects.disarmed", "effects.distracted"))


def nwm_apply_daze(user, target, why):  # ::NWM.Mace.applyDaze
    if not target.is_alive() or target.p.immune_daze or target.has("effects.dazed"):
        return False
    d = target.add_skill(Dazed(set_turns=1))
    user.bump("dazes")
    user.fight.log(f"      {target.name} is Dazed ({why}) for {d.turns} turn(s): -25% damage, Initiative and max Fatigue")
    return True


class ConcussiveStrikes(Perk):
    """NWM hooks/skills/perks/perk_rf_concussive_strikes.nut: head hits daze. (1H Fatigue refund / AP discount and
    2H stun shockwave not modeled yet: no stuns or 1H mace builds in the engine.)"""
    id = "perk.rf_concussive_strikes"

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if is_weapon_attack(skill, "mace") and part == "Head" and target.is_alive():
            nwm_apply_daze(self.actor, target, "Concussive Strikes head hit")


class MaceMastery(Perk):
    """vanilla perk_mastery_mace + Reforged (adds Bear Down) + NWM hook: two-handed mace hits always daze.
    (1H +10 Melee Defense after stunning not modeled yet.)"""
    id = "perk.mastery.mace"

    def on_added(self):
        if not self.actor.has("perk.rf_bear_down"):
            self.actor.add_skill(BearDown())

    def on_update(self, p):
        p.specialized.add("mace")

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if target.is_alive() and is_weapon_attack(skill, "mace", two_handed=True):
            nwm_apply_daze(self.actor, target, "Mace Mastery")


class BearDown(Perk):
    """Reforged perk_rf_bear_down (NWM: uses the Controlled list): +15% head chance, injury threshold x0.66."""
    id = "perk.rf_bear_down"

    def on_any_skill_used(self, skill, target, p):
        if target is not None and is_weapon_attack(skill, "mace") and controlled(target):
            p.head_hit_chance += 15
            p.threshold_to_inflict_injury_mult *= 0.66


class BoneBreaker(Perk):
    """NWM hooks/skills/perks/perk_rf_bone_breaker.nut: Crushed on every mace hit (2H max 3, 1H max 5);
    2H: +15% armor ignore against controlled targets. (1H Winded not modeled yet.)"""
    id = "perk.rf_bone_breaker"

    def on_any_skill_used(self, skill, target, p):
        if target is not None and is_weapon_attack(skill, "mace", two_handed=True) and controlled(target):
            p.direct_add += 0.15
            p._notes = getattr(p, "_notes", []) + ["Bone Breaker +15% armor ignore"]
            self.actor.bump("bone_breaker_hits_pending")

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if self.actor.stats.pop("bone_breaker_hits_pending", 0):
            self.actor.bump("bone_breaker_hits")
        if not target.is_alive() or not is_weapon_attack(skill, "mace"):
            return
        cap = 3 if weapon_of(skill).two_handed else 5
        eff = target.get("effects.nwm_crushed") or target.add_skill(Crushed())
        if eff.stacks < cap:
            eff.stacks += 1
            self.log(f"      Crushed {eff.stacks}/{cap}: {target.name} -{5 * eff.stacks} Melee Skill and Initiative")

    def on_target_missed(self, skill, target):
        self.actor.stats.pop("bone_breaker_hits_pending", 0)


# ------------------------------------------------------------------ flail (Reforged)
class WhirlingDeath(Perk):
    """Reforged perk_rf_whirling_death: +1 Reach per flail attack this turn; two-handed: +10% head chance per
    point of Reach over the target. (The one-handed extra attack is not modeled yet.)"""
    id = "perk.rf_whirling_death"

    def __init__(self):
        super().__init__()
        self.stacks = 0

    def on_update(self, p):
        p.reach += self.stacks

    def on_any_skill_used(self, skill, target, p):
        if target is not None and is_weapon_attack(skill, "flail") and weapon_of(skill).two_handed:
            diff = p.get_reach() - target.p.get_reach()
            if diff > 0:
                p.head_hit_chance += diff * 10

    def on_any_skill_executed(self, skill, target, free):
        if target is None or not target.is_alive() or not self.actor.is_alive() or not is_weapon_attack(skill, "flail"):
            return
        self.stacks += 1
        self.log(f"      Whirling Death {self.stacks}: {self.actor.name} Reach now {self.actor.reach()}")

    def on_turn_start(self):
        self.stacks = 0


class FlailMastery(Perk):
    id = "perk.mastery.flail"       # vanilla + Reforged hook (adds From All Sides)

    def on_added(self):
        if not self.actor.has("perk.rf_from_all_sides"):
            self.actor.add_skill(FromAllSidesPerk())

    def on_update(self, p):
        p.specialized.add("flail")


class FromAllSidesPerk(Perk):
    """Reforged perk_rf_from_all_sides: each flail hit (once per use) adds 1 stack (2 on the head) on the target."""
    id = "perk.rf_from_all_sides"

    def on_before_target_hit(self, skill, target, hit):
        if not is_weapon_attack(skill, "flail"):
            return
        eff = target.get("effects.rf_from_all_sides") or target.add_skill(FromAllSides())
        eff.stacks += 2 if hit.part == "Head" else 1

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        eff = target.get("effects.rf_from_all_sides")
        if eff and is_weapon_attack(skill, "flail"):
            self.log(f"      From All Sides x{eff.stacks}: {target.name} -{5 * eff.stacks} Melee Defense")


class FlailSpinner(Perk):
    """Reforged perk_rf_flail_spinner: after a (non-free) flail attack, 50% chance to repeat it for free at 50%
    damage."""
    id = "perk.rf_flail_spinner"

    def __init__(self):
        super().__init__()
        self.spinning = None

    def on_any_skill_used(self, skill, target, p):
        if skill is self.spinning:
            p.damage_total_mult *= 0.5
            p._log_tag = " [Flail Spinner, free, 50% dmg]"

    def on_any_skill_executed_fully(self, skill, target, free):
        if skill is self.spinning:
            self.spinning = None
            return
        a = self.actor
        if free or not is_weapon_attack(skill, "flail") or not a.is_alive() or a.fight.active is not a:
            return
        if target is None or not target.is_alive() or a.fight.over:
            return
        r = a.fight.rng.randint(1, 100)
        if r > 50:
            return
        a.bump("spins")
        self.log(f"      Flail Spinner procs ({r} <= 50): free {skill.name} at 50% damage")
        self.spinning = skill
        a.fight.use_skill(a, skill, target, free=True)


# ------------------------------------------------------------------ beasts / generic enemy perks
def is_blunt(skill):
    from .injuries import BLUNT
    return getattr(skill, "injuries", None) is BLUNT


class CripplingStrikes(Perk):
    id = "perk.crippling_strikes"      # skills/perks/perk_crippling_strikes.nut: injury threshold x0.66

    def on_update(self, p):
        p.threshold_to_inflict_injury_mult *= 0.66


class Pathfinder(Perk):
    id = "perk.pathfinder"             # PathfinderMovementAPCost/FatigueCost: flat ground 2 AP, 2 Fatigue

    def on_update(self, p):
        p.movement_fatigue = 2


class Fearsome(Perk):
    """vanilla perk_fearsome + Reforged hook: ThreatOnHit += 20% of Resolve; hits for 1-14 HP also trigger a morale
    check (vanilla onTargetHit; >= 15 HP is the normal on-hit check, which subtracts ThreatOnHit too)."""
    id = "perk.fearsome"

    def on_after_update(self, p):
        p.threat_on_hit += max(0, p.get_bravery() * 0.2)

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        from ..combat import check_morale
        if target.is_alive() and 1 <= dmg_hp < 15:
            check_morale(target, -1, -40 * (1.0 - target.hp / target.hp_max()) - self.actor.p.threat_on_hit,
                         f"Fearsome, lost {dmg_hp} HP")


class RattleAny(Perk):
    """Reforged perk_rf_rattle with RequiredWeaponType = null (unholds): blunt hits apply Rattled (NWM: stacks to 2)."""
    id = "perk.rf_rattle"

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if target.is_alive() and getattr(skill, "is_attack", False) and is_blunt(skill):
            r = target.add_skill(Rattled())
            self.log(f"      Rattled {r.stacks}/2: {target.name} Reach now {target.reach()}")


class DismantleAny(Perk):
    """Reforged perk_rf_dismantle with RequiredDamageType/WeaponType = null (unholds): any attack."""
    id = "perk.rf_dismantle"

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if not target.is_alive() or dmg_armor == 0 or not getattr(skill, "is_attack", False):
            return
        cur = target.armor(part)
        if cur <= 0 or self.actor.fight.rng.randint(1, 100) <= 100.0 * dmg_armor / cur:
            eff = target.get("effects.rf_dismantled") or target.add_skill(Dismantled())
            eff.count[part] += 1
            self.log(f"      Dismantled ({part}) x{eff.count[part]}: +{20 * eff.count[part]}% armor-ignoring damage")


class FormidableApproach(Perk):
    """Reforged perk_rf_formidable_approach: Reach +1; +1 per point of Reach advantage against registered enemies
    (registered by the manager when they become adjacent, unregistered when they hit this character)."""
    id = "perk.rf_formidable_approach"

    def __init__(self):
        super().__init__()
        self.enemies = set()

    def register(self, a):
        me = self.actor
        if not me.p.is_stunned and not me.is_fleeing():
            self.enemies.add(id(a))

    def unregister(self, a):
        self.enemies.discard(id(a))

    def on_update(self, p):
        p.reach += 1

    def on_any_skill_used(self, skill, target, p):
        if getattr(skill, "is_attack", False) and target is not None and id(target) in self.enemies:
            p.bonus_per_reach_advantage += 1

    def on_being_attacked(self, attacker, skill, p):
        if id(attacker) in self.enemies:
            p.bonus_per_reach_advantage += 1


class UnholdRacial(Skill):
    """skills/racial/unhold_racial.nut + Reforged hook: heals 15% of max HP at turn start; armored unholds get +40
    turn order Initiative in rounds 1-2."""
    id = "racial.unhold"

    def __init__(self, armored=False):
        super().__init__()
        self.armored = armored

    def on_turn_start(self):
        a = self.actor
        heal = min(a.hp_max() - a.hp, a.hp_max() * 15 // 100)
        if heal > 0:
            a.hp += heal
            a.bump("healed", heal)
            self.log(f"    {a.name} regenerates {heal} HP -> {a.hp}")

    def on_update(self, p):
        if self.armored and self.actor.fight is not None and self.actor.fight.round <= 2:
            p.initiative_for_turn_order_add += 40


class Dismemberment(Perk):
    """Reforged perk_rf_dismemberment: axe (cutting) hits only roll the heaviest injuries the hit can still cause,
    at the threshold of the lightest one; when the hit injures, the target makes up to 3 morale checks
    (one per 33% of its remaining HP dealt, plus one)."""
    id = "perk.rf_dismemberment"

    def __init__(self):
        super().__init__()
        self.injuries_before = 0

    def _valid(self, skill):
        from .injuries import CUTTING
        return is_weapon_attack(skill, "axe") and getattr(skill, "injuries", None) is CUTTING

    def on_before_target_hit(self, skill, target, hit):
        if not self._valid(skill):
            return
        present = {s.name for s in target.skills if s.id.startswith("injury.")}
        self.injuries_before = len(present)
        if hit.injuries is None:
            return
        table = hit.injuries[1] if hit.part == "Head" else hit.injuries[0]
        pool = sorted([i for i in table if i[0] not in present], key=lambda i: i[1])
        if not pool:
            return
        lowest, highest = table[0][1], pool[-1][1]
        if lowest < highest:
            hit.inj_mult *= lowest / highest
            top = [i for i in pool if i[1] >= highest]
            hit.injuries = (top, top)

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        from ..combat import check_morale
        if not target.is_alive() or target.is_fleeing() or not self._valid(skill):
            return
        now = sum(1 for s in target.skills if s.id.startswith("injury."))
        if now <= self.injuries_before:
            return
        self.actor.bump("dismemberments")
        difficulty = -40 * (1.0 - target.hp / target.hp_max())
        i, count = dmg_hp / target.hp, 0
        while i >= 0:
            check_morale(target, -1, difficulty, "Dismemberment")
            count += 1
            if count == 3:
                break
            i -= 0.33


class ShieldBash(Perk):
    """vanilla perk_shield_bash: Knock Back deals 10-25 (x DamageTotalMult) armor-ignoring damage and 10 Fatigue.
    No effect here: no controller uses Knock Back yet."""
    id = "perk.shield_bash"


class Captain(Perk):
    """vanilla perk_captain: affects allies only. No effect in a duel."""
    id = "perk.captain"


class ShieldExpert(Perk):
    """vanilla perk_shield_expert (IsSpecializedInShields: shield defense x1.25, shield damage taken halved) +
    Reforged hook (no Fatigue from being missed, handled in combat; fatigue-scaled shield defense uses 0.25)."""
    id = "perk.shield_expert"

    def on_update(self, p):
        p.specialized.add("shields")


class Duelist(Perk):
    """Reforged perk_duelist: ignore Reach Disadvantage equal to the shield's Reach ignore; with a duelist-valid
    weapon (its attack of opportunity costs <= 4 AP) and a single-target melee skill: +25% armor ignore with a
    one-handed weapon (+10% more with a shield), +15% two-handed."""
    id = "perk.duelist"

    def on_update(self, p):
        s = self.actor.shield
        if s is not None:
            p.offensive_reach_ignore += s.reach_ignore

    def on_any_skill_used(self, skill, target, p):
        w = weapon_of(skill)
        if w is None or not getattr(skill, "is_attack", False) or getattr(skill, "max_range", 1) != 1:
            return
        aoo = next((s for s in self.actor.skills if s.is_active and s.item is w and s.is_attack), None)
        if aoo is None or aoo.base_ap > 4:
            return
        if w.one_handed or not w.two_handed:
            p.direct_add += 0.25 + (0.1 if self.actor.shield is not None else 0.0)
        else:
            p.direct_add += 0.15


class PatternRecognition(Perk):
    """Reforged perk_rf_pattern_recognition: each attack exchange with an opponent (it attacks me, I attack it,
    hit or miss, once per skill use) adds a stack; vs that opponent +3 Melee Skill and Melee Defense per stack,
    +1 per stack once the bonus reaches 15."""
    id = "perk.rf_pattern_recognition"

    def __init__(self):
        super().__init__()
        self.stacks = {}

    def bonus(self, other):
        b = 0
        for _ in range(self.stacks.get(id(other), 0)):
            b += 1 if b >= 15 else 3
        return b

    def _proc(self, other, skill):
        if self.actor.is_fleeing() or other is None or other.faction == self.actor.faction:
            return
        if skill is None or not getattr(skill, "is_attack", False):
            return
        self.stacks[id(other)] = self.stacks.get(id(other), 0) + 1

    def on_missed(self, attacker, skill):
        self._proc(attacker, skill)

    def on_before_damage_received(self, attacker, skill, hit, p):
        if not getattr(hit, "_pr_done", False):
            hit._pr_done = True
            self._proc(attacker, skill)

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if target.is_alive():
            self._proc(target, skill)

    def on_target_missed(self, skill, target):
        self._proc(target, skill)

    def on_any_skill_used(self, skill, target, p):
        if target is not None and getattr(skill, "is_attack", False):
            p.melee_skill += self.bonus(target)

    def on_being_attacked(self, attacker, skill, p):
        if attacker is not None and getattr(skill, "is_attack", False):
            p.melee_defense += self.bonus(attacker)


class RushOfBattle(Perk):
    """Reforged perk_rf_the_rush_of_battle: a stack (max 5) when attacked (hit or miss) or when attacking, once per
    skill use; +5 Initiative and -5% skill Fatigue cost per stack. Stacks gained since the start of my last turn
    count until the end of my next turn."""
    id = "perk.rf_the_rush_of_battle"

    def __init__(self):
        super().__init__()
        self.new = self.old = 0

    def stacks(self):
        return min(5, self.new + self.old)

    def _add(self):
        self.new = min(5, self.new + 1)

    def on_missed(self, attacker, skill):
        if attacker is not None and getattr(skill, "is_attack", False):
            self._add()

    def on_before_damage_received(self, attacker, skill, hit, p):
        if skill is not None and getattr(skill, "is_attack", False) and attacker is not None \
                and attacker is not self.actor and not getattr(hit, "_rush_done", False):
            hit._rush_done = True
            self._add()

    def on_any_skill_executed(self, skill, target, free):
        if getattr(skill, "is_attack", False):
            self._add()

    def on_update(self, p):
        p.initiative += 5 * self.stacks()

    def on_after_update(self, p):
        st = self.stacks()
        if st:
            for s in self.actor.skills:
                if s.is_active:
                    s.fatigue_cost_mult *= 1.0 - 0.05 * st

    def on_turn_start(self):
        if self.actor.fight.round != 1:
            self.old, self.new = self.new, 0

    def on_turn_end(self):
        self.old = 0


class NoEffectInDuel(Perk):
    """Perks with no effect in a 1-on-1: Battle Fervor (only while Confident, which nothing raises the Knight to in
    a duel), Exude Confidence and Mentor (allies), Rotation (swapping places with allies)."""
    def __init__(self, pid):
        super().__init__()
        self.id = pid


class CleaverMastery(Perk):
    """vanilla perk_mastery_cleaver (IsSpecializedInCleavers) + Reforged hook: cleaver hits dealing at least 6 HP add a
    bleeding stack (once per skill use); adds Bloodlust (kills only: no effect in a duel)."""
    id = "perk.mastery.cleaver"

    def on_update(self, p):
        p.specialized.add("cleaver")

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        if target.is_alive() and dmg_hp >= 6 and is_weapon_attack(skill, "cleaver"):
            from .actives import add_bleed
            add_bleed(target, self.actor)


class Mauler(Perk):
    """Reforged perk_rf_mauler: cleaver hits dealing at least 6 HP add a bleeding stack; on every hit, 33% chance (rolled
    in onBeforeTargetHit) that, if the target already has 3+ bleeding stacks, the hit also inflicts an injury regardless
    of threshold."""
    id = "perk.rf_mauler"

    def __init__(self):
        super().__init__()
        self.pending = None

    def on_before_target_hit(self, skill, target, hit):
        self.pending = None
        if not target.p.affected_by_injuries or self.actor.fight.rng.randint(1, 100) > 33:
            return
        b = target.get("effects.bleeding")
        if b is not None and b.stacks >= 3:
            self.pending = hit

    def on_target_hit(self, skill, target, part, dmg_hp, dmg_armor):
        hit, self.pending = self.pending, None
        if not target.is_alive() or not is_weapon_attack(skill, "cleaver"):
            return
        if dmg_hp >= 6:
            from .actives import add_bleed
            add_bleed(target, self.actor)
        if hit is not None and dmg_hp > 0 and hit.injuries:
            from ..combat import apply_injury
            import copy
            h = copy.copy(hit)
            h.inj_mult = 0.0001
            before = len([s for s in target.skills if s.id.startswith("injury.")])
            apply_injury(target, dmg_hp, h, h.injuries[1] if part == "Head" else h.injuries[0])
            if len([s for s in target.skills if s.id.startswith("injury.")]) > before:
                self.actor.bump("mauler_injuries")


class CalculatedStrikes(Perk):
    """Reforged perk_rf_calculated_strikes: Initiative x0.8; +20% damage against targets that haven't started their
    turn this round (and aren't done)."""
    id = "perk.rf_calculated_strikes"

    def on_update(self, p):
        p.initiative_mult *= 0.8

    def on_any_skill_used(self, skill, target, p):
        if target is not None and not target.turn_started and not target.turn_done:
            p.damage_total_mult *= 1.2
            p._notes = getattr(p, "_notes", []) + ["Calculated Strikes +20%"]


class Skirmisher(Perk):
    """Reforged perk_rf_skirmisher: Fatigue lowers Initiative half as much; + 30% of body and helmet weight as Initiative."""
    id = "perk.rf_skirmisher"

    def on_update(self, p):
        a = self.actor
        w = sum(-a.items[s].stamina_modifier for s in ("body", "head") if a.items[s] is not None)
        p.fatigue_to_initiative_rate *= 0.5
        p.initiative += int(w * 0.3)


class SurvivalInstinct(Perk):
    """Reforged perk_rf_survival_instinct: +2 Melee Defense per attack that misses it (max 5, reset at its turn start),
    +5 per attack that hits it (max 2, for the battle)."""
    id = "perk.rf_survival_instinct"

    def __init__(self):
        super().__init__()
        self.miss = self.hits = 0

    def on_missed(self, attacker, skill):
        if attacker is not None and attacker is not self.actor and getattr(skill, "is_attack", False):
            self.miss = min(5, self.miss + 1)

    def on_before_damage_received(self, attacker, skill, hit, p):
        if attacker is not None and attacker is not self.actor and getattr(skill, "is_attack", False) \
                and not getattr(hit, "_si_done", False):
            hit._si_done = True
            self.hits = min(2, self.hits + 1)

    def on_update(self, p):
        p.melee_defense += 2 * self.miss + 5 * self.hits

    def on_turn_start(self):
        self.miss = 0


class SmallTarget(Perk):
    id = "perk.rf_small_target"        # Reforged perk_rf_small_target: HitChance[Head] += 10

    def on_update(self, p):
        p.head_hit_chance += 10


class CoupDeGrace(Perk):
    """vanilla perk_coup_de_grace ("Executioner") + NWM hook: +20% damage against injured or Controlled targets."""
    id = "perk.coup_de_grace"

    def on_any_skill_used(self, skill, target, p):
        if target is None or not getattr(skill, "is_attack", False):
            return
        if any(s.id.startswith("injury.") for s in target.skills) or controlled(target):
            p.damage_total_mult *= 1.2


REGISTRY_ANY_WEAPON = {"perk.rf_rattle": RattleAny, "perk.rf_dismantle": DismantleAny}

REGISTRY_REFORGED_ONLY = {"perk.rf_rattle": RFRattle, "perk.mastery.hammer": RFHammerMastery,
                          "perk.rf_deep_impact": RFDeepImpact}

REGISTRY = {c.id: c for c in (BattleForged, Stalwart, HoldOut, BatteringRam, Menacing, Dismantle, AxeMastery, Rattle,
                              HammerMastery, Ironbreaker, ConcussiveStrikes, MaceMastery, BearDown, BoneBreaker,
                              WhirlingDeath, FlailMastery, FromAllSidesPerk, FlailSpinner, CripplingStrikes, Pathfinder,
                              Fearsome, FormidableApproach, Dismemberment, ShieldBash, Captain, ShieldExpert,
                              Duelist, PatternRecognition, RushOfBattle, CleaverMastery, Mauler,
                              CalculatedStrikes, Skirmisher, SurvivalInstinct, SmallTarget, CoupDeGrace)}
for _pid in ("perk.rf_battle_fervor", "perk.rf_exude_confidence", "perk.rf_mentor", "perk.rotation",
             "perk.killing_frenzy", "perk.rf_bloodlust"):
    REGISTRY[_pid] = (lambda pid: (lambda: NoEffectInDuel(pid)))(_pid)
