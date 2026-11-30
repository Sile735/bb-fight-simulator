"""Run a grid of duels (builds x enemies) and save the results.

Examples
  python run.py --builds 2h_hammer,2h_mace,2h_flail --enemies orc_warrior:heavy_axe --runs 1000 --notebook
  python run.py --builds 2h_mace --enemies orc_warrior:heavy_axe --log-seed 7        (print one fight in full)
  python run.py --list

Output (results/):  <battle>.fights.csv   one row per fight
                    <battle>.rounds.csv   state at the end of every round (long format)
                    <battle>.hits.csv     every landed brother hit
                    <battle>.track.csv    enemy HP/armor after every landed brother attack (with its turn)
--always-hit: what-if where every attack of both sides connects and nobody checks morale (fights go to a kill);
  the battle name gets "_alwayshit" and --notebook writes the simpler hits/turns-to-kill notebook.
<battle> = <brother>__<builds>_vs_<enemies>__<version tag>, e.g.
  hedge_knight_l11__2h_hammer-2h_mace-2h_flail_vs_orc_warrior-heavy_axe__bb1.5.2.3_rf0.9.3_nwm0.3.7
--notebook also writes notebooks/<battle>.ipynb (charts with 95% CI) and runs it.
"""
import argparse
import csv
import os
import sys
import time

import bbsim
from bbsim import BROTHERS, BUILDS, ENEMIES, VERSION_TAG, VERSIONS, duel

ROOT = os.path.dirname(os.path.abspath(__file__))
EVENTS = ["breaks", "staggers", "dazes", "ib_used", "spins", "recovers", "bone_breaker_hits", "head_hits",
          "free_attacks"]


def parse_enemies(s):
    out = []
    for e in s.split(","):
        key, _, variant = e.partition(":")
        if key not in ENEMIES:
            sys.exit(f"Unknown enemy '{key}'. Known: {', '.join(ENEMIES)}")
        variant = variant or next(iter(ENEMIES[key]["loadouts"]))
        if variant not in ENEMIES[key]["loadouts"]:
            sys.exit(f"Unknown variant '{variant}' for {key}. Known: {', '.join(ENEMIES[key]['loadouts'])}")
        out.append((key, variant))
    return out


def battle_name(brother, builds, enemies, always_hit=False):
    mode = "_alwayshit" if always_hit else ""
    return f"{brother}__{'-'.join(builds)}_vs_{'-'.join(f'{k}-{v}' for k, v in enemies)}{mode}__{VERSION_TAG}"


def outcome(f):
    if f.winner == "player":
        return "kill" if not f.foe.is_alive() else "rout"
    if f.winner == "enemy":
        return "loss" if not f.bro.is_alive() else "fled"
    return "draw"


def simulate(brother, builds, enemies, runs, seed0, allow_incomplete=False, always_hit=False):
    fights, rounds, hits, track = [], [], [], []
    for key, variant in enemies:
        status = ENEMIES[key].get("status", {}).get(variant, "unverified")
        if status != "verified" and not allow_incomplete:
            sys.exit(f"{key}:{variant} is not verified ({status}). Use --allow-incomplete to run it anyway.")
        for build in builds:
            for i in range(runs):
                s = seed0 + i
                f = duel(build, key, variant, s, brother=brother, no_morale=always_hit)
                b, o = f.bro, f.foe
                row = dict(version=VERSION_TAG, brother=brother, build=build, build_label=BUILDS[build]["label"],
                           enemy=key, variant=variant, enemy_label=ENEMIES[key]["label"], seed=s,
                           outcome=outcome(f), won=int(f.winner == "player"), rounds=f.round,
                           bro_hp=max(0, b.hp), bro_hp_max=b.hp_max(), foe_hp=max(0, o.hp), foe_hp_max=o.hp_max(),
                           bro_armor_start=f.history[0]["bro_armor"], bro_armor=b.armor_total(),
                           foe_armor_start=f.history[0]["foe_armor"], foe_armor=o.armor_total(),
                           foe_weapon=o.weapon.name if o.weapon else "", bro_turns=b.stats.get("turns", 0),
                           bro_attacks=b.stats.get("attacks", 0), bro_hits=b.stats.get("hits", 0),
                           bro_dmg_hp=b.stats.get("dmg_hp", 0), bro_dmg_armor=round(b.stats.get("dmg_armor", 0), 2),
                           foe_attacks=o.stats.get("attacks", 0), foe_hits=o.stats.get("hits", 0),
                           foe_dmg_hp=o.stats.get("dmg_hp", 0), foe_dmg_armor=round(o.stats.get("dmg_armor", 0), 2),
                           bro_ib_break_dmg=b.stats.get("ib_break_dmg", 0),
                           bro_morale_drops=b.stats.get("morale_drops", 0),
                           foe_morale_drops=o.stats.get("morale_drops", 0),
                           bro_injuries=len(b.stats.get("injuries", [])), foe_injuries=len(o.stats.get("injuries", [])),
                           not_modeled=";".join(sorted(set(b.missing + o.missing))))
                for ev in EVENTS:
                    row["ev_" + ev] = b.stats.get(ev, 0)
                fights.append(row)
                for h in f.history:
                    rounds.append(dict(build=build, enemy=key, variant=variant, seed=s, outcome=row["outcome"], **h))
                for n, (dhp, darm, part, free) in enumerate(b.stats.get("hit_log", [])):
                    hits.append(dict(build=build, enemy=key, variant=variant, seed=s, n=n + 1, dmg_hp=dhp,
                                     dmg_armor=round(darm, 2), part=part, free=int(free)))
                for t in f.track:
                    track.append(dict(build=build, enemy=key, variant=variant, seed=s, outcome=row["outcome"], **t))
    return fights, rounds, hits, track


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brother", default="hedge_knight_l11")
    ap.add_argument("--builds", default="2h_hammer")
    ap.add_argument("--enemies", default="orc_warrior:heavy_axe", help="key:variant,key:variant")
    ap.add_argument("--runs", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--log-seed", type=int, help="print one fully logged fight (first build and enemy) and exit")
    ap.add_argument("--notebook", action="store_true", help="also write and execute notebooks/<battle>.ipynb")
    ap.add_argument("--allow-incomplete", action="store_true")
    ap.add_argument("--always-hit", action="store_true", help="what-if: every attack hits, no morale (see above)")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        print("Brothers:", ", ".join(BROTHERS))
        for k, v in BUILDS.items():
            print(f"Build {k}: {v['label']} - {v['notes']}")
        for k, v in ENEMIES.items():
            for var in v["loadouts"]:
                print(f"Enemy {k}:{var}  [{v.get('status', {}).get(var, 'unverified')}]")
        return
    builds = a.builds.split(",")
    for b in builds:
        if b not in BUILDS:
            sys.exit(f"Unknown build '{b}'. Known: {', '.join(BUILDS)}")
    enemies = parse_enemies(a.enemies)
    if a.always_hit:
        bbsim.const.ALWAYS_HIT = True
    if a.log_seed is not None:
        f = duel(builds[0], enemies[0][0], enemies[0][1], a.log_seed, brother=a.brother, log=True,
                 no_morale=a.always_hit)
        print("\n".join(f.lines))
        return
    t = time.time()
    fights, rounds, hits, track = simulate(a.brother, builds, enemies, a.runs, a.seed, a.allow_incomplete,
                                           a.always_hit)
    name = battle_name(a.brother, builds, enemies, a.always_hit)
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    base = os.path.join(ROOT, "results", name)
    write_csv(base + ".fights.csv", fights)
    write_csv(base + ".rounds.csv", rounds)
    write_csv(base + ".hits.csv", hits)
    write_csv(base + ".track.csv", track)
    print(f"{len(fights)} fights in {time.time() - t:.1f}s -> results/{name}.*.csv")
    for b in builds:
        for k, v in enemies:
            rows = [r for r in fights if r["build"] == b and r["enemy"] == k and r["variant"] == v]
            w = sum(r["won"] for r in rows)
            print(f"  {b:>10} vs {k}:{v}: win {100 * w / len(rows):.1f}%")
    nm = sorted({r["not_modeled"] for r in fights if r["not_modeled"]})
    if nm:
        print("NOT MODELED in some fights:", " | ".join(nm))
    if a.notebook:
        if a.always_hit:
            from tools.make_hits_notebook import make_hits_notebook as make_notebook
        else:
            from tools.make_notebook import make_notebook
        path = make_notebook(name, execute=True)
        print("notebook:", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
