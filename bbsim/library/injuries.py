"""Temporary injuries: tables from config/character_injuries.nut, effects from skills/injury/*.nut (fresh, in combat)."""
from ..skill import Effect

BLUNT_BODY = [("Fractured Hand", .25), ("Fractured Ribs", .25), ("Crushed Finger", .25), ("Fractured Elbow", .25),
              ("Sprained Ankle", .25), ("Bruised Leg", .25), ("Dislocated Shoulder", .5), ("Broken Arm", .5),
              ("Smashed Hand", .5), ("Broken Ribs", .5), ("Broken Leg", .5)]
BLUNT_HEAD = [("Broken Nose", .25), ("Severe Concussion", .5), ("Crushed Windpipe", .5), ("Fractured Skull", .6)]
CUT_BODY = [("Deep Abdominal Cut", .25), ("Cut Leg Muscles", .25), ("Cut Arm Sinew", .25), ("Cut Arm", .25),
            ("Cut Artery", .25), ("Exposed Ribs", .25), ("Split Shoulder", .5), ("Cut Achilles Tendon", .5),
            ("Split Hand", .5), ("Deep Chest Cut", .5)]
CUT_HEAD = [("Ripped Ear", .25), ("Split Nose", .25), ("Pierced Cheek", .25), ("Grazed Neck", .25),
            ("Deep Face Cut", .5), ("Cut Throat", .5)]
BLUNT = (BLUNT_BODY, BLUNT_HEAD)
CUTTING = (CUT_BODY, CUT_HEAD)

FX = {
    "Fractured Hand": dict(ms=.8), "Fractured Ribs": dict(stam=.7), "Crushed Finger": dict(ms=.95),
    "Fractured Elbow": dict(md=.75), "Sprained Ankle": dict(move=1, ini=.8), "Bruised Leg": dict(move=1, ini=.8),
    "Dislocated Shoulder": dict(ap=-3), "Broken Arm": dict(ms=.5, dmg=.5), "Smashed Hand": dict(ms=.6),
    "Broken Ribs": dict(stam=.6), "Broken Leg": dict(move=2, ini=.6), "Broken Nose": dict(rec=-5),
    "Severe Concussion": dict(ini=.5, ms=.5, md=.5), "Crushed Windpipe": dict(rec=-10, stam=.5),
    "Fractured Skull": dict(ini=.5, ms=.5, md=.5), "Deep Abdominal Cut": dict(hp=.75, stam=.75),
    "Cut Leg Muscles": dict(md=.6, ini=.6), "Cut Arm Sinew": dict(dmg=.6), "Cut Arm": dict(ms=.85),
    "Cut Artery": dict(bleed=3), "Exposed Ribs": dict(hp=.65), "Split Shoulder": dict(dmg=.5),
    "Cut Achilles Tendon": dict(move=2, ini=.7), "Split Hand": dict(ms=.5),
    "Deep Chest Cut": dict(hp=.65, stam=.65, ms=.65), "Ripped Ear": dict(ini=.85), "Split Nose": dict(rec=-5),
    "Pierced Cheek": dict(rec=-3), "Grazed Neck": dict(hp=.85),
    "Deep Face Cut": dict(ms=.75, md=.75), "Cut Throat": dict(bleed=3),
}


class Injury(Effect):
    stacking = False

    def __init__(self, name):
        super().__init__()
        self.name = name
        self.id = "injury." + name
        self.fx = FX[name]

    def on_added(self):
        a = self.actor
        a.fatigue = min(a.fatigue, a.fatigue_max())
        a.ap = min(a.ap, a.ap_max())

    def on_update(self, p):
        if not p.affected_by_injuries or not p.affected_by_fresh_injuries:
            return
        fx = self.fx
        p.melee_skill_mult *= fx.get("ms", 1.0)
        p.melee_defense_mult *= fx.get("md", 1.0)
        p.stamina_mult *= fx.get("stam", 1.0)
        p.initiative_mult *= fx.get("ini", 1.0)
        p.hitpoints_mult *= fx.get("hp", 1.0)
        p.damage_total_mult *= fx.get("dmg", 1.0)
        p.action_points += fx.get("ap", 0)
        p.fatigue_recovery += fx.get("rec", 0)
        p.movement_ap_add += fx.get("move", 0)

    def on_turn_end(self):
        b = self.fx.get("bleed")
        if b:   # cut_artery / cut_throat applyDamage: 3 HP, ignores armor
            a = self.actor
            a.hp -= b
            self.log(f"    {a.name} bleeds ({self.name}): -{b} HP -> {a.hp}")
