"""Fight loop: rounds, turn order, turn start/end, skill use (MSU events), movement on a line, results.

Positions are integers on a line (a duel on flat ground). The fight is written for N actors so group fights on a
hex grid can replace `distance`/`adjacent`/movement later without touching the combat rules.
"""
import math
import random

from .const import FLEEING, MOVE_AP, MOVE_FAT, MORALE_NAMES


class Fight:
    def __init__(self, actors, seed, log=False, max_rounds=40):
        self.actors = actors
        self.rng = random.Random(seed)
        self.seed = seed
        self.lines = [] if log else None
        self.max_rounds = max_rounds
        self.stagger_window = None        # NWM Hammer Mastery: actor using a 2H hammer attack right now
        self.active = None
        self.queue = []
        self.round = 0
        self.winner = None
        self.history = []
        self.track = []                   # after every landed brother attack: (hits, turns, round, foe hp, armor...)
        for a in actors:
            a.fight = self

    # ------------------------------------------------------------- helpers
    def log(self, s):
        if self.lines is not None:
            self.lines.append(s)

    def distance(self, a, b):
        return abs(a.x - b.x)

    def adjacent(self, a):
        return [o for o in self.actors if o is not a and o.is_alive() and self.distance(a, o) == 1]

    def enemies(self, a):
        return [o for o in self.actors if o.faction != a.faction and o.is_alive() and not o.is_fleeing()]

    def push_back(self, a):  # TurnSequenceBar.pushEntityBack: only matters if `a` still has to act this round
        if a in self.queue:
            self.queue.remove(a)
            self.queue.append(a)

    @property
    def over(self):
        sides = {a.faction for a in self.actors if a.is_alive() and not a.is_fleeing()}
        return len(sides) < 2

    # ------------------------------------------------------------- actions
    def use_skill(self, actor, skill, target, free=False):
        """skill.use with MSU events: onBeforeAnySkillExecuted -> onUse -> onAnySkillExecuted -> ...Fully"""
        if not free:
            actor.ap -= skill.ap_cost
            actor.change_fatigue(skill.fatigue_cost())
        actor.acted_this_turn = True
        actor.emit("on_before_any_skill_executed", skill, target, free)
        hits_before = actor.stats.get("hits", 0)
        ok = skill.on_use(target, free)
        actor.emit("on_any_skill_executed", skill, target, free)   # Ironbreaker's break damage lands here
        foe = getattr(self, "foe", None)
        if actor is getattr(self, "bro", None) and foe is not None and actor.stats.get("hits", 0) > hits_before:
            self.track.append(dict(hit=actor.stats["hits"], turn=actor.stats.get("turns", 0), round=self.round,
                                   foe_hp=max(0, foe.hp), foe_head=round(foe.armor("Head"), 2),
                                   foe_body=round(foe.armor("Body"), 2)))
        if skill.is_attack:
            self.log(f"      -> {actor.name}: AP {actor.ap}  Fat {actor.fatigue}/{actor.fatigue_max()}")
        actor.emit("on_any_skill_executed_fully", skill, target, free)
        return ok

    def set_position(self, a, x):
        """Any movement (voluntary, knock back, teleport): skill_container.onMovementStarted / onMovementFinished."""
        a.emit("on_movement_started")
        a.x = x
        a.emit("on_movement_finished")

    def free_tile(self, x):
        return all(o.x != x for o in self.actors if o.is_alive())

    def knock_back(self, target, pusher, skill_name):
        """Knock back one tile away from the pusher (sweep/knock_back findTileToKnockBackTo on open flat ground:
        the tile behind is free, no fall damage). Removes Shieldwall/Spearwall/Riposte."""
        p = target.p
        if p.immune_knockback:
            return False
        step = 1 if target.x >= pusher.x else -1
        if not self.free_tile(target.x + step):
            return False
        for e in ("effects.shieldwall", "effects.spearwall", "effects.riposte"):
            target.remove_by_id(e)
        self.set_position(target, target.x + step)
        self.log(f"      {skill_name}: {target.name} is knocked back, distance now {self.distance(target, pusher)}")
        return True

    def move_towards(self, a, b, stop_at=1):
        tiles = 0
        dist = self.distance(a, b)
        p = a.p
        ap_cost = MOVE_AP + p.movement_ap_add
        fat_cost = p.movement_fatigue
        while dist - tiles > stop_at and a.ap >= ap_cost and a.fatigue + fat_cost <= a.fatigue_max():
            a.ap -= ap_cost
            a.change_fatigue(fat_cost)
            tiles += 1
        if tiles:
            self.set_position(a, a.x + (tiles if b.x > a.x else -tiles))
            a.acted_this_turn = True
            self.log(f"    {a.name} moves {tiles} tile(s), distance now {self.distance(a, b)}   AP {a.ap}  "
                     f"Fat {a.fatigue}/{a.fatigue_max()}")

    # ------------------------------------------------------------- turns
    def turn_start(self, a):  # actor.onTurnStart
        p = a.p
        a.fatigue = max(0, min(a.fatigue_max(p) - 15, max(0, a.fatigue - max(0, p.fatigue_recovery))))
        a.acted_this_turn = False
        a.turn_started = True
        a.bump("turns")
        a.emit("on_turn_start")

    def turn_end(self, a):  # actor.onTurnEnd
        a.turn_started = False
        a.turn_done = True
        a.emit("on_turn_end")
        a.ap = 0

    def snapshot(self):
        row = {"round": self.round}
        for i, a in enumerate(self.actors):
            k = "bro" if i == 0 else "foe" if i == 1 else f"a{i}"
            row.update({f"{k}_hp": max(0, a.hp), f"{k}_armor": a.armor_total(), f"{k}_fat": a.fatigue,
                        f"{k}_morale": a.morale})
        self.history.append(row)

    def run(self):
        self.snapshot()
        for a in self.actors:
            self.log(f"  {a.name}: {a.status()}  Init {a.initiative()}  MD {a.p.get_melee_defense()}  Reach {a.reach()}")
        for rnd in range(1, self.max_rounds + 1):
            self.round = rnd
            for a in self.actors:
                a.turn_done = False
                if a.is_alive():
                    a.ap = a.ap_max()
                    a.emit("on_round_start")
            alive = [a for a in self.actors if a.is_alive() and not a.is_fleeing()]
            order = sorted(alive, key=lambda a: (a.turn_order_initiative(), self.rng.random()), reverse=True)
            self.log(f"\n=== Round {rnd}: order " + ", ".join(f"{a.name} ({a.initiative()})" for a in order))
            self.queue = list(order)
            while self.queue:
                a = self.queue.pop(0)
                if not a.is_alive() or a.is_fleeing():
                    continue
                self.active = a
                self.turn_start(a)
                self.log(f"  -- {a.name}'s turn: {a.status()}")
                if a.is_alive() and a.p.is_stunned:
                    a.ap = 0
                    self.log(f"    {a.name} is stunned and loses the turn")
                elif a.is_alive():
                    a.controller.take_turn(a, self)
                if self.over:
                    break
                self.turn_end(a)
                self.active = None
                if self.over:
                    break
            self.active = None
            self.snapshot()
            if self.over:
                break
        standing = [a for a in self.actors if a.is_alive() and not a.is_fleeing()]
        sides = {a.faction for a in standing}
        self.winner = sides.pop() if len(sides) == 1 else None
        for a in self.actors:
            if a.is_fleeing() and a.is_alive():
                self.log(f"  {a.name} FLEES")
        self.log(f"\nRESULT: {self.winner or 'no winner'} after {self.round} round(s).")
        for a in self.actors:
            inj = [s.name for s in a.skills if s.id.startswith("injury.")]
            self.log(f"  {a.name}: {a.status()}  injuries: {', '.join(inj) or 'none'}")
        return self
