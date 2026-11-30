"""Battle Brothers 1v1 fight simulator: Hedge Knight vs Orc Warrior, three two-handed builds.

Builds (all keep Battle Forged):
  hammer - Two-Handed Hammer, NWM Rattle / Hammer Mastery / Ironbreaker
  mace   - Two-Handed Flanged Mace, NWM Concussive Strikes / Mace Mastery (+ Bear Down) / Bone Breaker
  flail  - Two-handed Flail, Reforged Whirling Death / Flail Mastery (+ From All Sides) / Flail Spinner

Mod stack mirrored: vanilla (current data_001.dat) + Modular Vanilla 0.9.2 + Reforged 0.9.3 + NWM (source = installed zip).
Every rule names the script it mirrors. Simplifications are marked SIMPLIFICATION.

Usage:  python bb_sim.py --build mace --seed 1        (one fully logged fight)
        python bb_sim.py --build flail --runs 100     (batch statistics)
"""
import argparse
import math
import random
import statistics

LOG = None  # list of lines, or None when logging is off
BUILDS = ("hammer", "mace", "flail")


def log(s):
    if LOG is not None:
        LOG.append(s)


def sq_round(x):  # Squirrel Math.round = floor(x + 0.5)
    return math.floor(x + 0.5)


def round_dec1(x):  # MSU.Math.roundToDec(x, 1)
    return sq_round(x * 10) / 10.0


# ---------------------------------------------------------------- constants (config/character.nut, MV, Reforged)
FATIGUE_PER_HIT = 5            # Const.Combat.FatigueReceivedPerHit
FATIGUE_ON_MISS = 2            # Const.Combat.FatigueLossOnBeingMissed
ARMOR_DIRECT_MITIGATION = 0.1  # Const.Combat.ArmorDirectDamageMitigationMult
INJURY_MIN_DAMAGE = 10         # Const.Combat.InjuryMinDamage
HEAD_INJURY_MULT = 1.25        # MV_HeadshotInjuryThresholdMult
MORALE_ON_HIT_MIN = 15         # Const.Morale.OnHitMinDamage
MORALE_ON_HIT_BASE = -40       # Const.Morale.OnHitBaseDifficulty
OPPONENT_ADJ_MULT = 3          # Const.Morale.OpponentsAdjacentMult
WEAPON_SPEC_FATIGUE = 0.75     # Const.Combat.WeaponSpecFatigueMult
MOVE_AP, MOVE_FAT = 2, 4       # DefaultMovementAPCost / FatigueCost [FlatGround = 2]
BONUS_PER_REACH = 5            # Reforged.Reach.BonusPerReach
DIRECT_LIMIT = 0.95            # rf_direct_damage_limiter
# NWM hammer_helpers
STEADFAST_PER_STACK, STEADFAST_MAX = 0.05, 4
RATTLED_MAX = 2
BREAK_MIN_DURABILITY = 150
IRONBREAKER_AP, IRONBREAKER_DMG, IRONBREAKER_FAT = 3, 0.5, 0.5
# NWM mace_helpers / nwm_crushed_effect / Reforged perk_rf_bear_down
CRUSHED_MAX_2H, CRUSHED_MS, CRUSHED_INIT = 3, 5, 5
BONE_BREAKER_DIRECT = 0.15
BEAR_DOWN_HEAD, BEAR_DOWN_INJ = 15, 0.66
DAZED_MULT = 0.75              # dazed_effect: Damage, Initiative, Stamina x0.75
# Reforged flail perks
SPINNER_CHANCE, SPINNER_DMG = 50, 0.5       # perk_rf_flail_spinner
WHIRL_HEAD_PER_REACH = 10                    # perk_rf_whirling_death (two-handed)
FROM_ALL_SIDES_MD = 5                        # rf_from_all_sides_effect

STATES = ["Fleeing", "Breaking", "Wavering", "Steady", "Confident"]
MORALE_MULT = {4: 1.1, 3: 1.0, 2: 0.9, 1: 0.8, 0: 0.7}   # skills/special/morale_check.nut

# Injuries (config/character_injuries.nut) and their onUpdate effects (skills/injury/*.nut)
INJ_BLUNT_BODY = [("Fractured Hand", .25), ("Fractured Ribs", .25), ("Crushed Finger", .25), ("Fractured Elbow", .25),
                  ("Sprained Ankle", .25), ("Bruised Leg", .25), ("Dislocated Shoulder", .5), ("Broken Arm", .5),
                  ("Smashed Hand", .5), ("Broken Ribs", .5), ("Broken Leg", .5)]
INJ_BLUNT_HEAD = [("Broken Nose", .25), ("Severe Concussion", .5), ("Crushed Windpipe", .5), ("Fractured Skull", .6)]
INJ_CUT_BODY = [("Deep Abdominal Cut", .25), ("Cut Leg Muscles", .25), ("Cut Arm Sinew", .25), ("Cut Arm", .25),
                ("Cut Artery", .25), ("Exposed Ribs", .25), ("Split Shoulder", .5), ("Cut Achilles Tendon", .5),
                ("Split Hand", .5), ("Deep Chest Cut", .5)]
INJ_CUT_HEAD = [("Ripped Ear", .25), ("Split Nose", .25), ("Pierced Cheek", .25), ("Grazed Neck", .25),
                ("Deep Face Cut", .5), ("Cut Throat", .5)]
INJ_FX = {  # fresh-injury effects in combat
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


class Armor:
    def __init__(self, name, cond, weight):
        self.name, self.cond, self.max, self.weight = name, float(cond), cond, weight


class Weapon:
    def __init__(self, name, dmin, dmax, armor_mult, weight, reach, shield_dmg, two_handed, kind, head_add=0):
        self.name, self.dmin, self.dmax, self.armor_mult = name, dmin, dmax, armor_mult
        self.weight, self.reach, self.shield_dmg, self.two_handed, self.kind = weight, reach, shield_dmg, two_handed, kind
        self.head_add = head_add


class Shield:
    def __init__(self, name, md, cond, weight):
        self.name, self.md, self.cond, self.max, self.weight = name, md, float(cond), cond, weight


class Skill:
    def __init__(self, name, ap, fat, direct, hit_bonus=0, dmg_bonus=0, head_mult_add=0.0, mastery=False,
                 ironbreaker=False, injuries=None, attack=True, fat_dealt=1.0, shield_relevant=True,
                 head_direct_mastery=0.0, dazes=False):
        self.name, self.ap, self.fat, self.direct = name, ap, fat, direct
        self.hit_bonus, self.dmg_bonus, self.head_mult_add = hit_bonus, dmg_bonus, head_mult_add
        self.mastery, self.ironbreaker, self.injuries, self.attack = mastery, ironbreaker, injuries, attack
        self.fat_dealt, self.shield_relevant = fat_dealt, shield_relevant
        self.head_direct_mastery, self.dazes = head_direct_mastery, dazes


BLUNT = (INJ_BLUNT_BODY, INJ_BLUNT_HEAD)
# smite_skill.nut (+20 dmg, 6 AP, 15 Fat, direct 0.5); Reforged hook: mastery x0.75 Fatigue
SMITE = Skill("Smite", 6, 15, 0.5, dmg_bonus=20, mastery=True, injuries=BLUNT)
# shatter_skill.nut (6 AP, 30 Fat, direct 0.4); NWM hammer_skills.nut: -10 to hit, +5 with Ironbreaker
SHATTER = Skill("Shatter", 6, 30, 0.4, hit_bonus=-10 + 5, mastery=True, ironbreaker=True, injuries=BLUNT)
# cudgel_skill.nut (+20 dmg, 6 AP, 15 Fat, direct 0.5, FatigueDealtPerHitMult +4, dazes on hit)
CUDGEL = Skill("Cudgel", 6, 15, 0.5, dmg_bonus=20, mastery=True, injuries=BLUNT, fat_dealt=5.0, dazes=True)
# pound.nut (+20 dmg, 6 AP, 15 Fat, direct 0.4, ignores shields, head hits +0.2 direct with Flail Mastery)
POUND = Skill("Pound", 6, 15, 0.4, dmg_bonus=20, mastery=True, injuries=BLUNT, shield_relevant=False,
              head_direct_mastery=0.2)
# chop.nut (4 AP, 13 Fat, direct 0.3, +50% head damage)
CHOP = Skill("Chop", 4, 13, 0.3, head_mult_add=0.5, injuries=(INJ_CUT_BODY, INJ_CUT_HEAD))
SHIELDWALL = Skill("Shieldwall", 4, 20, 0, attack=False)


class Actor:
    def __init__(self, name, hp, stamina, bravery, init, ms, md, ap, rec, reach, dmg_mult, weapon, body, head,
                 shield=None, perks=(), threat=0, nsed=0, inj_mult=1.0, immune_kb=False, immune_stun=False):
        self.name = name
        self.b = dict(hp=hp, stam=stamina, brav=bravery, init=init, ms=ms, md=md, ap=ap, rec=rec, reach=reach,
                      dmg=dmg_mult, threat=threat, nsed=nsed, inj=inj_mult)
        self.weapon, self.body, self.head, self.shield = weapon, body, head, shield
        self.perks = set(perks)
        self.immune_kb, self.immune_stun = immune_kb, immune_stun
        self.hp = hp
        self.fat = 0
        self.ap = ap
        self.morale = 3
        self.x = 0
        # effects on this actor
        self.staggered = 0
        self.rattled = 0
        self.dazed = 0
        self.crushed = 0
        self.from_all_sides = 0
        self.steadfast = 0
        self.whirl = 0                    # Whirling Death stacks (+1 Reach each)
        self.shieldwall = False
        self.dismantled = {"Body": 0, "Head": 0}
        self.injuries = []
        self.hit_this_turn = False        # rf_reach HitEnemies (1v1)
        self.ib_pending = self.ib_ready = self.ib_used = False   # NWM Ironbreaker
        self.acted_this_turn = False      # Reforged recover_skill HasMovedOrUsedSkill
        self.st = dict()                  # stats

    # ---------------------------------------------------------------- properties
    def inj(self, key, default):
        v = default
        for i in self.injuries:
            fx = INJ_FX[i]
            if key in fx:
                v = v * fx[key] if isinstance(default, float) else v + fx[key]
        return v

    def controlled(self):  # NWM controlled.nut (only the effects that can occur here)
        return bool(self.dazed or self.rattled or self.staggered)

    def stamina(self):  # items add StaminaModifier (armor/helmet/weapon/shield onUpdateProperties)
        w = self.weapon.weight + self.body.weight + self.head.weight + (self.shield.weight if self.shield else 0)
        return self.b["stam"] + w

    def fat_max(self):  # actor.getFatigueMax
        return math.floor(self.stamina() * self.inj("stam", 1.0) * (DAZED_MULT if self.dazed else 1.0))

    def hp_max(self):
        return math.floor(self.b["hp"] * self.inj("hp", 1.0))

    def ap_max(self):
        return self.b["ap"] + self.inj("ap", 0)

    def init_mult(self):
        m = self.inj("ini", 1.0)
        if self.staggered:
            m *= 0.5           # staggered_effect.onUpdate
        if self.dazed:
            m *= DAZED_MULT    # dazed_effect.onUpdate
        return m

    def initiative(self):  # actor.getInitiative: Init*mult - Fatigue - (BaseStamina - CurrentStamina)
        base = self.b["init"] - CRUSHED_INIT * self.crushed
        return sq_round(base * self.init_mult() - self.fat - max(0, self.b["stam"] - self.stamina()))

    def ms_base(self):
        return self.b["ms"] - CRUSHED_MS * self.crushed      # nwm_crushed_effect

    def ms_mult(self):
        return self.inj("ms", 1.0) * MORALE_MULT[self.morale]

    def shield_md_parts(self):  # Reforged shield.getMeleeDefense / RF_getDefenseMult; shieldwall_effect adds it again
        if not self.shield or self.shield.cond <= 0:
            return 0, 0
        mult = 1.0 if self.shieldwall else 1.0 - 0.5 * min(1.0, self.fat / max(1.0, self.fat_max()))
        base = math.floor(self.shield.md * mult)
        wall = math.floor(self.shield.md * 1.0) if self.shieldwall else 0
        return base, wall

    def melee_defense(self, shield_relevant=True):  # actor.getDefense with Reforged getMeleeDefense
        base, wall = self.shield_md_parts()
        md = self.b["md"] + base + wall - FROM_ALL_SIDES_MD * self.from_all_sides
        mult = self.inj("md", 1.0) * MORALE_MULT[self.morale]
        m = mult if md > 0 else (1.0 / mult if mult > 1.0 else 2.0 - mult)
        d = math.floor(round_dec1(md * m))
        if not shield_relevant:
            d -= base          # actor.getDefense: d -= shield.getMeleeDefense() when !isShieldRelevant
        return d

    def bravery(self):
        mult = MORALE_MULT[self.morale] if self.morale <= 2 else 1.0   # only negative states touch Bravery
        return math.floor(round_dec1(self.b["brav"] * mult))

    def reach(self):  # Reforged: base + weapon Reach; NWM Rattled -3 per stack; Whirling Death +1 per stack
        return max(0, self.b["reach"] + self.weapon.reach - 3 * self.rattled + self.whirl)

    def def_reach_ignore(self):  # Reforged shield: ReachIgnore 2 while the shield has condition
        return 2 if self.shield and self.shield.cond > 0 else 0

    def armor_total(self):
        return self.head.cond + self.body.cond

    def off_reach_ignore(self):  # Reforged perk_battle_forged
        if "battle_forged" in self.perks:
            return max(0, min(2, int(self.armor_total() // 300)))
        return 0

    def dmg_mult(self):
        return self.b["dmg"] * self.inj("dmg", 1.0) * (DAZED_MULT if self.dazed else 1.0)

    def fat_rec(self):
        return max(0, self.b["rec"] + self.inj("rec", 0))

    def move_ap(self):
        return MOVE_AP + self.inj("move", 0)

    def has_mastery(self):
        return f"mastery_{self.weapon.kind}" in self.perks

    def fat_cost(self, sk):  # MV getFatigueCost: ceil(roundToDec(cost * mults, 1))
        mult = 1.0
        if sk.mastery and self.has_mastery():
            mult *= WEAPON_SPEC_FATIGUE
        if sk.ironbreaker and self.ib_ready:
            mult *= IRONBREAKER_FAT
        return max(0, math.ceil(round_dec1(sk.fat * mult)))

    def ap_cost(self, sk):
        if sk.ironbreaker and self.ib_ready:
            return max(1, sk.ap - IRONBREAKER_AP)
        return sk.ap

    def can_use(self, sk):
        return self.ap >= self.ap_cost(sk) and self.fat + self.fat_cost(sk) <= self.fat_max()

    def status(self):
        fx = []
        for k, v in (("Staggered", self.staggered), ("Dazed", self.dazed), ("Rattled", self.rattled),
                     ("Crushed", self.crushed), ("FromAllSides", self.from_all_sides)):
            if v:
                fx.append(f"{k} {v}")
        return (f"HP {self.hp}/{self.hp_max()}  Armor H{self.head.cond:.0f}/B{self.body.cond:.0f}  "
                f"AP {self.ap}  Fat {self.fat}/{self.fat_max()}  {STATES[self.morale]}"
                f"{'  [' + ', '.join(fx) + ']' if fx else ''}")


def bump(a, key, n=1):
    a.st[key] = a.st.get(key, 0) + n


# ---------------------------------------------------------------- combat rules
def reach_bonus(att, dfn):  # Reforged scripts/skills/special/rf_reach.nut onAnySkillUsed
    diff = att.reach() - dfn.reach()
    if diff > 0:
        diff = max(0, diff - dfn.def_reach_ignore())
    elif diff < 0:
        if att.hit_this_turn:
            diff = 0
        diff = min(0, diff + att.off_reach_ignore())
    bonus = sum(max(1, BONUS_PER_REACH - i) for i in range(abs(diff)))
    return bonus if diff > 0 else -bonus


def hit_chance(att, dfn, sk):  # MV skill.MV_getHitchance
    rb = reach_bonus(att, dfn)
    skill = (att.ms_base() + sk.hit_bonus + rb) * att.ms_mult()
    d = dfn.melee_defense(sk.shield_relevant)
    return max(5, min(95, skill - d)), rb, skill, d


def change_fat(a, amount):
    a.fat = min(a.fat_max(), sq_round(a.fat + amount))


def check_morale(a, difficulty, opp, why):  # MV/Reforged actor.checkMorale, change -1
    if a.morale == 0:
        return
    threat = (OPPONENT_ADJ_MULT + opp.b["threat"]) if abs(a.x - opp.x) == 1 and opp.morale > 0 else 0
    chance = min(95, a.bravery() + difficulty - threat)
    r = random.randint(1, 100)
    if r <= chance:
        log(f"      morale check ({why}): {chance:.0f}% (roll {r}) -> holds, {STATES[a.morale]}")
        return
    a.morale -= 1
    bump(a, "morale_drops")
    if a.morale == 0:
        a.shieldwall = False
    log(f"      morale check ({why}): {chance:.0f}% (roll {r}) -> FAILS, now {STATES[a.morale]}")


def apply_injury(a, dmg, part, table, inflict_mult):  # Reforged actor.MV_selectInjury (weighted)
    mult = inflict_mult * a.b["inj"] * (HEAD_INJURY_MULT if part == "Head" else 1.0)
    frac = dmg / a.hp_max()
    cands = [(n, t * mult) for n, t in table if t * mult <= frac and n not in a.injuries]
    if not cands:
        return
    weights = [math.pow(t / frac, 4 * frac) for _, t in cands]
    name = random.choices([n for n, _ in cands], weights)[0]
    pct = min(1.0, a.hp / max(1.0, a.hp_max()))
    a.injuries.append(name)
    a.hp = sq_round(a.hp_max() * pct)      # skill_container.update keeps the HP percentage
    a.fat = min(a.fat, a.fat_max())
    a.ap = min(a.ap, a.ap_max())
    a.st["injuries"] = a.st.get("injuries", []) + [name]
    log(f"      INJURY: {a.name} suffers {name}")


def add_stagger(att, dfn):  # staggered_effect.onAdded/onRefresh + NWM Hammer Mastery stagger window
    turns = max(1, 2 + dfn.b["nsed"])
    if "mastery_hammer" in att.perks and att.weapon.kind == "hammer" and att.weapon.two_handed:
        turns += 1
    refreshed = dfn.staggered > 0
    dfn.staggered = turns
    bump(att, "staggers")
    log(f"      {dfn.name} is {'re-' if refreshed else ''}Staggered for {turns} turn(s)"
        f" (Initiative x0.5 -> {dfn.initiative()})")


def add_daze(att, dfn, why, refresh):
    """dazed_effect: TurnsLeft = max(1, turns + NegativeStatusEffectDuration). NWM applyDaze skips an already dazed
    target; Cudgel's own daze goes through skill_container.add, which refreshes an existing one."""
    turns = max(1, 2 + dfn.b["nsed"])      # Cudgel / refresh: 2 turns base; NWM applyDaze: setTurns(1)
    if dfn.dazed:
        if refresh:
            dfn.dazed = turns
        return
    dfn.dazed = turns
    bump(att, "dazes")
    log(f"      {dfn.name} is Dazed ({why}) for {turns} turn(s): -25% damage, Initiative and max Fatigue")


def attack(att, dfn, sk, hooks, free=False):
    """skill.attackEntity + onScheduledTargetHit + actor.onDamageReceived (MV). Returns True on hit."""
    controlled_before = dfn.controlled()
    chance, rb, skill, d = hit_chance(att, dfn, sk)
    r = random.randint(1, 100)
    hit = r <= chance
    rb_s = f" reach {rb:+d}" if rb else ""
    ib_disc = sk.ironbreaker and att.ib_ready and not free
    tag = " [Ironbreaker -3 AP, 50% dmg]" if ib_disc else (" [Flail Spinner, free, 50% dmg]" if free else "")
    bump(att, "attacks")
    if free:
        bump(att, "free_attacks")
    if not hit:
        change_fat(dfn, FATIGUE_ON_MISS)          # actor.onMissed
        att.hit_this_turn = False                  # rf_reach.onTargetMissed
        log(f"    {att.name} {sk.name}{tag} -> {dfn.name}: MISS {chance:.0f}% (roll {r}) [MS {skill:.0f} vs MD {d}{rb_s}]")
        return False
    bump(att, "hits")
    # ---- properties for use (onAnySkillUsed of the attacker's skills)
    head_chance = 25 + att.weapon.head_add                  # CharacterProperties.HitChance[Head] + weapon
    direct_add = 0.0
    inflict_mult = 1.0
    dmg_total = att.dmg_mult()
    if ib_disc:
        dmg_total *= IRONBREAKER_DMG
    if free:
        dmg_total *= SPINNER_DMG                            # perk_rf_flail_spinner
    if att.weapon.kind == "mace" and controlled_before:
        if "mastery_mace" in att.perks:                     # Bear Down (granted by Mace Mastery)
            head_chance += BEAR_DOWN_HEAD
            inflict_mult *= BEAR_DOWN_INJ
        if "bone_breaker" in att.perks and att.weapon.two_handed:
            direct_add += BONE_BREAKER_DIRECT              # NWM Bone Breaker 2H
    if att.weapon.kind == "flail" and "whirling" in att.perks and att.weapon.two_handed:
        rd = att.reach() - (dfn.b["reach"] + dfn.weapon.reach - 3 * dfn.rattled)   # target's current Reach
        if rd > 0:
            head_chance += rd * WHIRL_HEAD_PER_REACH
    part = "Head" if random.randint(1, 100) <= head_chance else "Body"
    if att.weapon.kind == "flail" and "mastery_flail" in att.perks:   # From All Sides (onBeforeTargetHit)
        dfn.from_all_sides += 2 if part == "Head" else 1
    dmin, dmax = att.weapon.dmin + sk.dmg_bonus, att.weapon.dmax + sk.dmg_bonus
    r1, r2 = random.randint(dmin, dmax), random.randint(dmin, dmax)
    dr = r1 * dmg_total                            # MV_getDamageRegular
    da = r2 * att.weapon.armor_mult * dmg_total    # MV_getDamageArmor
    direct = min(1.0, sk.direct + direct_add)      # MV_getDamageDirect
    if part == "Head" and sk.head_direct_mastery and att.has_mastery():
        direct += sk.head_direct_mastery           # pound.onBeforeTargetHit
    direct = min(DIRECT_LIMIT, direct)             # rf_direct_damage_limiter (runs last)
    body_mult = (1.5 + sk.head_mult_add) if part == "Head" else 1.0
    # being hit: Steadfast (DamageReceivedTotalMult), Battle Forged (DamageReceivedArmorMult), Dismantled (Direct)
    tot = 1.0 - STEADFAST_PER_STACK * dfn.steadfast
    bf = (1.0 - dfn.armor_total() * 0.0005) if "battle_forged" in dfn.perks else 1.0
    dmult = 1.0 + 0.2 * dfn.dismantled[part]
    da *= bf * tot
    dr *= tot
    piece = dfn.head if part == "Head" else dfn.body
    before = piece.cond
    armor_dmg = min(piece.cond, da)
    rem = piece.cond - armor_dmg
    hp = max(0.0, dr * direct * dmult - rem * ARMOR_DIRECT_MITIGATION)
    if rem <= 0:
        hp += max(0.0, dr * max(0.0, 1.0 - direct * dmult) - armor_dmg)
    hp = max(0, sq_round(hp * body_mult))
    piece.cond = max(0.0, piece.cond - da)
    change_fat(dfn, FATIGUE_PER_HIT * sk.fat_dealt)
    hp_before = dfn.hp
    dfn.hp -= hp
    bump(att, "dmg_hp", hp)
    bump(att, "dmg_armor", armor_dmg)
    if part == "Head":
        bump(att, "head_hits")
    if direct_add:
        bump(att, "bone_breaker_hits")
    att.st.setdefault("hit_log", []).append((hp, armor_dmg, part, free))
    mods = []
    if ib_disc:
        mods.append("Ironbreaker 50%")
    if free:
        mods.append("Spinner 50%")
    if direct_add:
        mods.append(f"Bone Breaker +{direct_add:.0%} armor ignore")
    if part == "Head" and head_chance != 25:
        mods.append(f"head chance {head_chance}%")
    if tot < 1:
        mods.append(f"Steadfast -{100 - tot * 100:.0f}%")
    if bf < 1:
        mods.append(f"BattleForged armor x{bf:.2f}")
    if dmult > 1:
        mods.append(f"Dismantled direct x{dmult:.1f}")
    if att.dazed:
        mods.append("attacker Dazed -25%")
    log(f"    {att.name} {sk.name}{tag} -> {dfn.name}: HIT {chance:.0f}% (roll {r}) [MS {skill:.0f} vs MD {d}{rb_s}] "
        f"{part.upper()}: rolls {r1}/{r2}{' (' + ', '.join(mods) + ')' if mods else ''}")
    log(f"      {piece.name} {before:.0f} -> {piece.cond:.0f} (-{armor_dmg:.0f}), HP {hp_before} -> {max(0, dfn.hp)} (-{hp})"
        f"{'  +' + str(sq_round(FATIGUE_PER_HIT * sk.fat_dealt)) + ' Fatigue' if sk.fat_dealt > 1 else ''}")
    if dfn.hp <= 0:
        log(f"      {dfn.name} is KILLED")
        return True
    # injuries, then morale (MV onDamageReceived order)
    if hp >= INJURY_MIN_DAMAGE and sk.injuries:
        apply_injury(dfn, hp, part, sk.injuries[1] if part == "Head" else sk.injuries[0], inflict_mult)
    if hp >= MORALE_ON_HIT_MIN:
        check_morale(dfn, MORALE_ON_HIT_BASE * (1.0 - dfn.hp / dfn.hp_max()), att, f"lost {hp} HP")
    # --- attacker onTargetHit
    att.hit_this_turn = True                       # rf_reach HitEnemies
    broke = armor_dmg > 0 and piece.cond <= 0 and piece.max >= BREAK_MIN_DURABILITY   # NWM isArmorBreak
    if broke:
        bump(att, "breaks")
    if att.weapon.kind == "hammer":
        if "rattle" in att.perks:                  # perk_rf_rattle + NWM rf_rattled_effect stacks
            dfn.rattled = min(RATTLED_MAX, dfn.rattled + 1)
            hooks["hammer_hit"] = True
            log(f"      Rattled {dfn.rattled}/{RATTLED_MAX}: {dfn.name} Reach now {dfn.reach()}")
        if broke:
            log(f"      FULL ARMOR BREAK: {piece.name} destroyed")
            if "ironbreaker" in att.perks and not att.ib_used and not att.ib_ready:
                att.ib_pending = True
    if att.weapon.kind == "mace":
        if "concussive" in att.perks and part == "Head":           # NWM Concussive Strikes core
            add_daze(att, dfn, "Concussive Strikes head hit", refresh=False)
        if "mastery_mace" in att.perks and att.weapon.two_handed:  # NWM Mace Mastery 2H: every hit dazes
            add_daze(att, dfn, "Mace Mastery", refresh=False)
        if "bone_breaker" in att.perks:                            # NWM Bone Breaker 2H: Crushed up to 3
            if dfn.crushed < CRUSHED_MAX_2H:
                dfn.crushed += 1
                log(f"      Crushed {dfn.crushed}/{CRUSHED_MAX_2H}: {dfn.name} -{CRUSHED_MS * dfn.crushed} Melee Skill, "
                    f"-{CRUSHED_INIT * dfn.crushed} Initiative for the battle")
    if att.weapon.kind == "flail" and "mastery_flail" in att.perks:
        log(f"      From All Sides x{dfn.from_all_sides}: {dfn.name} -{FROM_ALL_SIDES_MD * dfn.from_all_sides} Melee Defense")
    if att.weapon.kind == "axe" and "dismantle" in att.perks and armor_dmg > 0:   # perk_rf_dismantle
        cur = piece.cond
        if cur <= 0 or random.randint(1, 100) <= 100.0 * armor_dmg / cur:
            dfn.dismantled[part] += 1
            log(f"      Dismantled ({part}) x{dfn.dismantled[part]}: +{20 * dfn.dismantled[part]}% armor-ignoring damage")
    return True


def use_skill(att, dfn, sk, free=False):
    ib_disc = sk.ironbreaker and att.ib_ready and not free
    if not free:
        att.ap -= att.ap_cost(sk)
        change_fat(att, att.fat_cost(sk))
    att.acted_this_turn = True
    if sk is SHIELDWALL:
        att.shieldwall = True
        log(f"    {att.name} Shieldwall (MD now {att.melee_defense()})   AP {att.ap}  Fat {att.fat}/{att.fat_max()}")
        return
    hooks = {"hammer_hit": False}
    hit = attack(att, dfn, sk, hooks, free)
    if hit and dfn.hp > 0:
        if sk is SMITE:
            add_stagger(att, dfn)
        elif sk is SHATTER:                        # shatter_skill.applyEffectToTarget
            e = random.randint(1, 3)
            if e == 2:
                log(f"      Shatter effect roll 2 (knock back): {dfn.name} is immune (Stalwart)" if dfn.immune_kb
                    else "      knocked back")
            elif e == 3:
                add_stagger(att, dfn)
            else:
                log("      Shatter effect roll 1: no effect")
        elif sk.dazes:                             # cudgel_skill.onUse: adds dazed_effect (refreshes)
            add_daze(att, dfn, sk.name, refresh=True)
    # --- onAnySkillExecuted
    if hooks["hammer_hit"] and att.hp > 0:         # NWM Rattle -> Steadfast
        before = att.steadfast
        att.steadfast = min(STEADFAST_MAX, att.steadfast + 1)
        if att.steadfast > before:
            log(f"      {att.name} gains Steadfast {att.steadfast}/{STEADFAST_MAX} (-{5 * att.steadfast}% damage taken)")
    if ib_disc:                                    # NWM Ironbreaker consume / arm
        att.ib_ready = False
        bump(att, "ib_used")
    if att.ib_pending:
        att.ib_pending = False
        att.ib_ready = att.ib_used = True
        log(f"      Ironbreaker ready: next Shatter / Split Shield costs 3 AP less")
    if att.weapon.kind == "flail" and "whirling" in att.perks and dfn.hp > 0:   # Whirling Death stack
        att.whirl += 1
        log(f"      Whirling Death {att.whirl}: {att.name} Reach now {att.reach()}")
    log(f"      -> {att.name}: AP {att.ap}  Fat {att.fat}/{att.fat_max()}")
    # --- onAnySkillExecutedFully: Flail Spinner (not for free uses, own turn, target alive)
    if (not free and att.weapon.kind == "flail" and "flail_spinner" in att.perks and dfn.hp > 0 and att.hp > 0
            and dfn.morale > 0):
        r = random.randint(1, 100)
        if r <= SPINNER_CHANCE:
            bump(att, "spins")
            log(f"      Flail Spinner procs ({r} <= {SPINNER_CHANCE}): free {sk.name} at 50% damage")
            use_skill(att, dfn, sk, free=True)


def move_towards(a, b):
    dist = abs(a.x - b.x)
    tiles = 0
    while dist - tiles > 1 and a.ap >= a.move_ap() and a.fat + MOVE_FAT <= a.fat_max():
        a.ap -= a.move_ap()
        change_fat(a, MOVE_FAT)
        tiles += 1
    if tiles:
        a.x += tiles if b.x > a.x else -tiles
        a.acted_this_turn = True
        log(f"    {a.name} moves {tiles} tile(s), distance now {abs(a.x - b.x)}   AP {a.ap}  Fat {a.fat}/{a.fat_max()}")


# ---------------------------------------------------------------- policies
MAIN_ATTACK = {"hammer": SMITE, "mace": CUDGEL, "flail": POUND}


def brother_turn(me, foe):
    if abs(me.x - foe.x) > 1:
        move_towards(me, foe)
    if abs(me.x - foe.x) > 1:
        return
    main = MAIN_ATTACK[me.weapon.kind]
    # Recover (Reforged: only as the first action, ends the turn) when the main attack is out of Fatigue reach
    if not me.acted_this_turn and me.fat + me.fat_cost(main) > me.fat_max():
        rec = math.ceil(me.fat * 0.5)
        me.fat -= rec
        me.ap = 0
        bump(me, "recovers")
        log(f"    {me.name} uses Recover: Fatigue -{rec} -> {me.fat}/{me.fat_max()} (turn ends)")
        return
    while foe.hp > 0 and me.hp > 0 and foe.morale > 0:
        if me.ib_ready and me.can_use(SHATTER):
            use_skill(me, foe, SHATTER)
        elif me.can_use(main):
            use_skill(me, foe, main)
        else:
            break


def orc_turn(me, foe):  # SIMPLIFICATION of orc_warrior_agent: engage, Chop, Shieldwall if Chop is unaffordable
    if abs(me.x - foe.x) > 1:
        move_towards(me, foe)
    if abs(me.x - foe.x) > 1:
        return
    while foe.hp > 0 and me.hp > 0 and foe.morale > 0:
        if me.can_use(CHOP):
            use_skill(me, foe, CHOP)
        elif not me.shieldwall and me.can_use(SHIELDWALL):
            use_skill(me, foe, SHIELDWALL)
        else:
            break


# ---------------------------------------------------------------- turn structure
def turn_start(a):  # actor.onTurnStart
    a.fat = max(0, min(a.fat_max() - 15, max(0, a.fat - a.fat_rec())))
    a.steadfast = 0              # nwm_steadfast_effect.onTurnStart
    a.shieldwall = False         # shieldwall_effect.onTurnStart
    a.from_all_sides = 0         # rf_from_all_sides_effect.onTurnStart
    a.whirl = 0                  # perk_rf_whirling_death.onTurnStart
    a.ib_pending = False         # NWM Ironbreaker onTurnStart
    a.ib_used = a.ib_ready
    a.hit_this_turn = False
    a.acted_this_turn = False
    bump(a, "turns")


def turn_end(a):  # actor.onTurnEnd
    a.hit_this_turn = False
    if a.rattled:
        a.rattled = 0            # rf_rattled_effect.onTurnEnd
        log(f"    ({a.name}'s Rattled wears off)")
    if a.staggered:
        a.staggered -= 1
        if a.staggered == 0:
            log(f"    ({a.name}'s Staggered wears off)")
    if a.dazed:
        a.dazed -= 1             # dazed_effect.onTurnEnd
        if a.dazed == 0:
            log(f"    ({a.name}'s Dazed wears off)")
    a.ib_ready = False
    for i in a.injuries:
        b = INJ_FX[i].get("bleed")
        if b:
            a.hp -= b
            log(f"    {a.name} bleeds ({i}): -{b} HP -> {a.hp}")
    a.ap = 0


def make_brother(build="hammer"):
    if build == "hammer":
        w = Weapon("Two-Handed Hammer", 60, 90, 2.0, -18, 5, 26, True, "hammer")
        perks = ("rattle", "mastery_hammer", "ironbreaker")
    elif build == "mace":   # two_handed_flanged_mace.nut + Reforged Reach 5
        w = Weapon("Two-Handed Flanged Mace", 75, 95, 1.25, -16, 5, 26, True, "mace")
        perks = ("concussive", "mastery_mace", "bone_breaker")
    elif build == "flail":  # two_handed_flail.nut + Reforged hook: 60-95, Reach 5; head +15
        w = Weapon("Two-handed Flail", 60, 95, 1.15, -16, 5, 0, True, "flail", head_add=15)
        perks = ("whirling", "mastery_flail", "flail_spinner")
    else:
        raise ValueError(build)
    return Actor("Brother", hp=80, stamina=120, bravery=50, init=90, ms=85, md=25, ap=9, rec=15, reach=2,
                 dmg_mult=1.0, weapon=w, body=Armor("Coat of Plates", 320, -42),
                 head=Armor("Full Helm", 300, -20), perks=("battle_forged",) + perks)


def make_orc():
    axe = Weapon("Head Splitter (Orc Axe)", 35, 65, 1.3, -22, 3, 16, False, "axe")
    return Actor("Orc", hp=200, stamina=200, bravery=75, init=120, ms=70, md=-10, ap=8, rec=30, reach=3,
                 dmg_mult=1.25, weapon=axe, body=Armor("Looted Plate Armor", 400, -30),
                 head=Armor("Metal Plate Helmet", 360, -23), shield=Shield("Orc Heavy Shield", 15, 300, -25),
                 perks=("dismantle", "stalwart", "hold_out", "battering_ram", "menacing"),
                 threat=10, nsed=-5, inj_mult=1.25, immune_kb=True, immune_stun=True)


def snapshot(rnd, bro, orc):
    return dict(round=rnd, bro_hp=max(0, bro.hp), orc_hp=max(0, orc.hp), bro_armor=bro.armor_total(),
                orc_armor=orc.armor_total(), bro_fat=bro.fat, orc_fat=orc.fat, bro_morale=bro.morale,
                orc_morale=orc.morale, bro_hits=bro.st.get("hits", 0), bro_attacks=bro.st.get("attacks", 0))


def fight(seed, build="hammer", distance=6, max_rounds=40):
    random.seed(seed)
    bro, orc = make_brother(build), make_orc()
    bro.x, orc.x = 0, distance
    log(f"Build: {build} ({bro.weapon.name}). Start: distance {distance} tiles, flat ground.")
    for a in (bro, orc):
        log(f"  {a.name}: {a.status()}  Init {a.initiative()}  MD {a.melee_defense()}  Reach {a.reach()}")
    winner, rnd = None, 0
    history = [snapshot(0, bro, orc)]
    kill_at = None
    for rnd in range(1, max_rounds + 1):
        for a in (bro, orc):
            a.ap = a.ap_max()    # actor.onRoundStart
        order = sorted((bro, orc), key=lambda a: (math.floor(a.initiative()), random.random()), reverse=True)
        log(f"\n=== Round {rnd}: order " + ", ".join(f"{a.name} ({a.initiative()})" for a in order))
        queue = list(order)
        while queue:
            a = queue.pop(0)
            foe = orc if a is bro else bro
            turn_start(a)
            log(f"  -- {a.name}'s turn: {a.status()}")
            stag_before = foe.staggered
            (brother_turn if a is bro else orc_turn)(a, foe)
            # staggered_effect.onAdded: TurnSequenceBar.pushEntityBack (only matters if the foe has not acted yet)
            if foe.staggered and not stag_before and foe in queue:
                queue.remove(foe)
                queue.append(foe)
            if foe.hp <= 0:
                winner = a.name
                break
            if foe.morale == 0:
                winner = a.name
                log(f"  {foe.name} FLEES")
                break
            turn_end(a)
            if a.hp <= 0:
                winner = foe.name
                break
        history.append(snapshot(rnd, bro, orc))
        if winner:
            break
    log(f"\nRESULT: {winner or 'no winner'} after {rnd} round(s).")
    for a in (bro, orc):
        log(f"  {a.name}: {a.status()}  injuries: {', '.join(a.injuries) or 'none'}")
    return dict(build=build, winner=winner, rounds=rnd, bro=bro, orc=orc, history=history)


def batch(runs, start_seed, build):
    global LOG
    LOG = None
    res = [fight(start_seed + i, build) for i in range(runs)]
    wins = sum(r["winner"] == "Brother" for r in res)
    kills = sum(r["winner"] == "Brother" and r["orc"].hp <= 0 for r in res)
    losses = sum(r["winner"] == "Orc" for r in res)
    rounds = [r["rounds"] for r in res]

    def avg(xs):
        return sum(xs) / len(xs) if xs else 0
    b = [r["bro"].st for r in res]
    killed = [r for r in res if r["orc"].hp <= 0]
    print(f"Build {build}: {runs} runs (seeds {start_seed}..{start_seed + runs - 1})")
    print(f"Brother wins {wins} ({100 * wins / runs:.0f}%): kills {kills}, Orc fled {wins - kills}. Orc wins {losses}.")
    print(f"Rounds: avg {avg(rounds):.2f}, median {statistics.median(rounds)}")
    print(f"Hits to kill (kills only): avg {avg([r['bro'].st.get('hits', 0) for r in killed]):.2f}; "
          f"attacks to kill {avg([r['bro'].st.get('attacks', 0) for r in killed]):.2f}")
    print(f"Hit rate {100 * sum(s.get('hits', 0) for s in b) / max(1, sum(s.get('attacks', 0) for s in b)):.0f}%, "
          f"HP dmg per hit {sum(s.get('dmg_hp', 0) for s in b) / max(1, sum(s.get('hits', 0) for s in b)):.1f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", choices=BUILDS, default="hammer")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--runs", type=int, default=0)
    args = ap.parse_args()
    if args.runs:
        batch(args.runs, args.seed, args.build)
    else:
        LOG = []
        fight(args.seed, args.build)
        print("\n".join(LOG))
