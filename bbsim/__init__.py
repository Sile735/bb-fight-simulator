"""bbsim: Battle Brothers duel simulator mirroring vanilla + MSU + Modular Vanilla + Reforged + NWM.

    from bbsim import duel
    f = duel("2h_hammer", "orc_warrior", "heavy_axe", seed=1, log=True)
    print("\\n".join(f.lines))
"""
from .entities import BROTHERS, BUILDS, ENEMIES, make_brother, make_enemy
from .fight import Fight
from .versions import VERSION_TAG, VERSIONS, version_line

DISTANCE = 6


def duel(build, enemy, variant, seed, brother="hedge_knight_l11", log=False, distance=DISTANCE, no_morale=False):
    bro = make_brother(brother, build)
    foe = make_enemy(enemy, variant, spawn_seed=seed * 7919 + 17)
    bro.x, foe.x = 0, distance
    f = Fight([bro, foe], seed, log=log)
    f.log(f"{bro.name} ({BUILDS[build]['label']}, {bro.weapon.name}) vs {foe.name} [{variant}: "
          f"{foe.weapon.name if foe.weapon else 'unarmed'}, {foe.armor_total():.0f} armor]. Distance {distance}, flat ground.")
    f.log(f"Rules: {version_line()}")
    if bro.missing or foe.missing:
        f.log(f"NOT MODELED: brother {bro.missing or '-'}; {foe.name} {foe.missing or '-'}")
    f.bro, f.foe = bro, foe
    if no_morale:                                     # what-if (run.py --always-hit): both sides ignore morale
        bro.ignore_morale = foe.ignore_morale = True
    f.track.append(dict(hit=0, turn=0, round=0, foe_hp=foe.hp, foe_head=round(foe.armor("Head"), 2),
                        foe_body=round(foe.armor("Body"), 2)))
    return f.run()
