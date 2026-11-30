"""Status effects."""
from ..skill import Effect


class Staggered(Effect):
    """skills/effects/staggered_effect.nut (+ NWM hooks/skills/effects/staggered_effect.nut: Hammer Mastery window)"""
    id = "effects.staggered"
    name = "Staggered"
    show_status = True

    def _duration(self):
        a = self.actor
        turns = max(1, 2 + a.p.negative_status_duration)
        w = a.fight.stagger_window
        if w is not None and w is not a:               # NWM: +1 turn inside a two-handed hammer attack
            turns += 1
        return turns

    def on_added(self):
        self.turns = self._duration()
        self.actor.fight.push_back(self.actor)         # TurnSequenceBar.pushEntityBack

    def on_refresh(self):
        self.turns = self._duration()
        self.actor.fight.push_back(self.actor)

    def on_update(self, p):
        p.initiative_mult *= 0.5

    def on_turn_end(self):
        self.turns -= 1
        if self.turns <= 0:
            self.log(f"    ({self.actor.name}'s Staggered wears off)")
            self.remove()


class Dazed(Effect):
    """skills/effects/dazed_effect.nut (+ Reforged setTurns). Cudgel adds it (refresh: 2 + NSED turns);
    NWM ::NWM.Mace.applyDaze adds it only if absent, with setTurns(1)."""
    id = "effects.dazed"
    name = "Dazed"
    show_status = True

    def __init__(self, set_turns=None):
        super().__init__()
        self.set_turns = set_turns

    def on_added(self):
        nsed = self.actor.p.negative_status_duration
        self.turns = max(1, (self.set_turns if self.set_turns is not None else 2) + nsed)

    def on_refresh(self):
        self.turns = max(1, 2 + self.actor.p.negative_status_duration)

    def on_update(self, p):
        if not p.immune_daze:
            p.damage_total_mult *= 0.75
            p.initiative_mult *= 0.75
            p.stamina_mult *= 0.75

    def on_turn_end(self):
        self.turns -= 1
        if self.turns <= 0:
            self.log(f"    ({self.actor.name}'s Dazed wears off)")
            self.remove()


class Rattled(Effect):
    """Reforged rf_rattled_effect (-3 Reach, removed at the end of its owner's turn) + NWM stacks (max 2)."""
    id = "effects.rf_rattled"
    name = "Rattled"
    show_status = True
    max_stacks = 2

    def __init__(self, max_stacks=2):
        super().__init__()
        self.stacks = 1
        self.max_stacks = max_stacks      # Reforged alone: 1 (no onRefresh stacking)

    def status(self):
        return f"Rattled {self.stacks}"

    def on_refresh(self):
        self.stacks = min(self.max_stacks, self.stacks + 1)

    def on_update(self, p):
        p.reach += -3 * self.stacks

    def on_turn_end(self):
        self.log(f"    ({self.actor.name}'s Rattled wears off)")
        self.remove()


class DeepImpactEffect(Effect):
    """Reforged rf_deep_impact_effect: lower Damage and Melee Skill/Defense multipliers (min x0.5), until the end of
    its owner's turn."""
    id = "effects.rf_deep_impact"
    name = "Deep Impact"
    show_status = True

    def __init__(self):
        super().__init__()
        self.damage_mult = 1.0
        self.skill_mult = 1.0

    def set_mults(self, d, s):
        self.damage_mult = min(self.damage_mult, max(0.5, d))
        self.skill_mult = min(self.skill_mult, max(0.5, s))

    def status(self):
        return f"DeepImpact x{self.damage_mult:.2f}"

    def on_update(self, p):
        p.damage_total_mult *= self.damage_mult
        p.melee_skill_mult *= self.skill_mult
        p.melee_defense_mult *= self.skill_mult

    def on_turn_end(self):
        self.remove()


class Steadfast(Effect):
    """NWM scripts/skills/effects/nwm_steadfast_effect.nut: -5% damage taken per stack (max 4), until next turn."""
    id = "effects.nwm_steadfast"
    name = "Steadfast"
    per_stack, max_stacks = 0.05, 4

    def __init__(self):
        super().__init__()
        self.stacks = 0

    def on_update(self, p):
        p.dmg_recv_total *= 1.0 - self.per_stack * self.stacks

    def on_turn_start(self):
        self.remove()


class Crushed(Effect):
    """NWM nwm_crushed_effect: -5 Melee Skill, -5 Initiative per stack, whole battle."""
    id = "effects.nwm_crushed"
    name = "Crushed"
    show_status = True

    def __init__(self):
        super().__init__()
        self.stacks = 0

    def status(self):
        return f"Crushed {self.stacks}"

    def on_update(self, p):
        p.melee_skill -= 5 * self.stacks
        p.initiative -= 5 * self.stacks


class FromAllSides(Effect):
    """Reforged rf_from_all_sides_effect: -5 Melee/Ranged Defense per stack (2 on head hits), until its owner's turn."""
    id = "effects.rf_from_all_sides"
    name = "From All Sides"
    show_status = True

    def __init__(self):
        super().__init__()
        self.stacks = 0

    def status(self):
        return f"FromAllSides {self.stacks}"

    def on_update(self, p):
        p.melee_defense -= 5 * self.stacks

    def on_turn_start(self):
        self.remove()


class Dismantled(Effect):
    """Reforged rf_dismantled_effect: +20% armor-ignoring damage taken per hit count on that body part."""
    id = "effects.rf_dismantled"
    name = "Dismantled"
    show_status = True

    def __init__(self):
        super().__init__()
        self.count = {"Head": 0, "Body": 0}

    def status(self):
        return f"Dismantled H{self.count['Head']}/B{self.count['Body']}"

    def on_before_damage_received(self, attacker, skill, hit, p):
        if skill is None or not getattr(skill, "is_attack", False) or attacker is self.actor:
            return
        p.dmg_recv_direct *= 1.0 + self.count[hit.part] * 0.2


class ShieldwallEffect(Effect):
    """skills/effects/shieldwall_effect.nut: adds the shield's Melee Defense again (Reforged: no fatigue penalty)."""
    id = "effects.shieldwall"
    name = "Shieldwall"
    show_status = True

    def on_update(self, p):
        s = self.actor.shield
        if s is not None and s.condition > 0:
            mult = 1.25 if "shields" in p.specialized else 1.0
            p.melee_defense += int(s.melee_defense * mult)

    def on_turn_start(self):
        self.remove()


class Stunned(Effect):
    """skills/effects/stunned_effect.nut: IsStunned (turn lost), TurnsLeft 1 unless setTurns, counted down at the end
    of its owner's turns. Removes Shieldwall/Spearwall/Riposte on being added; immune targets drop it."""
    id = "effects.stunned"
    name = "Stunned"
    show_status = True

    def __init__(self, turns=None):
        super().__init__()
        self.set_turns = turns

    def on_added(self):
        a = self.actor
        if a.p.immune_stun:
            self.remove()
            return
        self.turns = 1 if self.set_turns is None else max(1, self.set_turns + a.p.negative_status_duration)
        for e in ("effects.shieldwall", "effects.spearwall", "effects.riposte"):
            a.remove_by_id(e)

    def on_update(self, p):
        if self.turns != 0 and not p.immune_stun:
            p.is_stunned = True

    def on_turn_end(self):
        self.turns -= 1
        if self.turns <= 0:
            self.log(f"    ({self.actor.name} is no longer stunned)")
            self.remove()



class DentedArmor(Effect):
    """Reforged rf_dented_armor_effect (applied by Hammer Mastery's Destroy/Demolish Armor on armor >= 210):
    -10% Melee Skill, -20% damage until removed with Adjust Dented Armor (7 AP, 30 Fatigue - the brother's
    tactics never use it)."""
    id = "effects.rf_dented_armor"
    name = "Dented Armor"
    show_status = True

    def on_update(self, p):
        p.melee_skill_mult *= 0.9
        p.damage_total_mult *= 0.8



class Bleeding(Effect):
    """skills/effects/bleeding_effect.nut + Reforged hook: one effect with stacks (each new bleed adds a stack, no
    expiry). At the end of its owner's turns: stacks x RF_BleedingEffectMult HP, armor-ignoring, in chunks of at most 10.
    Initiative and Resolve x (1 - min(0.5, 2 * stacks / current HP)). The 3rd stack gained within one of the owner's
    turn windows triggers a morale check."""
    id = "effects.bleeding"
    name = "Bleeding"
    show_status = True

    def __init__(self):
        super().__init__()
        self.stacks = 1
        self.stacks_this_turn = 1

    def status(self):
        return f"Bleeding {self.stacks}"

    def mult(self):
        a = self.actor
        debuff = min(0.5, 2 * self.stacks / max(1, a.hp)) * self.bleed_mult()
        return max(0.0, 1.0 - debuff)

    def bleed_mult(self):
        return getattr(self.actor.base, "rf_bleeding_mult", 1.0)

    def on_refresh(self):
        from ..combat import check_morale
        self.stacks += 1
        self.stacks_this_turn += 1
        a = self.actor
        if self.stacks_this_turn == max(1, int(3 / self.bleed_mult())):
            check_morale(a, -1, -40 * (1.0 - a.hp / a.hp_max()), "bleeding stacks")

    def on_update(self, p):
        m = self.mult()
        p.initiative_mult *= m
        p.bravery_mult *= m

    def on_turn_start(self):
        self.stacks_this_turn = 0

    def on_turn_end(self):
        a = self.actor
        dmg = int(self.stacks * self.bleed_mult())
        chunks = []
        while dmg > 10:
            chunks.append(10)
            dmg -= 10
        chunks.append(dmg)
        total = 0
        for d in chunks:
            if a.hp <= 0 or d <= 0:
                continue
            d = max(0, round(d * a.p.dmg_recv_total))
            a.hp -= d
            total += d
        if total:
            self.log(f"    {a.name} bleeds {total} HP ({self.stacks} stacks) -> {max(0, a.hp)}")
            if a.hp <= 0:
                self.log(f"      {a.name} bleeds to death")
