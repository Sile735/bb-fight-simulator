# Roadmap

Game and mods: Battle Brothers 1.5.2.3, MSU 1.9.0, Modular Vanilla 0.9.2, Reforged 0.9.3, NWM 0.3.7 (Ironbreaker break damage 25%; 20% in 0.3.6). Results named nwm0.3.5 predate it.
Re-verify everything below when any of these change.

## Phase 1 (done)

- **Engine:**
  - Properties pipeline and skill container with the game's events (MSU skill events included).
  - MV attack and damage resolution and Reforged Reach.
  - Direct damage limiter.
  - Injuries (Reforged weighting).
  - Morale on hit.
  - Fatigue, turn order and Stagger push-back.
  - Movement on a line.
- **Data:** items, actor stats and perk groups extracted from the game plus Reforged and NWM hooks. 598 items, 155
  actors, 49 perk groups.
- **Regression:** identical to the original simulator on 3000/3000 fights (with `const.LEGACY_RNG = True`).
- **Runner and notebooks:** named per battle with the version tag; 95% CIs throughout.

### Verified content

| Kind | Content |
|---|---|
| Brother | `hedge_knight_l11` (80 HP, 120 Fat, 50 Res, 90 Ini, 85 MS, 25 MD; Coat of Plates 320 + Full Helm 300) |
| Builds | `2h_hammer` (NWM), `2h_hammer_rf` (Reforged without NWM), `2h_mace` (NWM), `2h_flail` (Reforged) |
| Enemies | `orc_warrior:heavy_axe`, `orc_warlord:axe_shield` (HYPOTHETICAL loadout: a normal Reforged Warlord always carries a 2H weapon), `knight:warhammer` (shield/armor/helmet rolled as in game; no armor attachments), `nomad_executioner:scimitar` (Two-Handed Scimitar; armor/helmet rolled as in game), `unhold_frost_armored:default` (the in-game "Armored Unhold": Frost Unhold, 600 HP, natural armor 90/90 + heavy unhold armor 400/400) |
| What-if brother | `hedge_knight_l11_nomorale`: same stats, never makes morale checks (to compare weapons against enemies that rout him) |
| Skills | Cleave, Decapitate, Batter, Destroy Armor, Warcry, Smite, Shatter, Pummel, Deep Impact (Reforged), Cudgel, Pound, Chop, Shieldwall, Smash Shield, Recover, Sweeping Strike, Unstoppable Charge |
| Perks | Battle Forged, Stalwart, Hold Out, Battering Ram, Menacing, Orc racial, Dismantle, Axe Mastery; NWM Rattle, Hammer Mastery, Ironbreaker, Concussive Strikes, Mace Mastery (+ Bear Down), Bone Breaker; Reforged Rattle, Hammer Mastery, Deep Impact, Whirling Death, Flail Mastery (+ From All Sides), Flail Spinner; Crippling Strikes, Pathfinder, Fearsome (Reforged), Formidable Approach (+ manager), Rattle/Dismantle without weapon requirements, Unhold racial, Dismemberment, Warcry (skill), Shield Bash and Captain (no effect in a duel), Shield Expert, Duelist (Reforged), Pattern Recognition, The Rush of Battle, Dented Armor; Cleaver Mastery, Mauler, Calculated Strikes, Skirmisher, Survival Instinct, Small Target, Coup de Grace (NWM), Reforged stacking Bleeding; Battle Fervor / Exude Confidence / Mentor / Rotation / Killing Frenzy / Bloodlust registered as no effect in a duel |
| Engine | natural armor (BaseProperties.Armor), ThreatOnHit, BonusPerReachAdvantage, turn-order Initiative bonus, Stunned, knock back, movement events |

### Not modeled yet (each flagged in results when it would matter)

- **Stun from weapon skills:** the Stunned effect now exists, but Strike Down, Pound's 30% stun, Thresh, Knock Out and
  Knock Over don't apply it yet.
- **Armored Unhold AI:** Fling Back is not used.
- **Nomad Executioner:** never uses Throw Dirt.
- **Knight:** no armor attachments (Reforged gives 20% of Knights one); never uses Knock Back, Rotation or Cover Ally. Its Batter / Destroy Armor choice follows the game AI's gates, not the full score comparison.
- **Reforged Double Grip:** per-weapon-type bonuses for one-handed weapons with an empty off-hand.
- **One-handed riders:**
  - NWM mace: the Concussive Strikes AP discount and Fatigue refund, Mace Mastery's +10 Melee Defense, Bone Breaker's
    Winded.
  - Whirling Death's extra one-handed attack.
- **Enemy AI options:** Knock Back and Line Breaker. The Orc Warrior controller only Chops and uses Shieldwall.
- **Fight features:** ranged attacks, Wait, attacks of opportunity and Zone of Control movement, terrain and height,
  more than 2 actors.
- **Items:** named items' randomized stats.

## Phase 2: first wave of opponents

Reforged enemies receive the perk group of whatever weapon they roll. Each enemy therefore needs its possible weapons'
skills and perk tiers implemented.

| Enemy | Needs |
|---|---|
| `orc_warrior:random` | Orc Cleaver: Cleave, Decapitate, `pg.rf_cleaver_enemy` tier 1 (Crippling Strikes). Light and medium armor sets are data only |
| Orc Young | Cleaver, 1H mace (Bash, Knock Out + stun), hatchet, Orc clubs, Charge, Orc Javelin (ranged), Orc Light Shield, Double Grip; `pg` tier 3 |
| Orc Berserker | Berserker Rage, Berserk, Battle Flow, Vigorous Assault, Survival Instinct, Pathfinder; 2H orc axe/flail/mace (Reforged `rf_orc_mace_2h`); `pg` tier 4 (masteries) |
| Orc Warlord | Warcry, Fearsome, Captain; 2H orc weapons; Reach +1 |
| Brigands (Thug, Raider, Leader, Reforged Marauder/Pillager/Vandal) | Reforged weighted loadouts, many weapon groups |
| Nobles (Footman, Billman, Sergeant, Knight) | Spear and polearm (Reach 2-tile attacks), sword, Shieldwall/Spearwall AI |
| Undead (Wiedergänger, Fallen Hero, Ancient Legionary/Honor Guard) | Undead rules (no morale, injury immunity, resurrection) |

Suggested order: stun effect, then Orc Cleaver, then `orc_warrior:random`, then Orc Young / Berserker / Warlord, then
brigands, then nobles, then undead. Every enemy is marked `verified` only after its source has been read.

## Phase 3

- Defensive and general perks: Nimble, Steel Brow, Colossus, Indomitable, Underdog, Rotation and others.
- The remaining weapon perk groups for brother builds.
- Group fights on a hex grid.
