"""Controllers: who does what on their turn.

PriorityController: walk to the nearest enemy, then use the first rule whose skill is usable, repeatedly.
A rule is (skill_id, condition) where condition(actor, target, skill) -> bool, or None.
`recover_for`: use Recover as the first action when that skill can't be afforded on Fatigue.

Enemy controllers are SIMPLIFICATIONS of the game's AI agents (ai/tactical/agents/*): each enemy template states
which skills its controller uses and which it ignores.
"""


class PriorityController:
    def __init__(self, rules, recover_for=None, idle_rules=()):
        self.rules = rules
        self.recover_for = recover_for
        self.idle_rules = idle_rules      # tried when no main rule applies (or still not adjacent after moving)

    def target_of(self, a, fight):
        enemies = fight.enemies(a)
        return min(enemies, key=lambda e: fight.distance(a, e)) if enemies else None

    def take_turn(self, a, fight):
        t = self.target_of(a, fight)
        if t is None:
            return
        if fight.distance(a, t) > 1:
            fight.move_towards(a, t)
        if fight.distance(a, t) > 1:
            self._idle(a, t, fight)
            return
        if self.recover_for and not a.acted_this_turn:
            main = a.get(self.recover_for)
            rec = a.get("actives.recover")
            if main and rec and a.fatigue + main.fatigue_cost() > a.fatigue_max() and rec.can_use_on(None):
                fight.use_skill(a, rec, None)
                return
        while not fight.over and a.is_alive() and t.is_alive() and not t.is_fleeing():
            for sid, cond in self.rules:
                s = a.get(sid)
                if s is None:
                    continue
                tgt = t if s.is_attack or s.max_range > 0 else None
                if s.can_use_on(tgt) and (cond is None or cond(a, t, s)):
                    fight.use_skill(a, s, tgt)
                    break
            else:
                self._idle(a, t, fight)
                return

    def _idle(self, a, t, fight):
        for sid, cond in self.idle_rules:
            s = a.get(sid)
            if s is not None and not fight.over and s.can_use_on(t) and (cond is None or cond(a, t, s)):
                fight.use_skill(a, s, t)


def ironbreaker_ready(a, t, s):
    ib = a.get("perk.rf_deep_impact")
    return ib is not None and ib.discount_ready


class UnholdController:
    """SIMPLIFICATION of ai/tactical/agents/unhold_agent.nut (engage melee, charge, swing). Charges when it can
    (Unstoppable Charge: not in an enemy's Zone of Control, target 2-4 tiles away), otherwise walks in, then Sweeps
    while it has the AP; after a Sweep knocks the target back it walks back in. Fling Back and Line Breaker are not
    used."""

    def take_turn(self, a, fight):
        enemies = fight.enemies(a)
        if not enemies:
            return
        t = min(enemies, key=lambda e: fight.distance(a, e))
        for _ in range(10):
            if fight.over or not a.is_alive() or not t.is_alive() or t.is_fleeing():
                return
            if fight.distance(a, t) > 1:
                charge = a.get("actives.unstoppable_charge")
                if charge is not None and charge.can_use_on(t):
                    fight.use_skill(a, charge, t)
                    continue
                before = a.ap
                fight.move_towards(a, t)
                if fight.distance(a, t) > 1 or a.ap == before:
                    return
                continue
            sweep = a.get("actives.sweep")
            if sweep is not None and sweep.can_use_on(t):
                fight.use_skill(a, sweep, t)
                continue
            return


def destroy_armor_worth_it(a, t, s):
    """ai_attack_crush_armor.getBestTarget gates: skip targets with body armor <= 40, or whose armor (weighted by the
    head / body hit chance) is at most the expected armor damage of the hit."""
    if t.armor("Body") <= 40:
        return False
    p = a.props_for_use(s, t)
    head = p.head_hit_chance / 100.0
    armor = t.armor("Body") * (1 - head) + t.armor("Head") * head
    bf = (1.0 - t.armor_total() * 0.0005) if t.has("perk.battle_forged") else 1.0
    expected = (p.damage_min + p.damage_max) / 2.0 * p.damage_armor_mult * p.damage_total_mult * bf
    return armor > expected


def decapitate_worth_it(a, t, s):
    """ai_attack_decapitate.getBestTarget gates (Decapitate scores 150 vs 130 for a normal attack): target at <= 80% HP,
    more HP than an average regular hit, and not both body and head armor >= 100."""
    p = a.p
    avg = (p.damage_min + p.damage_max) / 2.0 * p.damage_regular_mult * p.damage_total_mult
    return (t.hp / float(t.hp_max()) <= 0.8 and t.hp > avg
            and not (t.armor("Body") >= 100 and t.armor("Head") >= 100))
