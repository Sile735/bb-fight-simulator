"""Writes (and optionally executes) notebooks/<battle>.ipynb for results/<battle>.*.csv produced by run.py."""
import os
import sys

import nbformat as nbf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def make_notebook(name, execute=True):
    import pandas as pd
    from bbsim import BROTHERS, BUILDS, ENEMIES, version_line
    df = pd.read_csv(os.path.join(ROOT, "results", name + ".fights.csv"))
    brother = df.brother.iloc[0]
    builds = list(dict.fromkeys(df.build))
    pairs = list(dict.fromkeys(zip(df.enemy, df.variant)))
    runs = int(df.groupby(["build", "enemy", "variant"]).size().min())
    title = (f"{BROTHERS[brother]['label']}: {', '.join(BUILDS[b]['label'] for b in builds)} vs "
             f"{', '.join(ENEMIES[k]['label'] + ' (' + v + ')' for k, v in pairs)}")
    nb = nbf.v4.new_notebook()
    C = []
    md = lambda s: C.append(nbf.v4.new_markdown_cell(s))
    code = lambda s: C.append(nbf.v4.new_code_cell(s))

    build_rows = "\n".join(f"| **{BUILDS[b]['label']}** | `{BUILDS[b]['weapon']}` | "
                           f"{', '.join(p.split('.')[-1] for p in BUILDS[b]['perks'])} | {BUILDS[b]['notes']} |"
                           for b in builds)
    enemy_rows = "\n".join(f"| **{ENEMIES[k]['label']}** `{k}:{v}` | {ENEMIES[k].get('status', {}).get(v, 'unverified')} | "
                           f"{ENEMIES[k].get('tactics', '')} |" for k, v in pairs)
    nm = sorted({x for x in df.not_modeled.dropna() if x})
    md(f"""# {title}

**Rules:** {version_line()}
**Data:** `results/{name}.*.csv` ({runs} fights per build and enemy, seeds {df.seed.min()}-{df.seed.max()}).
Regenerate the data with `python run.py --builds {','.join(builds)} --enemies {','.join(f'{k}:{v}' for k, v in pairs)} --runs {runs} --notebook`.
Replay any fight with `python run.py --builds <build> --enemies <enemy:variant> --log-seed <seed>`.

| Build | Weapon | Perks | Tactics |
|---|---|---|---|
{build_rows}

| Enemy | Status | Tactics (simplified AI) |
|---|---|---|
{enemy_rows}

{"**Not modeled in some fights:** " + "; ".join(nm) if nm else "Every skill and perk present in these fights is modeled."}

**Error bars:** all error bars and bands are **95% confidence intervals**. Proportions use the **Wilson score
interval**. Averages use **mean ± 1.96 · SD/√n**.

**Outcomes:**
- **kill**: the enemy dies.
- **rout**: the enemy flees on morale.
- **loss**: the brother dies.
- **fled**: the brother flees.

A fight ends when one side dies or flees.""")

    code(f"""import math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

NAME = "{name}"
F = pd.read_csv(f"../results/{{NAME}}.fights.csv")
R = pd.read_csv(f"../results/{{NAME}}.rounds.csv")
H = pd.read_csv(f"../results/{{NAME}}.hits.csv")
BUILDS = {builds!r}
LABEL = {{{', '.join(f'{b!r}: {BUILDS[b]["label"]!r}' for b in builds)}}}
ENEMIES = {pairs!r}
ELABEL = {{{', '.join(f'({k!r}, {v!r}): {(ENEMIES[k]["label"] + " (" + v + ")")!r}' for k, v in pairs)}}}
# Reference palette (dataviz skill), fixed by build so a build keeps its color in every notebook
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SLOT = {{{', '.join(f'{b!r}: {BUILDS[b].get("color_slot", i)}' for i, b in enumerate(BUILDS))}}}
COL = {{b: SLOTS[SLOT[b] % len(SLOTS)] for b in BUILDS}}
TEXT, TEXT2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
plt.rcParams.update({{
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "axes.edgecolor": GRID,
    "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2, "text.color": TEXT,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "font.size": 10, "legend.frameon": False, "figure.dpi": 110,
}})
EB = dict(ecolor=TEXT, elinewidth=1.2, capsize=3.5, capthick=1.2)

def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, c - h, c + h

def mean_ci(xs, z=1.96):
    xs = np.asarray(xs, dtype=float)
    if len(xs) == 0: return float("nan"), 0.0
    if len(xs) == 1: return xs[0], 0.0
    return xs.mean(), z * xs.std(ddof=1) / math.sqrt(len(xs))

def sel(df, b, e):
    return df[(df.build == b) & (df.enemy == e[0]) & (df.variant == e[1])]

def bars(ax, vals, fmt="{{:.1f}}", pct=False):
    top = max([(m + h) for m, h in vals if not np.isnan(m)] or [1]) or 1
    for j, (b, (m, h)) in enumerate(zip(BUILDS, vals)):
        if np.isnan(m):
            ax.text(j, top * 0.05, "no data", ha="center", fontsize=9, color=TEXT2)
            continue
        ax.bar(j, m, width=0.62, color=COL[b], yerr=h, error_kw=EB)
        ax.text(j, m + h + top * 0.03, fmt.format(m), ha="center", fontsize=9)
    ax.set_xticks(range(len(BUILDS)), [LABEL[b] for b in BUILDS]); ax.grid(axis="x", visible=False)
    ax.set_ylim(0, 105 if pct else top * 1.18)""")

    md("## Summary (95% CI)")
    code("""rows = []
for e in ENEMIES:
    for b in BUILDS:
        d = sel(F, b, e); n = len(d); k = d[d.outcome == "kill"]
        def f(m, h, dd=1): return f"{m:.{dd}f} ± {h:.{dd}f}"
        p, lo, hi = wilson(d.won.sum(), n); pk, lk, hk = wilson(len(k), n)
        rows.append({"enemy": ELABEL[e], "build": LABEL[b], "fights": n,
                     "win %": f"{100*p:.1f} [{100*lo:.1f}-{100*hi:.1f}]", "kill %": f"{100*pk:.1f} [{100*lk:.1f}-{100*hk:.1f}]",
                     "rounds to kill": f(*mean_ci(k.rounds), 2), "hits to kill": f(*mean_ci(k.bro_hits), 2),
                     "brother HP lost": f(*mean_ci(d.bro_hp_max - d.bro_hp))})
pd.DataFrame(rows)""")

    if len(pairs) > 1:
        md("## Win rate matrix\nBrother win rate per build and enemy. The cell text gives the 95% Wilson interval.")
        code("""M = np.array([[sel(F, b, e).won.mean() * 100 for e in ENEMIES] for b in BUILDS])
fig, ax = plt.subplots(figsize=(1.6 + 1.5 * len(ENEMIES), 1.2 + 0.6 * len(BUILDS)))
im = ax.imshow(M, cmap="Blues", vmin=0, vmax=100, aspect="auto")
for i, b in enumerate(BUILDS):
    for j, e in enumerate(ENEMIES):
        d = sel(F, b, e); p, lo, hi = wilson(d.won.sum(), len(d))
        ax.text(j, i, f"{100*p:.0f}%\\n[{100*lo:.0f}-{100*hi:.0f}]", ha="center", va="center", fontsize=8.5,
                color="white" if p > 0.6 else TEXT)
ax.set_xticks(range(len(ENEMIES)), [ELABEL[e] for e in ENEMIES], rotation=30, ha="right")
ax.set_yticks(range(len(BUILDS)), [LABEL[b] for b in BUILDS]); ax.grid(False)
ax.set_title("Brother win rate (95% CI)"); plt.colorbar(im, ax=ax, label="%")
plt.tight_layout(); plt.show()""")

    for e in pairs:
        el = f"{ENEMIES[e[0]]['label']} ({e[1]})"
        code(f"E = {e!r}   # charts below: {el}")
        md(f"## {el}: how the fight ends\nShare of fights per outcome, with 95% Wilson intervals.")
        code("""cats = ["kill", "rout", "loss", "fled", "draw"]
cats = [c for c in cats if (F[(F.enemy == E[0]) & (F.variant == E[1])].outcome == c).any()] or ["kill"]
fig, ax = plt.subplots(figsize=(9, 1.2 + 1.0 * len(cats)))
h = 0.8 / len(BUILDS)
for j, b in enumerate(BUILDS):
    d = sel(F, b, E)
    for i, c in enumerate(cats):
        p, lo, hi = wilson((d.outcome == c).sum(), len(d))
        y = (len(cats) - 1 - i) + (len(BUILDS) / 2 - 0.5 - j) * h
        ax.barh(y, 100 * p, height=h * 0.88, color=COL[b], xerr=[[100 * (p - lo)], [100 * (hi - p)]], error_kw=EB,
                label=LABEL[b] if i == 0 else None)
        ax.text(100 * hi + 1.2, y, f"{100*p:.1f}%  [{100*lo:.1f}-{100*hi:.1f}]", va="center", fontsize=8.5)
names = {"kill": "Enemy killed", "rout": "Enemy flees (morale)", "loss": "Brother killed", "fled": "Brother flees", "draw": "No winner"}
ax.set_yticks(range(len(cats)), [names[c] for c in cats][::-1]); ax.set_xlim(0, 112)
ax.set_xlabel("% of fights"); ax.grid(axis="y", visible=False); ax.legend(loc="lower right")
ax.set_title("How the fight ends (95% CI)"); plt.tight_layout(); plt.show()""")

        md("### Who finishes the enemy faster\nShare of fights where the enemy is out by the end of each round, with 95% Wilson bands. A curve further left is faster.")
        code("""maxr = int(F[(F.enemy == E[0]) & (F.variant == E[1])].rounds.max())
xs = np.arange(1, maxr + 1)
fig, axes = plt.subplots(1, 3, figsize=(14, 4), sharey=True)
for ax, (title, cond) in zip(axes, [("Enemy killed by round", lambda d: d.outcome == "kill"),
                                     ("Enemy killed or routed by round", lambda d: d.won == 1),
                                     ("Brother killed or fled by round", lambda d: d.outcome.isin(["loss", "fled"]))]):
    for b in BUILDS:
        d = sel(F, b, E)
        ps = np.array([wilson(int((cond(d) & (d.rounds <= x)).sum()), len(d)) for x in xs])
        ax.fill_between(xs, 100 * ps[:, 1], 100 * ps[:, 2], color=COL[b], alpha=0.2, linewidth=0)
        ax.plot(xs, 100 * ps[:, 0], color=COL[b], lw=2, marker="o", ms=5, mec=SURFACE, mew=1.2, label=LABEL[b])
    ax.axhline(50, color=TEXT2, lw=0.8, ls=":")
    hi_r = min(maxr, 25)
    ax.set_xticks(xs[:hi_r][::max(1, hi_r // 12)]); ax.set_xlim(1, hi_r); ax.set_ylim(0, 102); ax.set_xlabel("End of round"); ax.set_title(title, fontsize=11)
axes[0].set_ylabel("% of fights"); axes[1].legend(loc="lower right"); plt.tight_layout(); plt.show()""")

        md("""### Kill speed (fights that end in a kill)
Mean with 95% CI.
- **Hits**: landed blows, including free extra attacks.
- **Paid attacks**: attacks that cost AP, misses included.
- **Turns**: the brother's own turns, including the walk-in.""")
        code("""fig, axes = plt.subplots(1, 4, figsize=(12.5, 3.5))
for ax, (title, col) in zip(axes, [("Hits to kill", None), ("Paid attacks to kill", "paid"),
                                    ("Brother turns to kill", "bro_turns"), ("Rounds to kill", "rounds")]):
    vals = []
    for b in BUILDS:
        k = sel(F, b, E); k = k[k.outcome == "kill"]
        x = k.bro_hits if col is None else (k.bro_attacks - k.ev_free_attacks) if col == "paid" else k[col]
        vals.append(mean_ci(x))
    bars(ax, vals, "{:.2f}"); ax.set_title(title, fontsize=11)
plt.tight_layout(); plt.show()""")

        md("### Damage per hit\nMean HP and armor damage per landed blow, with 95% CI. The dashed line is the mean over paid hits only, so free half-damage extra attacks are left out.")
        code("""fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
for ax, (title, col) in zip(axes, [("HP damage per hit", "dmg_hp"), ("Armor damage per hit", "dmg_armor")]):
    vals = [mean_ci(sel(H, b, E)[col]) for b in BUILDS]
    bars(ax, vals)
    for j, b in enumerate(BUILDS):
        hp = sel(H, b, E); hp = hp[hp.free == 0][col].mean()
        ax.plot([j - 0.31, j + 0.31], [hp, hp], color=TEXT2, lw=1.2, ls="--")
    ax.set_title(title)
plt.tight_layout(); plt.show()""")

        md("""### Hitpoints round by round, by outcome
Mean HP at the end of each round as % of max HP, with a 95% CI band. A fight's final state is carried forward after
it ends.
- **Enemy panels:** one per outcome that occurs in at least 10 fights. Where the enemy is killed, its line reaches
  0. Where it routs, the line levels off at the HP it fled with. Where the brother loses, the line shows how far he
  got.
- **Last panel:** the brother, over all fights.""")
        code("""def by_round(df, col, scale, maxr):
    out = []
    for _, g in df.groupby("seed"):
        v = (g.sort_values("round")[col].to_numpy() / scale)[:maxr + 1]
        out.append(np.concatenate([v, np.full(maxr + 1 - len(v), v[-1])]))
    return 100 * np.array(out) if out else np.zeros((0, maxr + 1))

OC_NAMES = {"kill": "fights ending in its death", "rout": "fights where it flees", "loss": "fights the brother dies", "fled": "fights the brother flees", "draw": "fights with no winner (round cap)"}

def round_panels(col_foe, col_bro, foe_scale, bro_scale, ylabel):
    maxr = min(int(R[(R.enemy == E[0]) & (R.variant == E[1])]["round"].max()), 20)
    x = np.arange(maxr + 1)
    rr = R[(R.enemy == E[0]) & (R.variant == E[1])]
    present = [o for o in OC_NAMES if (rr[rr["round"] == 0].outcome == o).sum() >= 10]
    specs = [(f"Enemy, {OC_NAMES[o]}", col_foe, foe_scale, o) for o in present] +             [("Brother, all fights", col_bro, bro_scale, None)]
    fig, axes = plt.subplots(1, len(specs), figsize=(4.4 * len(specs), 4), sharey=True, squeeze=False)
    axes = axes[0]
    for ax, (title, col, scale, oc) in zip(axes, specs):
        for k, b in enumerate(BUILDS):
            d = sel(R, b, E)
            if oc: d = d[d.outcome == oc]
            if d.empty: continue
            m = by_round(d, col, scale, maxr)
            mean = m.mean(0); ci = 1.96 * m.std(0, ddof=1) / math.sqrt(len(m)) if len(m) > 1 else 0 * mean
            ax.fill_between(x, mean - ci, mean + ci, color=COL[b], alpha=0.25, linewidth=0)
            ax.errorbar(x + (k - 1) * 0.07, mean, yerr=ci, color=COL[b], lw=2, marker="o", ms=5, mec=SURFACE, mew=1.2,
                        elinewidth=1.4, capsize=3, label=f"{LABEL[b]} (n={len(m)})")
        ax.set_title(title, fontsize=11); ax.set_xticks(x[::max(1, len(x) // 10)]); ax.set_ylim(-2, 103); ax.set_xlabel("End of round (0 = start)")
        ax.legend(loc="best", fontsize=8.5)
    axes[0].set_ylabel(ylabel); plt.tight_layout(); plt.show()

hpmax_foe = sel(F, BUILDS[0], E).foe_hp_max.max(); hpmax_bro = sel(F, BUILDS[0], E).bro_hp_max.max()
round_panels("foe_hp", "bro_hp", hpmax_foe, hpmax_bro, "% of max HP")""")

        md("### Armor round by round, by outcome\nHead + body armor left as % of the starting total.")
        code("""round_panels("foe_armor", "bro_armor", sel(F, BUILDS[0], E).foe_armor_start.max(), sel(F, BUILDS[0], E).bro_armor_start.max(), "% of starting armor")""")

        md("### Hit rates\nShare of attacks that land, with 95% Wilson intervals. The right panel is the brother's head-hit share.")
        code("""fig, axes = plt.subplots(1, 3, figsize=(12, 3.5))
for ax, (title, k_, n_) in zip(axes, [("Brother hit rate", "bro_hits", "bro_attacks"), ("Enemy hit rate", "foe_hits", "foe_attacks"),
                                       ("Brother head hits (% of hits)", "ev_head_hits", "bro_hits")]):
    vals = []
    for b in BUILDS:
        d = sel(F, b, E); p, lo, hi = wilson(d[k_].sum(), d[n_].sum()); vals.append((100 * p, 100 * (hi - p)))
    bars(ax, vals, "{:.1f}%", pct=True); ax.set_title(title, fontsize=11)
plt.tight_layout(); plt.show()""")

        md("### Damage the brother takes\nMean HP and armor lost per fight, over all fights, with 95% CI.")
        code("""fig, axes = plt.subplots(1, 2, figsize=(11, 3.5))
for ax, (title, f) in zip(axes, [("HP lost per fight", lambda d: d.bro_hp_max - d.bro_hp),
                                  ("Armor lost per fight", lambda d: d.bro_armor_start - d.bro_armor)]):
    bars(ax, [mean_ci(f(sel(F, b, E))) for b in BUILDS], "{:.1f}"); ax.set_title(title)
plt.tight_layout(); plt.show()""")

        md("### Perk and morale events per fight\nMean per fight with 95% CI. Events that never happen are left out.")
        code("""names = {"ev_breaks": "Full armor breaks", "ev_staggers": "Staggers", "ev_dazes": "Dazes", "ev_ib_used": "Ironbreaker discounts",
         "ev_spins": "Flail Spinner repeats", "ev_bone_breaker_hits": "Bone Breaker boosted hits", "ev_recovers": "Recover used",
         "foe_morale_drops": "Enemy morale drops", "bro_morale_drops": "Brother morale drops",
         "foe_injuries": "Enemy injuries", "bro_injuries": "Brother injuries"}
fig, axes = plt.subplots(1, len(BUILDS), figsize=(4.2 * len(BUILDS), 3.6), squeeze=False)
for ax, b in zip(axes[0], BUILDS):
    d = sel(F, b, E)
    cols = [c for c in names if d[c].sum() > 0]
    st = [mean_ci(d[c]) for c in cols]; y = np.arange(len(cols))[::-1]
    ax.barh(y, [m for m, _ in st], height=0.55, color=COL[b], xerr=[h for _, h in st], error_kw=EB)
    for yi, (m, h) in zip(y, st): ax.text(m + h + 0.05, yi, f"{m:.2f}", va="center", fontsize=9)
    ax.set_yticks(y, [names[c] for c in cols]); ax.set_title(LABEL[b]); ax.grid(axis="y", visible=False)
plt.tight_layout(); plt.show()""")

        md("### How stable the win rate is\nRunning win rate as fights are added. The dashed lines are the 95% Wilson bounds.")
        code("""fig, ax = plt.subplots(figsize=(9, 3.6))
lo_all = 100
for b in BUILDS:
    w = sel(F, b, E).sort_values("seed").won.to_numpy(); n = np.arange(1, len(w) + 1); c = np.cumsum(w)
    wl = np.array([wilson(int(k), int(t)) for k, t in zip(c, n)])
    start = min(30, len(w) - 1)
    for col_ in (1, 2): ax.plot(n[start:], 100 * wl[start:, col_], color=COL[b], lw=1, ls="--", alpha=0.8)
    ax.plot(n[start:], 100 * wl[start:, 0], color=COL[b], lw=2,
            label=f"{LABEL[b]}: {100*wl[-1,0]:.1f}% [{100*wl[-1,1]:.1f}-{100*wl[-1,2]:.1f}]")
    lo_all = min(lo_all, 100 * wl[start:, 1].min())
ax.set_xscale("log"); ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
ax.xaxis.set_minor_formatter(plt.NullFormatter()); ax.set_ylim(max(0, lo_all - 2), 100.5)
ax.set_xlabel("Number of fights (log scale)"); ax.set_ylabel("Brother win rate (%)"); ax.legend(loc="lower right")
ax.set_title("Win rate converges"); plt.tight_layout(); plt.show()""")

    nb["cells"] = C
    nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    os.makedirs(os.path.join(ROOT, "notebooks"), exist_ok=True)
    path = os.path.join(ROOT, "notebooks", name + ".ipynb")
    nbf.write(nb, path)
    if execute:
        from nbclient import NotebookClient
        nb = nbf.read(path, as_version=4)
        NotebookClient(nb, timeout=1800, kernel_name="python3",
                       resources={"metadata": {"path": os.path.join(ROOT, "notebooks")}}).execute()
        nbf.write(nb, path)
    return path


if __name__ == "__main__":
    make_notebook(sys.argv[1], execute="--no-exec" not in sys.argv)
