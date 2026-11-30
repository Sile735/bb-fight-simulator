"""Writes (and optionally executes) the simpler notebook for an --always-hit battle: hits and turns to kill, and the
enemy's HP / armor progression hit by hit and turn by turn. Reads results/<battle>.fights.csv and .track.csv."""
import os
import sys

import nbformat as nbf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def make_hits_notebook(name, execute=True):
    import pandas as pd
    from bbsim import BROTHERS, BUILDS, ENEMIES, version_line
    df = pd.read_csv(os.path.join(ROOT, "results", name + ".fights.csv"))
    brother = df.brother.iloc[0]
    builds = list(dict.fromkeys(df.build))
    pairs = list(dict.fromkeys(zip(df.enemy, df.variant)))
    runs = int(df.groupby(["build", "enemy", "variant"]).size().min())
    title = (f"Hits and turns to kill (every attack hits): {BROTHERS[brother]['label']}, "
             f"{', '.join(BUILDS[b]['label'] for b in builds)} vs "
             f"{', '.join(ENEMIES[k]['label'] + ' (' + v + ')' for k, v in pairs)}")
    nb = nbf.v4.new_notebook()
    C = []
    md = lambda s: C.append(nbf.v4.new_markdown_cell(s))
    code = lambda s: C.append(nbf.v4.new_code_cell(s))

    build_rows = "\n".join(f"| **{BUILDS[b]['label']}** | `{BUILDS[b]['weapon']}` | "
                           f"{', '.join(p.split('.')[-1] for p in BUILDS[b]['perks'])} | {BUILDS[b]['notes']} |"
                           for b in builds)
    md(f"""# {title}

**What-if, not a game rule.** Every attack of **both sides** connects: hit chance is 100%, and anything that depends on a miss never triggers.
**Morale is off for both sides**, so every fight goes on until someone dies.
Everything else stays on, including:
- damage rolls and head hits
- Stagger, Daze, Rattle, injuries and armor breaks
- Ironbreaker's break damage and its discounted follow-up
- the enemy fighting back

**Rules:** {version_line()}
**Data:** `results/{name}.*.csv` ({runs} fights per build). Regenerate the data with
`python run.py --builds {','.join(builds)} --enemies {','.join(f'{k}:{v}' for k, v in pairs)} --runs {runs} --always-hit --notebook`.

| Build | Weapon | Perks | Tactics |
|---|---|---|---|
{build_rows}

**Definitions:**
- **Hits to kill:** the brother's landed attacks up to the kill.
- **Turns to kill:** the brother's own turns up to the kill.
- **Rounds:** full rounds of both sides.

All of these are counted over fights that end in a kill. Error bars and bands are **95% confidence intervals**
(mean ± 1.96 · SD/√n).""")

    code(f"""import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

NAME = "{name}"
F = pd.read_csv(f"../results/{{NAME}}.fights.csv")
T = pd.read_csv(f"../results/{{NAME}}.track.csv")
BUILDS = {builds!r}
LABEL = {{{', '.join(f'{b!r}: {BUILDS[b]["label"]!r}' for b in builds)}}}
# Reference palette (dataviz skill), fixed by build so a build keeps its color in every notebook
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SLOT = {{{', '.join(f'{b!r}: {BUILDS[b].get("color_slot", i)}' for i, b in enumerate(BUILDS))}}}
COL = {{b: SLOTS[SLOT[b] % len(SLOTS)] for b in BUILDS}}
TEXT, TEXT2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
plt.rcParams.update({{
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "axes.edgecolor": GRID,
    "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2, "text.color": TEXT,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "font.size": 10, "axes.titlesize": 11,
    "legend.frameon": False, "lines.linewidth": 2,
}})

def mean_ci(xs, z=1.96):
    xs = np.asarray(xs, dtype=float)
    if len(xs) < 2: return (xs.mean() if len(xs) else np.nan), 0.0
    return xs.mean(), z * xs.std(ddof=1) / np.sqrt(len(xs))

K = F[F.outcome == "kill"]
TK = T[T.outcome == "kill"].copy()
TK["foe_armor"] = TK.foe_head + TK.foe_body""")

    md("## Summary")
    code("""rows = []
for b in BUILDS:
    f, k = F[F.build == b], K[K.build == b]
    h, t, r = mean_ci(k.bro_hits), mean_ci(k.bro_turns), mean_ci(k.rounds)
    rows.append({"Build": LABEL[b], "Kills": f"{len(k)}/{len(f)}", "Brother died": int((f.outcome == "loss").sum()),
                 "Hits to kill": f"{h[0]:.2f} ± {h[1]:.2f}", "median hits": int(k.bro_hits.median()),
                 "Turns to kill": f"{t[0]:.2f} ± {t[1]:.2f}", "median turns": int(k.bro_turns.median()),
                 "Rounds": f"{r[0]:.2f} ± {r[1]:.2f}",
                 "Break damage / fight": round(k.bro_ib_break_dmg.mean(), 1) if "bro_ib_break_dmg" in k else 0})
pd.DataFrame(rows).set_index("Build")""")

    md("## 1. Hits and turns to kill\nAverage with 95% CI (left two panels).\n"
       "Share of enemies already dead after N hits or N turns, as a cumulative curve (right two panels).")
    code("""fig, axs = plt.subplots(1, 4, figsize=(17, 4.2), gridspec_kw={"width_ratios": [1, 1, 1.4, 1.4]})
for ax, col, ttl in ((axs[0], "bro_hits", "Hits to kill"), (axs[1], "bro_turns", "Turns to kill")):
    vals = [mean_ci(K[K.build == b][col]) for b in BUILDS]
    x = np.arange(len(BUILDS))
    ax.bar(x, [m for m, _ in vals], width=0.6, color=[COL[b] for b in BUILDS], edgecolor=SURFACE, linewidth=2)
    ax.errorbar(x, [m for m, _ in vals], yerr=[h for _, h in vals], fmt="none", ecolor=TEXT, capsize=5, lw=1.2)
    for i, (m, h) in enumerate(vals):
        ax.text(i, m + h + 0.08, f"{m:.2f}", ha="center", va="bottom", color=TEXT, fontsize=9)
    ax.set_xticks(x, [LABEL[b] for b in BUILDS], rotation=15, ha="right")
    ax.set_title(ttl); ax.grid(axis="x", visible=False)
    ax.set_ylim(0, max(m + h for m, h in vals) * 1.18)
for ax, col, ttl in ((axs[2], "bro_hits", "Enemies dead after N hits"), (axs[3], "bro_turns", "Enemies dead after N turns")):
    for b in BUILDS:
        f, k = F[F.build == b], K[K.build == b]
        n = np.arange(0, int(K[col].max()) + 2)
        ax.step(n, [100 * (k[col] <= i).sum() / len(f) for i in n], where="post", color=COL[b], label=LABEL[b])
    ax.set_title(ttl); ax.set_xlabel(col.replace("bro_", "")); ax.set_ylabel("% of fights"); ax.set_ylim(0, 102)
    ax.set_xticks(n)
fig.tight_layout(rect=(0, 0.08, 1, 1))
fig.legend(*axs[2].get_legend_handles_labels(), loc="lower center", ncol=len(BUILDS))
plt.show()""")

    md("## 2. Enemy HP and armor, hit by hit\nMean enemy HP and armor (head + body) right after each landed brother attack, "
       "with a 95% CI band. Ironbreaker's break damage is included. Fights that are already over stay at 0 HP.")
    code("""def progression(step_col, max_n):
    out = {}
    for b in BUILDS:
        t = TK[TK.build == b]
        if step_col == "hit":
            g = t.set_index(["seed", "hit"])[["foe_hp", "foe_armor"]]
        else:  # state at the end of each brother turn = last landed attack within that turn
            g = t.groupby(["seed", "turn"])[["foe_hp", "foe_armor"]].last()
        hp = g.foe_hp.unstack().reindex(columns=range(max_n + 1)).ffill(axis=1)
        ar = g.foe_armor.unstack().reindex(columns=range(max_n + 1)).ffill(axis=1)
        out[b] = (hp, ar)
    return out

def plot_prog(step_col, max_n, xlabel):
    P = progression(step_col, max_n)
    fig, axs = plt.subplots(1, 2, figsize=(15, 4.4))
    x = np.arange(max_n + 1)
    for j, (ax, ttl) in enumerate(zip(axs, ("Enemy HP", "Enemy armor (head + body)"))):
        for b in BUILDS:
            m = P[b][j]
            mu = m.mean().values; h = 1.96 * m.std(ddof=1).values / np.sqrt(len(m))
            ax.plot(x, mu, color=COL[b], marker="o", ms=4, label=LABEL[b])
            ax.fill_between(x, mu - h, mu + h, color=COL[b], alpha=0.15, lw=0)
        ax.set_title(ttl + " after " + xlabel); ax.set_xlabel(xlabel); ax.set_xticks(x); ax.set_ylim(bottom=0)
    axs[0].legend()
    fig.tight_layout(); plt.show()

plot_prog("hit", int(K.bro_hits.quantile(0.99)), "hit N")""")

    md("## 3. Enemy HP and armor, turn by turn\nThe same at the end of each of the brother's turns. Turn 0 is the start "
       "of the fight. Approach turns, where the brother walks in without attacking, keep the previous value.")
    code("""plot_prog("turn", int(K.bro_turns.quantile(0.99)), "turn N")""")

    md("## 4. HP damage per hit\nMean HP the enemy loses on hit N, including break damage. This is the drop between "
       "consecutive points in chart 2. It shows where each weapon does its work: armor first, then HP.")
    code("""fig, ax = plt.subplots(figsize=(10, 4))
max_n = int(K.bro_hits.quantile(0.99))
P = progression("hit", max_n)
w = 0.8 / len(BUILDS)
for i, b in enumerate(BUILDS):
    hp = P[b][0]
    alive = hp.iloc[:, :-1].values > 0              # only fights where the enemy is still alive before hit N
    d = (-hp.diff(axis=1).iloc[:, 1:]).where(alive)
    n_ok = d.count().values
    mu = d.mean().values; h = np.where(n_ok > 1, 1.96 * d.std(ddof=1).values / np.sqrt(np.maximum(n_ok, 1)), 0)
    mu = np.where(n_ok >= 20, mu, np.nan)        # hide hits that fewer than 20 fights reach
    xs = np.arange(1, max_n + 1) + (i - (len(BUILDS) - 1) / 2) * w
    ax.bar(xs, mu, width=w, color=COL[b], edgecolor=SURFACE, linewidth=1, label=LABEL[b])
    ax.errorbar(xs, mu, yerr=h, fmt="none", ecolor=TEXT, capsize=2, lw=0.8)
ax.set_xticks(range(1, max_n + 1)); ax.set_xlabel("hit N"); ax.set_ylabel("HP lost on that hit")
ax.grid(axis="x", visible=False); ax.legend()
fig.tight_layout(); plt.show()""")

    nb.cells = C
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
    make_hits_notebook(sys.argv[1])
