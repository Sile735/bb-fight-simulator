---
name: fight-simulator
description: Run and extend the Battle Brothers duel simulator (bbsim) in D:\Code\battle_brothers\fight_simulation. Use when the user asks to simulate, compare or chart fights between brother builds and enemies ("do hammer vs mace vs flail against X", "compare RF vs NWM", "add enemy Y", "add build Z"), or to add perks, skills, enemies or builds to the simulator.
---

# Battle Brothers duel simulator

A Python engine that mirrors the game's combat rules under the installed stack: Battle Brothers 1.5.2.3 + MSU 1.9.0 +
Modular Vanilla 0.9.2 + Reforged 0.9.3 + NWM (the user's mod). The versions live in `bbsim/versions.py`. Every rule
was ported from the game or mod scripts, and each class names the script it mirrors. `README.md` covers the layout
and `ROADMAP.md` what is verified and what is not modeled.

## Ground rules (non-negotiable)

1. **Never guess a rule.** Read it in source before modeling it:
   - Decompiled vanilla: `game_scripts/scripts/...`
   - Reforged: `../installed_mods/unpacked/mod_reforged_core-0.9.3/{mod_reforged/hooks,scripts}`
   - Modular Vanilla: `../installed_mods/unpacked/mod_modular_vanilla-0.9.2`
   - NWM source: `../mod_reforged_new_weapon_masteries/nwm` (check it matches the installed zip)

   Mod hooks override vanilla, so always check for a Reforged / MV / NWM hook on the same script.
2. **Verify before running.** Mark an enemy loadout `verified` only after reading its spawn code (`onInit`,
   `assignRandomEquipment`, `onSpawned`, Reforged hooks), its perks and its skills. Before running a batch, print one
   fully logged fight and check the numbers by hand.
3. **Run the regression gate** after any engine change: `python tests/test_regression.py` must print PASS.
4. **Say what isn't exact.** State simplifications to the user, especially AI choices, and anything the results list
   under `not_modeled`.
5. **Name results after the battle plus the version tag** (`run.py` does this). Never use generic names.
6. **Ask before deleting files.**

## Running a comparison

```
cd D:/Code/battle_brothers/fight_simulation
python run.py --list                                    # brothers, builds, enemies:variants and their status
python run.py --builds 2h_hammer,2h_mace,2h_flail --enemies knight:warhammer --log-seed 1   # one logged fight (first build)
python run.py --builds 2h_hammer,2h_mace --enemies orc_warrior:heavy_axe --runs 1000 --always-hit --notebook   # what-if: every attack hits, no morale -> hits/turns-to-kill notebook
python run.py --builds 2h_hammer,2h_mace,2h_flail --enemies knight:warhammer --runs 1000 --notebook
python run.py --brother hedge_knight_l11_nomorale ...   # what-if: brother never checks morale (fights to death)
```

- **Output:** `results/<battle>.{fights,rounds,hits}.csv`, plus `notebooks/<battle>.ipynb`, already executed (10
  charts, 95% CIs: Wilson for proportions, mean ± 1.96·SE for averages).
  `<battle> = <brother>__<builds>_vs_<enemy-variants>__bb1.5.2.3_rf0.9.3_nwm0.3.7`
- **Check the notebook** executed cleanly (no error outputs). Look at the charts: extract PNGs with nbformat and read
  them.
- **When morale decides most fights** (Fearsome / Menacing enemies), also run the `_nomorale` brother so the weapons
  can still be compared. Label it a what-if.
- **Report to the user:** a table with win % [CI], outcome split (kill / rout / loss / fled), rounds and hits to kill,
  damage per hit, both hit rates and HP lost. Add why the result comes out that way, citing the mechanics, plus the
  notebook paths and the simplifications.

## Adding content

| What | Where | How |
|---|---|---|
| Item data | `data/*.json` | Generated: `python tools/extract_game_data.py` (vanilla + Reforged + NWM hooks). Don't hand-edit |
| Brother template | `BROTHERS` in `bbsim/entities.py` | base stats + body/head item keys |
| Build | `BUILDS` in `bbsim/entities.py` | weapon key, perk IDs, tactics `rules` (priority list of skill IDs + optional condition), `recover_for`, fixed `color_slot` |
| Enemy | `ENEMIES` in `bbsim/entities.py` | `actor` (`actors.json` key), `race`/`reach`, fixed `perks`, `racial`, `innate_skills`, `perk_group_tier` (Reforged `addPerkGroupOfEquippedWeapon`; no cap = 7), weighted `loadouts` mirroring `assignRandomEquipment`, `rules` / `idle_rules` or a custom controller, `tactics` text, `ignored` skills, `status` per loadout |
| Active skill | `bbsim/library/actives.py` | subclass `Active` (`base_ap`, `base_fatigue`, `direct_damage`, `damage_bonus`, `injuries`, `on_use`, `on_after_update` for mastery Fatigue); add to `REGISTRY` under its script path |
| Perk / effect | `bbsim/library/perks.py`, `effects.py` | implement the game events it uses (see `bbsim/skill.py`); register the perk ID in `perks.REGISTRY` |
| Enemy AI | `bbsim/ai.py` | `PriorityController(rules, recover_for, idle_rules)` or a custom controller. Base it on the enemy's agent and behavior scores in `game_scripts/scripts/ai/tactical/` |

**Events available to perks and effects** (mirroring `skill_container`): `on_update`, `on_after_update`,
`on_any_skill_used` (attacker's properties for one use), `on_being_attacked`, `on_before_damage_received`,
`on_before_target_hit`, `on_target_hit`, `on_target_missed`, `on_missed`, `on_before_any_skill_executed`,
`on_any_skill_executed`, `on_any_skill_executed_fully`, `on_turn_start`, `on_turn_end`, `on_round_start`,
`on_movement_started`, `on_movement_finished`, `on_added`, `on_refresh`, `on_removed`.

**Gotchas already met:**
- **Weapon type** comes from the MSU `Categories` string.
- **Default Reach** follows Reforged `weapon.getDefaultReach`.
- **Shields** read Shield Expert from the previous property update.
- **Natural armor** (`BaseProperties.Armor`) absorbs damage before the armor items.
- **Reforged `editEntity`:** only its third argument edits actor stats.
- **Same name, different enemies:** "Armored Unhold" is both `unhold_armored` and `unhold_frost_armored`. Confirm which
  one the user means.
- **Impossible loadouts:** some loadouts can't spawn under Reforged, such as a normal Orc Warlord with a one-handed
  weapon. Ask before modeling them, and label them hypothetical.

## Engine layout

| Path | What |
|---|---|
| `bbsim/props.py` | CharacterProperties |
| `bbsim/actor.py` | skill container, derived stats |
| `bbsim/combat.py` | MV attack and damage resolution, injuries, morale |
| `bbsim/fight.py` | rounds, turn order, MSU skill-use events, movement on a line, knock back |
| `tools/make_notebook.py` | notebook template |
| `tests/legacy_bb_sim.py` | the original single-file simulator (regression reference) |
