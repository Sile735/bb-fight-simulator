"""Versions of the game and mods whose rules this engine mirrors. Update these (and re-verify) when anything changes.

battle_brothers: FileVersion of win32/BattleBrothers.exe
nwm: scripts/!mods_preload/mod_reforged_new_weapon_masteries.nut (installed zip checked identical to the source)
"""
VERSIONS = {
    "battle_brothers": "1.5.2.3",
    "msu": "1.9.0",
    "modular_vanilla": "0.9.2",
    "reforged": "0.9.3",
    "nwm": "0.3.5",
}

# Short tag used in notebook and result file names
VERSION_TAG = f"bb{VERSIONS['battle_brothers']}_rf{VERSIONS['reforged']}_nwm{VERSIONS['nwm']}"


def version_line():
    v = VERSIONS
    return (f"Battle Brothers {v['battle_brothers']}, MSU {v['msu']}, Modular Vanilla {v['modular_vanilla']}, "
            f"Reforged {v['reforged']}, NWM {v['nwm']}")
