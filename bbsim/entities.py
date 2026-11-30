"""Brothers, builds and enemy templates.

A fight = brother template + build (weapon + perks + tactics) vs enemy template + loadout variant.
Enemy stats come from data/actors.json (vanilla Const.Tactical.Actor + Reforged edits), items from data/items.json.
Each enemy template records what was verified in source and what is not modeled yet (`status`, `ignored`).
"""
import random

from . import data
from .actor import Actor
from .ai import PriorityController, UnholdController, decapitate_worth_it, destroy_armor_worth_it, ironbreaker_ready
from .const import REACH_DEFAULT
from .items import Armor, Shield, Weapon
from .library import actives, perks
from .library.specials import DirectDamageLimiter, DoubleGrip, FormidableApproachManager, MoraleState, Reach
from .props import Props

WEAPON_PERK_GROUP = {   # Reforged config/skills.nut addPerkGroupOfWeapon (hybrids pick one at random)
    "axe": "pg.rf_axe", "bow": "pg.rf_bow", "cleaver": "pg.rf_cleaver_enemy", "crossbow": "pg.rf_crossbow",
    "firearm": "pg.rf_crossbow", "dagger": "pg.rf_dagger", "flail": "pg.rf_flail", "hammer": "pg.rf_hammer",
    "mace": "pg.rf_mace", "polearm": "pg.rf_polearm", "spear": "pg.rf_spear", "sword": "pg.rf_sword",
    "throwing": "pg.rf_throwing",
}

# ------------------------------------------------------------------ brothers
BROTHERS = {
    "hedge_knight_l11": dict(
        label="Hedge Knight L11", hp=80, stamina=120, bravery=50, initiative=90, melee_skill=85, melee_defense=25,
        body="armor/coat_of_plates", head="helmets/full_helm"),
    "hedge_knight_l11_ms100_md35": dict(
        label="Hedge Knight L11 (100 MS, 35 MD)", hp=80, stamina=120, bravery=50, initiative=90, melee_skill=100,
        melee_defense=35, body="armor/coat_of_plates", head="helmets/full_helm"),
    # WHAT-IF variant (not a real brother): same stats, but never makes morale checks (MoraleState.Ignore), so a
    # fight only ends when someone dies. Use it to compare weapons against enemies that would rout him.
    "hedge_knight_l11_nomorale": dict(
        label="Hedge Knight L11 (what-if: no morale)", hp=80, stamina=120, bravery=50, initiative=90, melee_skill=85,
        melee_defense=25, body="armor/coat_of_plates", head="helmets/full_helm", ignore_morale=True),
}

BUILDS = {
    "2h_hammer": dict(
        color_slot=0,
        label="2H Hammer (NWM)", weapon="weapons/two_handed_hammer",
        perks=["perk.battle_forged", "perk.rf_rattle", "perk.mastery.hammer", "perk.rf_deep_impact"],
        rules=[("actives.smite", None)], recover_for="actives.smite",
        notes="Smite every turn; after a full armor break the follow-up Smite gets Ironbreaker's discount (NWM 0.3.7; "
              "a discounted Shatter instead tested slightly worse)"),
    "2h_hammer_rf": dict(
        color_slot=3,
        label="2H Hammer (Reforged)", weapon="weapons/two_handed_hammer", ruleset="reforged",
        perks=["perk.battle_forged", "perk.rf_rattle", "perk.mastery.hammer", "perk.rf_deep_impact"],
        rules=[("actives.rf_deep_impact", None), ("actives.smite", None)], recover_for="actives.smite",
        notes="Reforged's own hammer perks (no NWM): Deep Impact while Fatigue allows, otherwise Smite"),
    "2h_mace": dict(
        color_slot=1,
        label="2H Mace", weapon="weapons/two_handed_flanged_mace",
        perks=["perk.battle_forged", "perk.rf_concussive_strikes", "perk.mastery.mace", "perk.rf_bone_breaker"],
        rules=[("actives.cudgel", None)], recover_for="actives.cudgel",
        notes="Cudgel every turn"),
    "2h_flail": dict(
        color_slot=2,
        label="2H Flail", weapon="weapons/two_handed_flail",
        perks=["perk.battle_forged", "perk.rf_whirling_death", "perk.mastery.flail", "perk.rf_flail_spinner"],
        rules=[("actives.pound", None)], recover_for="actives.pound",
        notes="Pound every turn"),
}

# ------------------------------------------------------------------ enemies
ENEMIES = {
    "orc_warrior": dict(
        label="Orc Warrior", actor="OrcWarrior", race="orc",
        # Reforged hooks/entity/tactical/enemies/orc_warrior.nut onInit
        perks=["perk.battering_ram", "perk.stalwart", "perk.hold_out", "perk.rf_menacing"], racial="orc",
        perk_group_tier=3,      # onSpawned: addPerkGroupOfEquippedWeapon(this, 3)
        loadouts={
            # vanilla orc_warrior.assignRandomEquipment (not changed by Reforged)
            "random": dict(mainhand=[(1, "weapons/greenskins/orc_axe"), (1, "weapons/greenskins/orc_cleaver")],
                           offhand=[(1, "shields/greenskins/orc_heavy_shield")],
                           body=[(1, "armor/greenskins/orc_warrior_light_armor"),
                                 (1, "armor/greenskins/orc_warrior_medium_armor"),
                                 (2, "armor/greenskins/orc_warrior_heavy_armor")],
                           head=[(1, "helmets/greenskins/orc_warrior_light_helmet"),
                                 (1, "helmets/greenskins/orc_warrior_medium_helmet"),
                                 (1, "helmets/greenskins/orc_warrior_heavy_helmet")]),
            "heavy_axe": dict(mainhand="weapons/greenskins/orc_axe", offhand="shields/greenskins/orc_heavy_shield",
                              body="armor/greenskins/orc_warrior_heavy_armor",
                              head="helmets/greenskins/orc_warrior_heavy_helmet"),
        },
        rules=[("actives.chop", None), ("actives.shieldwall", None)],
        tactics="walks in; Chop while AP and Fatigue allow; Shieldwall when Chop is unaffordable",
        # SIMPLIFICATION of orc_warrior_agent: never uses these in a duel
        ignored=["actives/knock_back", "actives/split_shield"],
        status={"heavy_axe": "verified", "random": "needs Orc Cleaver skills + pg.rf_cleaver_enemy"},
    ),
    "orc_warlord": dict(
        # vanilla orc_warlord.nut + Reforged hooks/entity/tactical/enemies/orc_warlord.nut (onInit; onSpawned:
        # addPerkGroupOfEquippedWeapon with no tier cap = the whole weapon tree)
        label="Orc Warlord", actor="OrcWarlord", race="orc", reach=4,   # Reforged: Reach.Default.Orc + 1
        perks=["perk.captain", "perk.battering_ram", "perk.hold_out", "perk.stalwart", "perk.shield_bash",
               "perk.fearsome", "perk.rf_menacing"], racial="orc",
        innate_skills=["actives/warcry"],
        perk_group_tier=7,
        loadouts={
            # HYPOTHETICAL: under Reforged a normal Warlord (empty off-hand) always rolls the Orc 2H axe or 2H mace;
            # a one-handed axe needs a filled off-hand (only champions get one). Requested for comparison.
            "axe_shield": dict(mainhand="weapons/greenskins/orc_axe", offhand="shields/greenskins/orc_heavy_shield",
                               body="armor/greenskins/orc_warlord_armor", head="helmets/greenskins/orc_warlord_helmet"),
        },
        rules=[("actives.chop", None)],
        idle_rules=[("actives.warcry", None), ("actives.shieldwall", None)],
        tactics="walks in; Chop while AP and Fatigue allow; Warcry (then Shieldwall) when it can't Chop, e.g. after "
                "walking in; never Knock Back or Line Breaker. HYPOTHETICAL loadout: Orc Axe + Orc Heavy Shield",
        # Axe Mastery's Bearded Blade / Hook Shield are removed for axes by the Warlord's Reforged onSkillsUpdated;
        # hand_to_hand_orc / line_breaker / captain_effect / wake_ally are not used in a duel.
        ignored=["actives/knock_back", "actives/split_shield"],
        status={"axe_shield": "verified"},
    ),
    "knight": dict(
        # Reforged hooks/entity/tactical/humans/knight.nut (onInit, assignRandomEquipment, onSpawned: the whole perk
        # group of the weapon). Weapon fixed to the Warhammer as requested; shield, armor and helmet rolled as in game.
        label="Knight", actor="Knight", race="human",
        perks=["perk.rf_battle_fervor", "perk.battle_forged", "perk.duelist", "perk.rf_exude_confidence",
               "perk.rf_mentor", "perk.rf_pattern_recognition", "perk.rotation", "perk.rf_the_rush_of_battle",
               "perk.shield_expert"],
        perk_group_tier=7,
        loadouts={
            "warhammer": dict(mainhand="weapons/warhammer",
                              offhand=[(1, "shields/faction_kite_shield"), (1, "shields/faction_heater_shield")],
                              body=[(1, "armor/coat_of_plates"), (1, "armor/coat_of_scales")],
                              head=[(1, "helmets/full_helm"), (1, "helmets/rf_visored_bascinet"),
                                    (1, "helmets/faction_helm")]),
        },
        rules=[("actives.crush_armor", destroy_armor_worth_it), ("actives.hammer", None)],
        recover_for="actives.hammer",
        idle_rules=[("actives.shieldwall", None)],
        tactics="walks in; Destroy Armor while the brother's armor is worth crushing (the AI's own gates: body armor "
                "> 40 and more armor left than one hit removes), otherwise Batter; Recover when out of Fatigue; "
                "Shieldwall when it can't attack. SIMPLIFICATIONS: no armor attachments (Reforged gives 20% of "
                "Knights one), no Knock Back, Rotation or Cover Ally",
        ignored=["actives/knock_back", "actives/rf_cover_ally_skill"],
        status={"warhammer": "verified"},
    ),
    "nomad_executioner": dict(
        # vanilla humans/executioner.nut (assignRandomEquipment) + Reforged hooks/entity/tactical/humans/executioner.nut
        # (onInit perks; onSpawned: whole perk group of the weapon, Duelist if the weapon is duelist-valid else
        # Formidable Approach, Sweeping Strikes if AoE else Small Target). Weapon fixed to the Two-Handed Scimitar
        # (Cleaver): Cleave costs 4 AP so it is duelist-valid -> Duelist; not AoE -> Small Target.
        label="Nomad Executioner", actor="Executioner", race="human",
        perks=["perk.crippling_strikes", "perk.coup_de_grace", "perk.battle_forged", "perk.killing_frenzy",
               "perk.rf_calculated_strikes", "perk.fearsome", "perk.rf_menacing", "perk.rf_skirmisher",
               "perk.rf_survival_instinct", "perk.duelist", "perk.rf_small_target"],
        innate_skills=["actives/throw_dirt_skill"],
        perk_group_tier=7,
        loadouts={
            "scimitar": dict(mainhand="weapons/oriental/two_handed_scimitar",
                             body=[(1, "armor/lamellar_harness"), (1, "armor/heavy_lamellar_armor")],
                             head=[(1, "helmets/oriental/nomad_reinforced_helmet"),
                                   (1, "helmets/oriental/southern_helmet_with_coif"),
                                   (1, "helmets/oriental/turban_helmet")]),
        },
        rules=[("actives.decapitate", decapitate_worth_it), ("actives.cleave", None)],
        recover_for="actives.cleave",
        tactics="walks in; Decapitate when the game AI's gates pass (target <= 80% HP, more HP than an average hit, "
                "not both armor pieces >= 100), otherwise Cleave; Recover when out of Fatigue. SIMPLIFICATION: never "
                "Throws Dirt (Distract scores 50 vs 130 for attacks)",
        ignored=["actives/throw_dirt_skill", "actives/split_shield"],
        status={"scimitar": "verified"},
    ),
    "unhold_frost_armored": dict(
        # In game: "Armored Unhold" (EntityType BarbarianUnholdFrost). vanilla unhold_frost_armored.nut +
        # Reforged hooks/entity/tactical/enemies/unhold_frost.nut onInit and unhold_frost_armored.nut
        label="Armored Unhold", actor="UnholdFrost", race="beast",
        reach=10,              # Reforged: Reach.Default.BeastHuge + 1 (Formidable Approach adds 1 more)
        perks=["perk.crippling_strikes", "perk.pathfinder", "perk.battering_ram", "perk.stalwart", "perk.hold_out",
               "perk.fearsome", "perk.rf_rattle@any", "perk.rf_dismantle@any", "perk.rf_formidable_approach",
               "perk.rf_menacing"],
        racial="unhold_armored",
        innate_skills=["actives/sweep_skill", "actives/sweep_zoc_skill", "actives/fling_back_skill",
                       "actives/unstoppable_charge_skill"],
        loadouts={"default": dict(body="armor/barbarians/unhold_armor_heavy",
                                  head="helmets/barbarians/unhold_helmet_heavy")},
        controller="unhold",
        tactics="Unstoppable Charge when not engaged and the target is 2-4 tiles away (stun or knock back), else walks in; "
                "Sweeping Strike while AP allows (each hit knocks the target back), then walks back in",
        # sweep_zoc is the attack of opportunity (only when an enemy leaves its Zone of Control: never in a duel);
        # SIMPLIFICATION: the controller doesn't use Fling Back
        ignored=["actives/sweep_zoc_skill", "actives/fling_back_skill"],
        status={"default": "verified"},
    ),
}


def _weighted(rng, spec):
    if isinstance(spec, str) or spec is None:
        return spec
    total = sum(w for w, _ in spec)
    r = rng.uniform(0, total)
    for w, v in spec:
        r -= w
        if r <= 0:
            return v
    return spec[-1][1]


def _add_item_skills(actor, item):
    for spec in getattr(item, "skill_specs", []):
        cls = actives.REGISTRY.get(spec["script"])
        if cls is None:
            actor.missing.append(spec["script"])
            continue
        actor.add_skill(cls(item=item, mods=spec.get("mods")))


def _add_perk(actor, pid):
    reg = perks.REGISTRY
    if pid.endswith("@any"):
        pid = pid[:-4]
        reg = perks.REGISTRY_ANY_WEAPON
    if getattr(actor, "ruleset", "nwm") == "reforged":
        reg = {**perks.REGISTRY, **perks.REGISTRY_REFORGED_ONLY}
    cls = reg.get(pid)
    if cls is None:
        actor.missing.append(pid)
        return
    if not actor.has(pid):
        actor.add_skill(cls())


def _common_specials(actor):
    for s in (Reach(), DirectDamageLimiter(), MoraleState(), DoubleGrip(), FormidableApproachManager()):
        actor.add_skill(s)


def make_brother(brother="hedge_knight_l11", build="2h_hammer"):
    b, bd = BROTHERS[brother], BUILDS[build]
    p = Props()
    p.hitpoints, p.stamina, p.bravery, p.initiative = b["hp"], b["stamina"], b["bravery"], b["initiative"]
    p.melee_skill, p.melee_defense, p.action_points, p.fatigue_recovery = b["melee_skill"], b["melee_defense"], 9, 15
    p.reach = REACH_DEFAULT["human"]                      # Reforged human.onInit
    a = Actor("Brother", "player", p, race="human")
    a.ruleset = bd.get("ruleset", "nwm")
    a.ignore_morale = b.get("ignore_morale", False)
    a.equip("mainhand", Weapon(bd["weapon"]))
    a.equip("body", Armor(b["body"], "Body"))
    a.equip("head", Armor(b["head"], "Head"))
    _common_specials(a)
    a.add_skill(actives.Recover())                        # Reforged human.onInit
    _add_item_skills(a, a.weapon)
    for pid in bd["perks"]:
        _add_perk(a, pid)
    a.controller = PriorityController(bd["rules"], recover_for=bd.get("recover_for"))
    a.build = build
    return a


def make_enemy(key, variant, spawn_seed):
    t = ENEMIES[key]
    st = data.actor_stats(t["actor"])
    rng = random.Random(spawn_seed)
    p = Props()
    p.hitpoints, p.stamina, p.bravery = st["Hitpoints"], st["Stamina"], st["Bravery"]
    p.initiative, p.melee_skill, p.melee_defense = st["Initiative"], st["MeleeSkill"], st["MeleeDefense"]
    p.action_points, p.fatigue_recovery = st["ActionPoints"], st.get("FatigueRecoveryRate", 15)
    p.damage_total_mult = st.get("DamageTotalMult", 1.0)
    p.reach = t.get("reach", REACH_DEFAULT.get(t["race"], 0))
    a = Actor(t["label"], "enemy", p, race=t["race"])
    arm = st.get("Armor", [0, 0])
    a.natural_armor = {"Head": float(arm[0]), "Body": float(arm[1])}
    lo = t["loadouts"][variant]
    for slot, cls in (("mainhand", Weapon), ("offhand", None), ("body", Armor), ("head", Armor)):
        key_ = _weighted(rng, lo.get(slot))
        if not key_:
            continue
        if slot == "offhand":
            item = Shield(key_) if key_.startswith("shields/") else Weapon(key_)
        elif cls is Armor:
            item = Armor(key_, "Body" if slot == "body" else "Head")
        else:
            item = Weapon(key_)
        a.equip(slot, item)
    _common_specials(a)
    for slot in ("mainhand", "offhand"):
        if a.items[slot] is not None:
            _add_item_skills(a, a.items[slot])
    for script in t.get("innate_skills", []):
        cls = actives.REGISTRY.get(script)
        if cls is None:
            a.missing.append(script)
        else:
            a.add_skill(cls())
    for pid in t["perks"]:
        _add_perk(a, pid)
    if t.get("racial") == "orc":
        a.add_skill(perks.OrcRacial())
    elif t.get("racial") in ("unhold", "unhold_armored"):
        a.add_skill(perks.UnholdRacial(armored=t["racial"] == "unhold_armored"))
    tier = t.get("perk_group_tier", 0)
    if tier and a.weapon is not None:
        groups = [WEAPON_PERK_GROUP[w] for w in a.weapon.weapon_types if w in WEAPON_PERK_GROUP]
        if groups:
            pg = groups[0] if len(groups) == 1 else rng.choice(groups)
            for row in data.perk_group(pg)[:tier]:
                for pid in row:
                    _add_perk(a, pid)
    a.missing = [m for m in a.missing if m not in t.get("ignored", [])]
    if t["race"] == "human":
        a.add_skill(actives.Recover())                    # Reforged human.onInit
    a.controller = UnholdController() if t.get("controller") == "unhold" else \
        PriorityController(t["rules"], recover_for=t.get("recover_for"), idle_rules=t.get("idle_rules", ()))
    a.variant = variant
    return a
