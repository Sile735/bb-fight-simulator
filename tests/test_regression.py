"""Regression gate: the engine must reproduce the legacy single-file simulator fight for fight (same seeds), with
const.LEGACY_RNG = True (the legacy code skipped rf_direct_damage_limiter's roll). Run: python tests/test_regression.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbsim                      # noqa: E402
from bbsim import const           # noqa: E402
import legacy_bb_sim as legacy    # noqa: E402
from bbsim.ai import ironbreaker_ready             # noqa: E402
from bbsim.entities import BUILDS                  # noqa: E402
from bbsim.library.perks import Ironbreaker        # noqa: E402

# The legacy simulator models NWM 0.3.5: Ironbreaker's discount skips Smite (the build Shatters at the discount)
# and there is no break damage.
BUILDS["2h_hammer_nwm035"] = dict(BUILDS["2h_hammer"], rules=[("actives.shatter", ironbreaker_ready),
                                                              ("actives.smite", None)])
ELIGIBLE_035 = tuple(i for i in Ironbreaker.eligible if i not in ("actives.smite", "actives.batter"))

PAIRS = {"hammer": "2h_hammer_nwm035", "mace": "2h_mace", "flail": "2h_flail"}


def compare(n=1000):
    const.LEGACY_RNG = True
    pct, const.NWM_IRONBREAKER_BREAK_DAMAGE_PCT = const.NWM_IRONBREAKER_BREAK_DAMAGE_PCT, 0.0  # legacy = NWM 0.3.5
    eligible, Ironbreaker.eligible = Ironbreaker.eligible, ELIGIBLE_035
    bad = 0
    for old, new in PAIRS.items():
        for seed in range(1, n + 1):
            legacy.LOG = None
            a = legacy.fight(seed, old)
            b = bbsim.duel(new, "orc_warrior", "heavy_axe", seed)
            ka = (a["winner"] == "Brother", a["rounds"], max(0, a["bro"].hp), max(0, a["orc"].hp),
                  round(a["bro"].armor_total(), 3), round(a["orc"].armor_total(), 3), a["bro"].st.get("hits", 0),
                  a["bro"].st.get("attacks", 0), a["orc"].st.get("hits", 0))
            kb = (b.winner == "player", b.round, max(0, b.bro.hp), max(0, b.foe.hp), round(b.bro.armor_total(), 3),
                  round(b.foe.armor_total(), 3), b.bro.stats.get("hits", 0), b.bro.stats.get("attacks", 0),
                  b.foe.stats.get("hits", 0))
            if ka != kb:
                bad += 1
                if bad <= 5:
                    print(f"MISMATCH {old} seed {seed}: legacy {ka} engine {kb}")
        print(f"{old}: compared {n} seeds")
    const.LEGACY_RNG = False
    const.NWM_IRONBREAKER_BREAK_DAMAGE_PCT = pct
    Ironbreaker.eligible = eligible
    print("PASS" if bad == 0 else f"FAIL: {bad} mismatches")
    return bad == 0


if __name__ == "__main__":
    sys.exit(0 if compare() else 1)
