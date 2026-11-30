"""Actor: base properties, items, skill container, and the derived values of entity/tactical/actor.nut."""
import math

from .const import FLEEING, MORALE_NAMES, STEADY, sq_round, BODY, HEAD
from .props import Props


class Actor:
    def __init__(self, name, faction, base: Props, race="human"):
        self.name = name
        self.faction = faction            # "player" / "enemy"
        self.base = base
        self.race = race
        self.items = {"mainhand": None, "offhand": None, "body": None, "head": None}
        self.skills = []
        self.hp = base.hitpoints
        self.fatigue = 0
        self.ap = base.action_points
        self.morale = STEADY
        self.x = 0
        self.fight = None
        self.controller = None
        self.acted_this_turn = False
        self.turn_started = False         # actor.isTurnStarted
        self.turn_done = False            # actor.isTurnDone (this round)
        self.stats = {}
        self.missing = []                 # skills/perks the engine does not implement yet (for the roadmap)
        self.natural_armor = {HEAD: 0.0, BODY: 0.0}   # BaseProperties.Armor (e.g. Frost Unhold 90/90)
        self._fm_cache = None
        self._spec_cache = set()

    # ------------------------------------------------------------- items & skills
    def equip(self, slot, item):
        item.actor = self
        self.items[slot] = item

    @property
    def weapon(self):
        return self.items["mainhand"]

    @property
    def shield(self):
        s = self.items["offhand"]
        return s if s is not None and s.__class__.__name__ == "Shield" else None

    def sorted_skills(self):
        return sorted(self.skills, key=lambda s: s.order)

    def has(self, sid):
        return any(s.id == sid for s in self.skills)

    def get(self, sid):
        for s in self.skills:
            if s.id == sid:
                return s
        return None

    def add_skill(self, skill):
        """skill_container.add: a non-stacking skill already present gets on_refresh instead."""
        old = self.get(skill.id) if skill.id else None
        if old is not None and not skill.stacking:
            old.on_refresh()
            return old
        hp_max_before = self.hp_max() if self.fight else None
        skill.actor = self
        self.skills.append(skill)
        skill.on_added()
        self._keep_hp_pct(hp_max_before)
        return skill

    def remove_skill(self, skill):
        if skill in self.skills:
            hp_max_before = self.hp_max() if self.fight else None
            self.skills.remove(skill)
            skill.on_removed()
            self._keep_hp_pct(hp_max_before)

    def remove_by_id(self, sid):
        s = self.get(sid)
        if s:
            self.remove_skill(s)

    def _keep_hp_pct(self, hp_max_before):
        """skill_container.update keeps the hitpoints percentage when max HP changes (actor.setHitpointsPct)."""
        if hp_max_before:
            new = self.hp_max()
            if new != hp_max_before:
                self.hp = sq_round(new * min(1.0, self.hp / max(1.0, hp_max_before)))

    def emit(self, event, *args):
        for s in self.sorted_skills():
            if s.actor is self:           # skip skills removed during this event
                getattr(s, event)(*args)

    # ------------------------------------------------------------- properties (skill_container.update)
    def _build(self, fm):
        self._fm_cache = fm
        p = self.base.clone()
        p.armor[HEAD] += self.natural_armor[HEAD]
        p.armor[BODY] += self.natural_armor[BODY]
        for slot in ("mainhand", "offhand", "body", "head"):
            it = self.items[slot]
            if it is not None:
                it.on_update_properties(p)
        skills = self.sorted_skills()
        for s in skills:
            s.on_update(p)
        for s in skills:
            if s.is_active:
                s.reset_costs()
        for s in skills:
            s.on_after_update(p)
        return p

    @property
    def p(self):
        """Current properties. The shield's defense depends on Fatigue %, which depends on max Fatigue: two passes
        when max Fatigue changed (the game reads the previous update's value, which is current by attack time)."""
        p = self._build(self._fm_cache)
        fm = math.floor(p.stamina * p.stamina_mult)
        if fm != self._fm_cache:
            p = self._build(fm)
        self._spec_cache = p.specialized
        return p

    def base_specialized(self):
        return self._spec_cache

    def props_for_use(self, skill, target):      # skill_container.buildPropertiesForUse
        p = self.p
        for s in self.sorted_skills():
            s.on_any_skill_used(skill, target, p)
        return p

    def props_for_defense(self, attacker, skill):  # skill_container.buildPropertiesForDefense
        p = self.p
        for s in self.sorted_skills():
            s.on_being_attacked(attacker, skill, p)
        return p

    def props_for_being_hit(self, attacker, skill, hit):   # buildPropertiesForBeingHit + items.onBeforeDamageReceived
        p = self.p
        for s in self.sorted_skills():
            s.on_before_damage_received(attacker, skill, hit, p)
        return p

    # ------------------------------------------------------------- derived values (actor.nut)
    def hp_max(self, p=None):
        p = p or self.p
        return math.floor(p.hitpoints * p.hitpoints_mult)

    def fatigue_max(self, p=None):
        p = p or self.p
        return math.floor(p.stamina * p.stamina_mult)

    def fatigue_pct(self):
        fm = self._fm_cache if self._fm_cache is not None else self.base.stamina
        return min(1.0, self.fatigue / max(1.0, fm))

    def ap_max(self, p=None):
        p = p or self.p
        return p.action_points

    def initiative(self, p=None):  # actor.getInitiative
        p = p or self.p
        return sq_round(p.initiative * p.initiative_mult - self.fatigue * p.fatigue_to_initiative_rate
                        - max(0, self.base.stamina - p.stamina))

    def turn_order_initiative(self):  # actor.getTurnOrderInitiative (no Wait in this engine)
        p = self.p
        return math.floor(self.initiative(p) + p.initiative_for_turn_order_add)

    def reach(self, p=None):
        p = p or self.p
        return max(0, p.get_reach())

    def armor(self, part):
        it = self.items["head" if part == HEAD else "body"]
        return self.natural_armor[part] + (it.condition if it is not None else 0.0)

    def take_armor_damage(self, part, dmg):
        """actor.onDamageReceived: natural armor (BaseProperties.Armor) absorbs first, the overflow goes to the item."""
        nat = self.natural_armor[part]
        overflow = dmg - nat
        self.natural_armor[part] = max(0.0, nat - dmg)
        it = self.armor_item(part)
        if overflow > 0 and it is not None:
            it.take_damage(overflow)

    def armor_item(self, part):
        return self.items["head" if part == HEAD else "body"]

    def armor_total(self):
        return self.armor(HEAD) + self.armor(BODY)

    def defense(self, attacker, skill, pdef):  # actor.getDefense (melee; no surround in 1v1)
        d = pdef.get_melee_defense()
        if not skill.shield_relevant and self.shield is not None and self.shield.condition > 0:
            d -= self.shield.get_melee_defense() * (1.25 if "shields" in pdef.specialized else 1.0)
        return d

    def is_alive(self):
        return self.hp > 0

    def is_fleeing(self):
        return self.morale == FLEEING

    def change_fatigue(self, amount):
        self.fatigue = min(self.fatigue_max(), sq_round(self.fatigue + amount))

    def bump(self, key, n=1):
        self.stats[key] = self.stats.get(key, 0) + n

    def status(self):
        fx = [s.status() for s in self.sorted_skills() if getattr(s, "show_status", False)]
        return (f"HP {self.hp}/{self.hp_max()}  Armor H{self.armor(HEAD):.0f}/B{self.armor(BODY):.0f}  AP {self.ap}  "
                f"Fat {self.fatigue}/{self.fatigue_max()}  {MORALE_NAMES[self.morale]}"
                f"{'  [' + ', '.join(fx) + ']' if fx else ''}")
